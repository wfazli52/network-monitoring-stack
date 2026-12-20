"""Run checks, keep CSV history and render the HTML uptime report."""
from __future__ import annotations

import csv
import html
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from . import checks as checks_mod
from .config import Inventory

CSV_FIELDS = ["timestamp", "host", "address", "group", "check", "status", "latency_ms", "detail"]


@dataclass(frozen=True)
class Sample:
    timestamp: str
    host: str
    address: str
    group: str
    check: str
    status: str        # "up" | "down"
    latency_ms: float | None
    detail: str

    def as_row(self) -> dict[str, str]:
        return {
            "timestamp": self.timestamp, "host": self.host, "address": self.address,
            "group": self.group, "check": self.check, "status": self.status,
            "latency_ms": "" if self.latency_ms is None else f"{self.latency_ms:.2f}",
            "detail": self.detail,
        }

    @classmethod
    def from_row(cls, row: dict[str, str]) -> "Sample":
        latency = row.get("latency_ms") or ""
        return cls(row["timestamp"], row["host"], row.get("address", ""), row.get("group", "default"),
                   row["check"], row["status"], float(latency) if latency else None, row.get("detail", ""))


@dataclass(frozen=True)
class Summary:
    host: str
    address: str
    group: str
    check: str
    samples: int
    up: int
    avg_latency_ms: float | None
    last_status: str
    last_seen: str
    last_detail: str

    @property
    def uptime_pct(self) -> float:
        return 100.0 * self.up / self.samples if self.samples else 0.0


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def run_checks(inventory: Inventory, workers: int = 16,
               ping: Callable = checks_mod.ping, tcp: Callable = checks_mod.tcp_check,
               timestamp: str | None = None) -> list[Sample]:
    """Run every check for every host in parallel; one Sample per check."""
    ts = timestamp or now_iso()
    jobs = []
    for host in inventory.hosts:
        if host.ping:
            jobs.append((host, "icmp", lambda h=host: ping(h.address, inventory.timeout)))
        for port in host.tcp_ports:
            jobs.append((host, f"tcp/{port}", lambda h=host, p=port: tcp(h.address, p, inventory.timeout)))

    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(jobs)))) as pool:
        futures = [(host, name, pool.submit(fn)) for host, name, fn in jobs]
        samples = []
        for host, name, fut in futures:
            res = fut.result()
            samples.append(Sample(ts, host.name, host.address, host.group, name,
                                  "up" if res.ok else "down", res.latency_ms, res.detail))
    return samples


def append_csv(path: str | Path, samples: Iterable[Sample]) -> None:
    """Append samples to the CSV history, writing the header for a new file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if new_file:
            writer.writeheader()
        for s in samples:
            writer.writerow(s.as_row())


def load_csv(path: str | Path) -> list[Sample]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [Sample.from_row(r) for r in csv.DictReader(fh)]


def summarize(samples: Iterable[Sample]) -> list[Summary]:
    """Uptime per (host, check): share of samples that were up, average latency of the up ones."""
    groups: dict[tuple[str, str], list[Sample]] = {}
    for s in samples:
        groups.setdefault((s.host, s.check), []).append(s)
    out = []
    for (host, check), rows in groups.items():
        rows.sort(key=lambda r: r.timestamp)
        lat = [r.latency_ms for r in rows if r.status == "up" and r.latency_ms is not None]
        last = rows[-1]
        out.append(Summary(
            host=host, address=last.address, group=last.group, check=check, samples=len(rows),
            up=sum(1 for r in rows if r.status == "up"),
            avg_latency_ms=round(sum(lat) / len(lat), 2) if lat else None,
            last_status=last.status, last_seen=last.timestamp, last_detail=last.detail))
    out.sort(key=lambda s: (s.group, s.host, s.check))
    return out


def _uptime_class(pct: float) -> str:
    if pct >= 99.9:
        return "good"
    if pct >= 99.0:
        return "warn"
    return "bad"


def render_html(summaries: list[Summary], generated_at: str | None = None,
                title: str = "Network Uptime Report") -> str:
    """Self-contained HTML (inline CSS, no JavaScript) suitable for email or a file share."""
    generated_at = generated_at or now_iso()
    esc = html.escape
    total = len(summaries)
    down_now = sum(1 for s in summaries if s.last_status != "up")
    overall = (sum(s.uptime_pct for s in summaries) / total) if total else 0.0
    rows = []
    for s in summaries:
        lat = "&ndash;" if s.avg_latency_ms is None else f"{s.avg_latency_ms:.2f} ms"
        rows.append(
            "<tr>"
            f"<td>{esc(s.group)}</td><td>{esc(s.host)}</td><td><code>{esc(s.address)}</code></td>"
            f"<td>{esc(s.check)}</td>"
            f'<td class="status {esc(s.last_status)}">{esc(s.last_status.upper())}</td>'
            f'<td class="num {_uptime_class(s.uptime_pct)}">{s.uptime_pct:.2f}%</td>'
            f'<td class="num">{s.up}/{s.samples}</td><td class="num">{lat}</td>'
            f"<td>{esc(s.last_seen)}</td><td>{esc(s.last_detail)}</td>"
            "</tr>")
    body = "\n".join(rows) or '<tr><td colspan="10">No samples yet.</td></tr>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 2rem; color: #1f2933; }}
  h1 {{ margin-bottom: .25rem; }}
  .meta {{ color: #616e7c; margin-top: 0; }}
  .cards {{ display: flex; gap: 1rem; margin: 1.5rem 0; }}
  .card {{ border: 1px solid #d9e2ec; border-radius: 8px; padding: .75rem 1.25rem; min-width: 9rem; }}
  .card b {{ display: block; font-size: 1.6rem; }}
  table {{ border-collapse: collapse; width: 100%; font-size: .9rem; }}
  th, td {{ border-bottom: 1px solid #e4e7eb; padding: .45rem .6rem; text-align: left; }}
  th {{ background: #f5f7fa; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .status.up {{ color: #0e7c3a; font-weight: 600; }}
  .status.down {{ color: #c81e1e; font-weight: 600; }}
  .good {{ color: #0e7c3a; }} .warn {{ color: #b44d12; }} .bad {{ color: #c81e1e; font-weight: 600; }}
</style>
</head>
<body>
<h1>{esc(title)}</h1>
<p class="meta">Generated {esc(generated_at)} &middot; uptime = share of checks that succeeded in the CSV history</p>
<div class="cards">
  <div class="card">Checks<b>{total}</b></div>
  <div class="card">Down now<b class="{'bad' if down_now else 'good'}">{down_now}</b></div>
  <div class="card">Average uptime<b class="{_uptime_class(overall)}">{overall:.2f}%</b></div>
</div>
<table>
<thead><tr><th>Group</th><th>Host</th><th>Address</th><th>Check</th><th>Now</th><th>Uptime</th>
<th>Up/Total</th><th>Avg latency</th><th>Last checked (UTC)</th><th>Detail</th></tr></thead>
<tbody>
{body}
</tbody>
</table>
</body>
</html>
"""
