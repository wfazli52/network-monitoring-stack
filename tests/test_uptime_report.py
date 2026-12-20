import csv
import socket
import subprocess
import threading

import pytest

from uptime_report import checks, cli
from uptime_report.checks import CheckResult, parse_ping_rtt, ping_command, tcp_check
from uptime_report.config import ConfigError, Host, Inventory, load_inventory, parse_inventory
from uptime_report.report import Sample, append_csv, load_csv, render_html, run_checks, summarize


# --------------------------------------------------------------------- fixtures
@pytest.fixture
def tcp_server():
    """A local TCP listener; yields its port and closes it afterwards."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(16)
    stop = threading.Event()

    def accept_loop():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
                conn.close()
            except (socket.timeout, OSError):
                continue

    t = threading.Thread(target=accept_loop, daemon=True)
    t.start()
    yield srv.getsockname()[1]
    stop.set()
    t.join(timeout=2)
    srv.close()


@pytest.fixture
def closed_port():
    """A port that nothing listens on (bound then released)."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def sample(host="sw1", check="icmp", status="up", latency=1.0, ts="2026-01-01T00:00:00+00:00"):
    return Sample(ts, host, "10.0.0.1", "core", check, status, latency if status == "up" else None,
                  "reply" if status == "up" else "timeout")


# ----------------------------------------------------------------------- config
def test_parse_inventory_applies_defaults():
    inv = parse_inventory({
        "defaults": {"timeout": 1.5, "ping": True},
        "hosts": [
            {"name": "core-sw01", "address": "10.0.0.2", "group": "core", "tcp": [22, 443]},
            {"name": "dns", "address": "1.1.1.1", "ping": False, "tcp": 53},
            {"name": "gateway.lab"},  # address defaults to the name
        ],
    })
    assert inv.timeout == 1.5
    core, dns, gw = inv.hosts
    assert core.checks() == ["icmp", "tcp/22", "tcp/443"]
    assert dns.checks() == ["tcp/53"]
    assert gw.address == "gateway.lab" and gw.group == "default" and gw.checks() == ["icmp"]


@pytest.mark.parametrize("data, message", [
    ({}, "'hosts'"),
    ({"hosts": []}, "non-empty"),
    ({"hosts": [{"address": "10.0.0.1"}]}, "'name' is required"),
    ({"hosts": [{"name": "a", "tcp": [70000]}]}, "1-65535"),
    ({"hosts": [{"name": "a", "tcp": ["ssh"]}]}, "1-65535"),
    ({"hosts": [{"name": "a"}, {"name": "a"}]}, "duplicate"),
    ({"hosts": [{"name": "a", "ping": False}]}, "nothing to check"),
    ({"defaults": {"timeout": 0}, "hosts": [{"name": "a"}]}, "timeout"),
    ({"hosts": [{"name": "a", "ping": "yes"}]}, "true or false"),
])
def test_parse_inventory_rejects_bad_input(data, message):
    with pytest.raises(ConfigError, match=message):
        parse_inventory(data)


def test_load_inventory_reads_yaml(tmp_path):
    f = tmp_path / "hosts.yaml"
    f.write_text("hosts:\n  - name: r1\n    address: 192.0.2.1\n    tcp: [22]\n", encoding="utf-8")
    inv = load_inventory(f)
    assert inv.hosts == (Host("r1", "192.0.2.1", "default", True, (22,)),)


