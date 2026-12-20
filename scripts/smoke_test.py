#!/usr/bin/env python3
"""Post-deployment smoke test for the running stack (stdlib only).

    docker compose up -d --build
    python scripts/smoke_test.py            # waits up to 3 minutes for everything to come up

Checks that Prometheus, Alertmanager and Grafana are healthy, every SNMP device is
being polled, blackbox probes work, the dashboards were provisioned, and the
deliberate demo faults raise their alerts. Exit code 0 = all good.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEVICES = {"dc1-wan-rtr01", "dc1-core-sw01", "dc1-r01-tor01", "dc1-r02-tor01"}
DASHBOARD_UIDS = {"dc-overview", "net-interfaces", "device-health", "latency-loss"}
# Alerts the lab is built to raise (see the "Demo note" in each runbook). They need a few
# minutes of data, so they are only checked with --expect-demo-alerts.
DEMO_ALERTS = {"DeviceUnreachable", "InterfaceDown", "DeviceRebooted"}


def get(url: str, auth: tuple[str, str] | None = None, timeout: float = 5):
    req = urllib.request.Request(url)
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode()
        return json.loads(body) if body.lstrip().startswith(("{", "[")) else body


def prom_query(base: str, expr: str) -> list[dict]:
    data = get(f"{base}/api/v1/query?" + urllib.parse.urlencode({"query": expr}))
    return data["data"]["result"]


def check(name: str, fn) -> tuple[bool, str]:
    try:
        ok, detail = fn()
    except (urllib.error.URLError, OSError, KeyError, ValueError) as exc:
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    return ok, f"{'PASS' if ok else 'FAIL'}  {name}: {detail}"


def run_checks(args) -> list[tuple[bool, str]]:
    prom, am, graf = args.prometheus, args.alertmanager, args.grafana
    auth = (args.grafana_user, args.grafana_password)

    def snmp_up():
        res = prom_query(prom, 'up{job="snmp"} == 1')
        polled = {r["metric"]["device"] for r in res}
        return polled >= DEVICES, f"{len(polled)}/{len(DEVICES)} devices polled ({', '.join(sorted(polled)) or 'none'})"

    def interfaces():
        res = prom_query(prom, 'count(ifOperStatus{job="snmp"})')
        n = int(float(res[0]["value"][1])) if res else 0
        return n >= 15, f"{n} interfaces discovered"

    def traffic():
        res = prom_query(prom, 'sum(rate(ifHCInOctets{job="snmp"}[2m])) * 8')
        bps = float(res[0]["value"][1]) if res else 0.0
        return bps > 0, f"{bps / 1e9:.2f} Gbit/s inbound across all interfaces"

    def icmp():
        res = prom_query(prom, 'probe_success{job="blackbox_icmp"}')
        up = {r["metric"]["device"] for r in res if r["value"][1] == "1"}
        return DEVICES - {"dc1-wan-rtr01"} <= up, f"ICMP up: {', '.join(sorted(up)) or 'none'}"

    def http():
        res = prom_query(prom, 'probe_success{job="blackbox_http"}')
        down = [r["metric"]["instance"] for r in res if r["value"][1] != "1"]
        return bool(res) and not down, f"{len(res)} HTTP checks, down: {down or 'none'}"

    def stack_up():
        res = prom_query(prom, 'up{job=~"prometheus|alertmanager|snmp_exporter|blackbox_exporter|grafana"}')
        down = [r["metric"]["job"] for r in res if r["value"][1] != "1"]
        return len(res) == 5 and not down, f"{len(res)} components scraped, down: {down or 'none'}"

    def rules():
        groups = get(f"{prom}/api/v1/rules")["data"]["groups"]
        n = sum(len(g["rules"]) for g in groups)
        bad = [r["name"] for g in groups for r in g["rules"] if r.get("health") == "err"]
        return n > 0 and not bad, f"{n} rules loaded, unhealthy: {bad or 'none'}"

    def am_ready():
        get(f"{am}/-/ready")
        return True, "ready"

    def grafana_health():
        h = get(f"{graf}/api/health")
        return h.get("database") == "ok", f"database {h.get('database')}, version {h.get('version')}"

    def dashboards():
        found = {d["uid"] for d in get(f"{graf}/api/search?type=dash-db", auth=auth)}
        missing = DASHBOARD_UIDS - found
        return not missing, f"missing: {sorted(missing)}" if missing else "all 4 dashboards provisioned"

    def demo_alerts():
        alerts = get(f"{prom}/api/v1/alerts")["data"]["alerts"]
        firing = {a["labels"]["alertname"] for a in alerts if a["state"] == "firing"}
        missing = DEMO_ALERTS - firing
        return not missing, f"firing: {sorted(firing)}; missing: {sorted(missing) or 'none'}"

    checks = [
        ("Prometheus scrapes all monitoring components", stack_up),
        ("Prometheus alert rules loaded", rules),
        ("SNMP polling of every simulated device", snmp_up),
        ("IF-MIB interfaces discovered", interfaces),
        ("Interface counters increasing", traffic),
        ("ICMP probes to devices", icmp),
        ("HTTP health probes", http),
        ("Alertmanager ready", am_ready),
        ("Grafana healthy", grafana_health),
        ("Grafana dashboards provisioned", dashboards),
    ]
    if args.expect_demo_alerts:
        checks.append(("Demo faults raise their alerts", demo_alerts))
    return [check(name, fn) for name, fn in checks]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prometheus", default="http://localhost:9090")
    p.add_argument("--alertmanager", default="http://localhost:9093")
    p.add_argument("--grafana", default="http://localhost:3000")
    p.add_argument("--grafana-user", default="admin")
    p.add_argument("--grafana-password", default="admin")
    p.add_argument("--wait", type=float, default=180, help="seconds to keep retrying (default: 180)")
    p.add_argument("--expect-demo-alerts", action="store_true",
                   help="also require the demo alerts to be firing (run ~5 minutes after start)")
    args = p.parse_args()

    deadline = time.monotonic() + args.wait
    while True:
        results = run_checks(args)
        if all(ok for ok, _ in results) or time.monotonic() >= deadline:
            break
        print(f"waiting... {sum(ok for ok, _ in results)}/{len(results)} checks passing")
        time.sleep(10)
    for _, line in results:
        print(line)
    failed = sum(not ok for ok, _ in results)
    print(f"\n{len(results) - failed}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
