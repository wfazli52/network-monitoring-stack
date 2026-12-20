"""Command line entry point: python -m uptime_report --hosts hosts.yaml"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .config import ConfigError, load_inventory
from .report import append_csv, load_csv, render_html, run_checks, summarize

EXIT_OK, EXIT_DOWN, EXIT_CONFIG = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="uptime_report",
        description="Ping and TCP-check hosts from a YAML inventory, append results to a CSV "
                    "history and write an HTML uptime report.")
    p.add_argument("--hosts", required=True, type=Path, help="YAML host inventory")
    p.add_argument("--csv", default=Path("reports/uptime-history.csv"), type=Path,
                   help="CSV history file to append to (default: %(default)s)")
    p.add_argument("--html", default=Path("reports/uptime-report.html"), type=Path,
                   help="HTML report to write (default: %(default)s)")
    p.add_argument("--rounds", type=int, default=1, help="how many rounds of checks to run (default: 1)")
    p.add_argument("--interval", type=float, default=60.0,
                   help="seconds between rounds when --rounds > 1 (default: 60)")
    p.add_argument("--workers", type=int, default=16, help="parallel checks (default: 16)")
    p.add_argument("--timeout", type=float, help="override the inventory's per-check timeout (seconds)")
    p.add_argument("--quiet", action="store_true", help="only print failures")
    return p


def main(argv: list[str] | None = None, sleep=time.sleep) -> int:
    args = build_parser().parse_args(argv)
    if args.rounds < 1:
        print("error: --rounds must be at least 1", file=sys.stderr)
        return EXIT_CONFIG
    try:
        inventory = load_inventory(args.hosts)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    if args.timeout is not None:
        inventory = type(inventory)(hosts=inventory.hosts, timeout=args.timeout)

    last = []
    for n in range(args.rounds):
        if n:
            sleep(args.interval)
        last = run_checks(inventory, workers=args.workers)
        append_csv(args.csv, last)
        for s in last:
            if s.status != "up" or not args.quiet:
                lat = "" if s.latency_ms is None else f" {s.latency_ms:.1f} ms"
                print(f"{s.status.upper():4} {s.host:<24} {s.check:<10}{lat}  {s.detail if s.status != 'up' else ''}".rstrip())

    summaries = summarize(load_csv(args.csv))
    args.html.parent.mkdir(parents=True, exist_ok=True)
    args.html.write_text(render_html(summaries), encoding="utf-8")
    down = [s for s in last if s.status != "up"]
    print(f"{len(last) - len(down)}/{len(last)} checks up. CSV: {args.csv}  HTML: {args.html}")
    return EXIT_DOWN if down else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
