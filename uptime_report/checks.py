"""ICMP (ping) and TCP connect checks."""
from __future__ import annotations

import re
import socket
import subprocess
import sys
import time
from dataclasses import dataclass

# "time=12.3 ms", "time=12ms", "time<1ms", "Zeit=5ms" style RTTs from Linux, macOS and Windows ping.
_RTT_RE = re.compile(r"(?:time|zeit|temps|tiempo)[=<]\s*([\d.,]+)\s*ms", re.IGNORECASE)


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    latency_ms: float | None
    detail: str


def ping_command(address: str, timeout: float, platform: str | None = None) -> list[str]:
    """Build a single-echo ping command for the current (or given) OS."""
    platform = platform or sys.platform
    if platform.startswith("win"):
        return ["ping", "-n", "1", "-w", str(max(1, int(timeout * 1000))), address]
    if platform == "darwin":
        # macOS: -W (wait for reply) is in milliseconds.
        return ["ping", "-c", "1", "-W", str(max(1, int(timeout * 1000))), address]
    return ["ping", "-c", "1", "-W", str(max(1, round(timeout))), address]


def parse_ping_rtt(output: str) -> float | None:
    """Return the round-trip time in ms from ping output, or None if absent."""
    match = _RTT_RE.search(output)
    if not match:
        return None
    return float(match.group(1).replace(",", "."))


def ping(address: str, timeout: float = 2.0) -> CheckResult:
    """Send one ICMP echo using the system ping binary (no root needed)."""
    cmd = ping_command(address, timeout)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 3)
    except FileNotFoundError:
        return CheckResult(False, None, "ping command not found")
    except subprocess.TimeoutExpired:
        return CheckResult(False, None, "timed out")
    output = proc.stdout + proc.stderr
    rtt = parse_ping_rtt(output)
    # Windows ping can exit 0 for "Destination host unreachable"; trust the RTT, not the exit code.
    if proc.returncode == 0 and rtt is not None:
        return CheckResult(True, rtt, "reply")
    last_line = next((ln.strip() for ln in reversed(output.splitlines()) if ln.strip()), "no reply")
    return CheckResult(False, None, last_line[:120])


def tcp_check(address: str, port: int, timeout: float = 2.0) -> CheckResult:
    """Open (and immediately close) a TCP connection; latency is the connect time."""
    start = time.perf_counter()
    try:
        with socket.create_connection((address, port), timeout=timeout):
            elapsed = (time.perf_counter() - start) * 1000
    except socket.timeout:
        return CheckResult(False, None, "connect timed out")
    except socket.gaierror as exc:
        return CheckResult(False, None, f"DNS lookup failed: {exc.strerror or exc}")
    except OSError as exc:
        return CheckResult(False, None, exc.strerror or str(exc))
    return CheckResult(True, round(elapsed, 2), "connected")