def test_load_inventory_reports_bad_yaml_and_missing_file(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("hosts: [unclosed", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_inventory(bad)
    with pytest.raises(ConfigError, match="cannot read"):
        load_inventory(tmp_path / "missing.yaml")


def test_example_inventory_is_valid():
    from pathlib import Path
    inv = load_inventory(Path(__file__).resolve().parent.parent / "hosts.example.yaml")
    assert len(inv.hosts) >= 3


# ----------------------------------------------------------------------- checks
@pytest.mark.parametrize("output, expected", [
    ("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.4 ms", 12.4),               # Linux
    ("64 bytes from 10.0.0.1: icmp_seq=0 ttl=64 time=0.051 ms", 0.051),            # macOS
    ("Reply from 8.8.8.8: bytes=32 time=15ms TTL=117", 15.0),                      # Windows
    ("Reply from 127.0.0.1: bytes=32 time<1ms TTL=128", 1.0),                      # Windows, sub-ms
    ("Antwort von 10.0.0.1: Bytes=32 Zeit=3ms TTL=64", 3.0),                       # German Windows
    ("Request timed out.", None),
    ("Reply from 10.0.0.254: Destination host unreachable.", None),
])
def test_parse_ping_rtt(output, expected):
    assert parse_ping_rtt(output) == expected


def test_ping_command_per_platform():
    assert ping_command("10.0.0.1", 2, "win32") == ["ping", "-n", "1", "-w", "2000", "10.0.0.1"]
    assert ping_command("10.0.0.1", 2, "linux") == ["ping", "-c", "1", "-W", "2", "10.0.0.1"]
    assert ping_command("10.0.0.1", 0.2, "linux")[4] == "1"  # never 0 seconds
    assert ping_command("10.0.0.1", 1.5, "darwin") == ["ping", "-c", "1", "-W", "1500", "10.0.0.1"]


def _fake_run(stdout, returncode):
    def run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr="")
    return run


def test_ping_success(monkeypatch):
    monkeypatch.setattr(checks.subprocess, "run", _fake_run("Reply from 10.0.0.1: bytes=32 time=4ms TTL=64", 0))
    assert checks.ping("10.0.0.1") == CheckResult(True, 4.0, "reply")


def test_ping_windows_unreachable_with_exit_code_zero_is_down(monkeypatch):
    out = "Pinging 10.0.0.9 with 32 bytes of data:\nReply from 10.0.0.254: Destination host unreachable.\n"
    monkeypatch.setattr(checks.subprocess, "run", _fake_run(out, 0))
    res = checks.ping("10.0.0.9")
    assert not res.ok and "unreachable" in res.detail


def test_ping_missing_binary(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError
    monkeypatch.setattr(checks.subprocess, "run", boom)
    assert checks.ping("10.0.0.1") == CheckResult(False, None, "ping command not found")


def test_tcp_check_open_port(tcp_server):
    res = tcp_check("127.0.0.1", tcp_server, timeout=2)
    assert res.ok and res.latency_ms is not None and res.latency_ms >= 0


def test_tcp_check_closed_port(closed_port):
    res = tcp_check("127.0.0.1", closed_port, timeout=2)
    assert not res.ok and res.latency_ms is None


def test_tcp_check_bad_hostname():
    res = tcp_check("no-such-host.invalid", 80, timeout=2)
    assert not res.ok


# ----------------------------------------------------------------------- report
def test_run_checks_runs_every_check():
    inv = Inventory(hosts=(Host("a", "10.0.0.1", tcp_ports=(22, 443)), Host("b", "10.0.0.2", ping=False, tcp_ports=(80,))),
                    timeout=1)
    fake_ping = lambda addr, timeout: CheckResult(True, 1.5, "reply")
    fake_tcp = lambda addr, port, timeout: CheckResult(port != 443, 2.0 if port != 443 else None,
                                                       "connected" if port != 443 else "refused")
    samples = run_checks(inv, ping=fake_ping, tcp=fake_tcp, timestamp="T")
    got = {(s.host, s.check): s.status for s in samples}
    assert got == {("a", "icmp"): "up", ("a", "tcp/22"): "up", ("a", "tcp/443"): "down", ("b", "tcp/80"): "up"}


def test_summarize_computes_uptime_and_latency():
    rows = [sample(ts=f"2026-01-01T00:0{i}:00+00:00", latency=float(i + 1)) for i in range(3)]
    rows.append(sample(status="down", ts="2026-01-01T00:09:00+00:00"))
    (s,) = summarize(rows)
    assert s.samples == 4 and s.up == 3
    assert s.uptime_pct == pytest.approx(75.0)
    assert s.avg_latency_ms == pytest.approx(2.0)   # mean of 1, 2, 3; the failed sample is ignored
    assert s.last_status == "down"


def test_csv_round_trip_writes_header_once(tmp_path):
    path = tmp_path / "sub" / "history.csv"
    append_csv(path, [sample()])
    append_csv(path, [sample(status="down")])
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0][0] == "timestamp"
    assert sum(1 for r in rows if r[0] == "timestamp") == 1
    loaded = load_csv(path)
    assert [s.status for s in loaded] == ["up", "down"]
    assert loaded[0].latency_ms == 1.0 and loaded[1].latency_ms is None


def test_render_html_escapes_and_summarises():
    rows = [sample(host="<script>alert(1)</script>"), sample(host="r1", status="down")]
    page = render_html(summarize(rows), generated_at="2026-01-01T00:00:00+00:00")
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert page.startswith("<!DOCTYPE html>")
    assert "Down now<b class=\"bad\">1</b>" in page
    assert "100.00%" in page and "0.00%" in page


def test_render_html_empty():
    assert "No samples yet." in render_html([])


# -------------------------------------------------------------------------- cli
def test_cli_end_to_end(tmp_path, tcp_server, closed_port, monkeypatch, capsys):
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text(
        "defaults: {timeout: 1}\n"
        "hosts:\n"
        f"  - {{name: web, address: 127.0.0.1, ping: false, tcp: [{tcp_server}]}}\n"
        f"  - {{name: dead, address: 127.0.0.1, ping: false, tcp: [{closed_port}]}}\n"
        "  - {name: router, address: 10.0.0.1}\n", encoding="utf-8")
    monkeypatch.setattr(checks.subprocess, "run", _fake_run("time=3.2 ms", 0))
    csv_path, html_path = tmp_path / "h.csv", tmp_path / "out" / "r.html"

    rc = cli.main(["--hosts", str(hosts), "--csv", str(csv_path), "--html", str(html_path),
                   "--rounds", "2", "--interval", "0"], sleep=lambda s: None)

    assert rc == cli.EXIT_DOWN  # "dead" is down
    samples = load_csv(csv_path)
    assert len(samples) == 6     # 3 checks x 2 rounds
    page = html_path.read_text(encoding="utf-8")
    assert "web" in page and "dead" in page and "router" in page
    assert "2/3 checks up" in capsys.readouterr().out


def test_cli_all_up_returns_zero(tmp_path, tcp_server):
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text(f"hosts:\n  - {{name: web, address: 127.0.0.1, ping: false, tcp: [{tcp_server}]}}\n",
                     encoding="utf-8")
    rc = cli.main(["--hosts", str(hosts), "--csv", str(tmp_path / "h.csv"), "--html", str(tmp_path / "r.html")])
    assert rc == cli.EXIT_OK


def test_cli_config_error_returns_two(tmp_path, capsys):
    bad = tmp_path / "hosts.yaml"
    bad.write_text("hosts: []\n", encoding="utf-8")
    assert cli.main(["--hosts", str(bad)]) == cli.EXIT_CONFIG
    assert "error:" in capsys.readouterr().err
