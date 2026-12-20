# Network Monitoring Stack — SNMP, Probes, Dashboards and Alerting for a Simulated Data Center

A complete, Docker-based network monitoring platform of the kind a NOC or data center operations team
runs: **Prometheus** collects SNMP and probe data, **Grafana** shows it, **Alertmanager** routes
alerts, and every alert links to a **runbook**. It polls four simulated Cisco devices, so the whole
thing runs on a laptop with no network hardware.

![stack](https://img.shields.io/badge/stack-Prometheus%20%7C%20Grafana%20%7C%20Alertmanager-orange)
![protocols](https://img.shields.io/badge/protocols-SNMPv2c%20%7C%20ICMP%20%7C%20HTTP%20%7C%20TCP-blue)
![tests](https://img.shields.io/badge/tests-pytest%20%2B%20promtool-green)

**What it demonstrates**

- SNMP monitoring with standard MIBs: IF-MIB (interface status, 64-bit traffic counters, errors,
  discards), SNMPv2-MIB (uptime), CISCO-PROCESS-MIB (CPU, memory), CISCO-ENVMON-MIB (temperature).
- Active probing with blackbox_exporter: ICMP latency and loss, HTTP health checks, TCP port checks.
- 17 alert rules with severities, routing, inhibition (no alert storms when a device dies) and
  **promtool unit tests**.
- A runbook per alert with Cisco IOS XE commands and the physical checks a DC technician does at the rack.
- Four provisioned Grafana dashboards, including a rack-by-rack **Data Center Overview**.
- A small Python tool that pings/TCP-checks a host list and writes CSV + HTML uptime reports.

## Architecture

```mermaid
flowchart LR
    subgraph DC1["Simulated data center (Docker network dcnet)"]
        direction TB
        RTR["dc1-wan-rtr01<br/>ISR4451-X · Rack A01<br/><i>netem: 70 ms, 10% loss</i>"]
        CORE["dc1-core-sw01<br/>C9500 · Rack A01"]
        TOR1["dc1-r01-tor01<br/>C9300 · Rack B01"]
        TOR2["dc1-r02-tor01<br/>C9300 · Rack B02"]
        PDU["dc1-r03-pdu01<br/>Rack B03 · <i>unreachable on purpose</i>"]
    end

    SNMP["snmp_exporter<br/>:9116"]
    BB["blackbox_exporter<br/>:9115"]
    PROM["Prometheus<br/>:9090<br/>scrape · store · evaluate rules"]
    AM["Alertmanager<br/>:9093<br/>group · inhibit · route"]
    GRAF["Grafana<br/>:3000<br/>4 dashboards"]
    RB[("docs/runbooks<br/>one per alert")]
    NOC(["NOC engineer / DC technician"])

    SNMP -- "SNMPv2c GETBULK<br/>UDP 161" --> RTR & CORE & TOR1 & TOR2
    BB -- "ICMP echo" --> RTR & CORE & TOR1 & TOR2 & PDU
    BB -- "HTTP / TCP" --> GRAF & PROM & AM
    PROM -- "/snmp?target=" --> SNMP
    PROM -- "/probe?target=" --> BB
    PROM -- "firing alerts" --> AM
    GRAF -- "PromQL" --> PROM
    AM -- "email / Slack / pager<br/>(examples in config)" --> NOC
    NOC -. "runbook_url" .-> RB
    NOC -- "dashboards" --> GRAF
```

Simulated topology (what the dashboards and alerts describe):

```mermaid
flowchart TB
    ISPA(("ISP-A")) --- |"Gi0/0/0 · 100M"| RTR
    ISPB(("ISP-B backup")) -.- |"Gi0/0/2 · DOWN"| RTR
    RTR["dc1-wan-rtr01"] --- |"Gi0/0/1 ↔ Te1/0/1"| CORE["dc1-core-sw01"]
    CORE --- |"Te1/0/2 ↔ Te1/1/1"| TOR1["dc1-r01-tor01 · Rack B01"]
    CORE --- |"Te1/0/3 ↔ Te1/1/1"| TOR2["dc1-r02-tor01 · Rack B02"]
    TOR1 --- S1["esx-b01-01 / esx-b01-02"]
    TOR1 --- |"Gi1/0/3 · CRC errors"| S2["backup-b01-01"]
    TOR2 --- S3["k8s-b02-01..03"]
```

### How a measurement becomes an alert

1. Prometheus calls `snmp_exporter/snmp?target=dc1-core-sw01&module=cisco_dc` every 30 s.
   snmp_exporter walks the device over SNMP and returns metrics such as
   `ifHCInOctets{device="dc1-core-sw01", ifName="Te1/0/2", ifAlias="Downlink: dc1-r01-tor01 Te1/1/1", rack="A01"}`.
2. Device labels (`site`, `row`, `rack`, `role`, `model`) come from `prometheus/targets/*.yml`,
   so every graph and alert knows where the device physically is.
3. Alert rules (`prometheus/rules/network-alerts.yml`) evaluate every 15 s, e.g. *interface is admin-up
   but oper-down for 2 minutes*.
4. Alertmanager groups alerts per device, sends critical ones to the on-call route, and suppresses
   symptom alerts (interface down, SNMP failed, latency) when the device itself is unreachable.

## Quick start

Requirements: **Docker Desktop** (Windows/macOS) or Docker Engine + Compose v2 (Linux). About 1 GB RAM.

```powershell
git clone <this repo> network-monitoring-stack
cd network-monitoring-stack
docker compose up -d --build
```

Wait about a minute, then open:

| Service | URL | Notes |
|---|---|---|
| Grafana | http://localhost:3000 | login `admin` / `admin` (set your own in `.env`, see `.env.example`). Opens on *Data Center Overview*. |
| Prometheus | http://localhost:9090 | *Status → Targets* shows every device; *Alerts* shows rule state |
| Alertmanager | http://localhost:9093 | grouped, routed, silenced alerts |

Check that everything works (needs Python 3.10+, standard library only):

```powershell
python scripts/smoke_test.py
```

After about 5 minutes the demo faults are firing; verify with:

```powershell
python scripts/smoke_test.py --expect-demo-alerts
```

Stop and remove everything (including stored metrics):

```powershell
docker compose down -v
```

All ports are bound to `127.0.0.1` only, so nothing is exposed to your network.

## Built-in demo faults

The simulator is deliberately not healthy, so there is something to see and practise on:

| Fault | Where | Alert it raises | Runbook |
|---|---|---|---|
| PDU does not answer ping (192.0.2.10, TEST-NET-1) | Rack B03 | `DeviceUnreachable` (critical) | [device-unreachable](docs/runbooks/device-unreachable.md) |
| Backup WAN circuit admin-up / oper-down | dc1-wan-rtr01 Gi0/0/2 | `InterfaceDown` (critical, WAN) | [interface-down](docs/runbooks/interface-down.md) |
| ~3% CRC errors from a bad cable | dc1-r01-tor01 Gi1/0/3 | `InterfaceHighErrorRate` | [interface-high-error-rate](docs/runbooks/interface-high-error-rate.md) |
| WAN path with 70 ms delay and 10% loss (`tc netem`) | dc1-wan-rtr01 | `HighLatency`, `PacketLoss` | [high-latency](docs/runbooks/high-latency.md), [packet-loss](docs/runbooks/packet-loss.md) |
| Switch rebooted just now (uptime starts at 0) | dc1-r02-tor01 | `DeviceRebooted` (first 15 min) | [device-rebooted](docs/runbooks/device-rebooted.md) |
| Unused port shut down | dc1-wan-rtr01 Gi0/0/3 | *none* — admin-down ports correctly do not alert | |

To break something yourself: `docker compose stop dc1-r01-tor01` and watch *Data Center Overview*
turn Rack B01 red, `DeviceUnreachable` fire, and its interface/SNMP alerts get inhibited.
`docker compose start dc1-r01-tor01` brings it back.

## Dashboards

| Dashboard | What it answers |
|---|---|
| **Data Center Overview** (home) | Is anything down, and where? Devices up/down, firing alerts, rack status tiles (a rack is red if any device in it fails), device inventory with uptime/CPU/temp/RTT, firing alert table. |
| **Network Interfaces** | Throughput in/out per port, utilisation vs line rate, top talkers, errors, discards, error ratio, admin/oper status table. Filter by device and interface. |
| **Device Uptime & Health** | Uptime, restarts in 24h, ping availability %, CPU, memory, temperature, SNMP poll duration. |
| **Latency & Packet Loss** | ICMP RTT and loss per device, HTTP and TCP check status and timings. |

The JSON in `grafana/dashboards/` is generated by `scripts/build_dashboards.py` (one consistent style,
easy to review); a test fails if the JSON and the generator drift apart.

## Alerts

| Alert | Severity | Condition |
|---|---|---|
| DeviceUnreachable | critical | ICMP fails for 2 min |
| SNMPPollingFailed | warning | SNMP walk fails for 5 min |
| DeviceRebooted | warning | sysUpTime < 15 min |
| DeviceHighCPU | warning | CPU 5-min average > 80% for 10 min |
| DeviceLowMemory | warning | free memory < 10% for 10 min |
| DeviceHighTemperature | critical | sensor > 55°C for 5 min |
| InterfaceDown | critical (uplink/WAN) · warning | admin up, oper down (2 / 5 min) |
| InterfaceFlapping | warning | > 4 state changes in 15 min |
| InterfaceHighErrorRate | warning | errors > 1% of packets for 5 min |
| InterfaceHighDiscardRate | warning | discards > 0.5% of packets for 10 min |
| InterfaceHighUtilization | warning | > 90% of line rate for 15 min |
| HighLatency | warning | average RTT > 50 ms for 5 min |
| PacketLoss | warning | > 5% of pings lost over 15 min |
| HTTPEndpointDown | critical | no 2xx for 2 min |
| TCPServiceDown | warning | TCP connect fails for 2 min |
| MonitoringTargetDown | critical | an exporter/Alertmanager/Grafana cannot be scraped |
| PrometheusRuleFailures | warning | a rule fails to evaluate |

Each has a runbook in [`docs/runbooks/`](docs/runbooks/README.md) with *What it means*,
*First checks*, *Fix / mitigation* and *Escalation*.

**Routing** (`alertmanager/alertmanager.yml`): critical → on-call page route; `team=dc-ops`
(temperature) → DC operations; `team=network` → network ticket queue. Receivers ship with commented
email / Slack / webhook examples so the lab runs offline.

## Uptime report utility

`uptime_report/` is a stand-alone Python tool (only dependency: PyYAML) for quick reachability
reports without the full stack, e.g. a scheduled task that emails an HTML report.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python -m uptime_report --hosts hosts.example.yaml
python -m uptime_report --hosts hosts.example.yaml --rounds 10 --interval 30 --html reports/uptime.html
```

- Reads hosts from YAML (`hosts.example.yaml`): name, address, group, `ping: true/false`, `tcp: [ports]`.
- Runs ICMP (system `ping`, no admin rights needed) and TCP connect checks in parallel.
- Appends every result to a CSV history and renders a self-contained HTML report with uptime %,
  average latency and current status per host and check.
- Exit code `0` all up, `1` something down, `2` bad inventory, so it drops straight into
  Task Scheduler, cron or a CI job.

## Testing and validation

```powershell
python -m pytest -v
```

| What | How | Where it runs |
|---|---|---|
| Uptime utility (config parsing, ping output parsing on Windows/Linux/macOS, TCP checks against a real socket, CSV/HTML, CLI exit codes) | pytest | locally + CI |
| Config consistency: YAML/JSON syntax, every alert has a severity and an existing runbook, every runbook is used, every SNMP metric used in alerts/dashboards is exported, every walked OID exists in the simulator data, target files and mounts exist, dashboards match the generator | pytest (`tests/test_repo_configs.py`) | locally + CI |
| Alert logic (e.g. uplink down is critical but a shut port does not alert; 1.01% CRC errors fire, a clean port does not) | `promtool test rules prometheus/tests/network-alerts.test.yml` | CI |
| Prometheus, Alertmanager, blackbox and snmp_exporter configs | `promtool check config`, `amtool check-config`, `--config.check`, `--dry-run` | CI |
| Whole stack: SNMP polling of all devices, counters increasing, probes, dashboards provisioned, demo alerts firing | `docker compose up` + `scripts/smoke_test.py` | CI (GitHub Actions) or locally |

## Repository layout

```
docker-compose.yml          the whole stack
prometheus/
  prometheus.yml            scrape jobs (SNMP, ICMP, HTTP, TCP, self-monitoring)
  targets/*.yml             device inventory with site/row/rack/role labels
  rules/network-alerts.yml  17 alert rules
  tests/                    promtool unit tests for the rules
alertmanager/alertmanager.yml  routing, grouping, inhibition
snmp_exporter/snmp.yml      SNMP module (IF-MIB, Cisco CPU/memory/temperature); generator.yml for real MIBs
blackbox/blackbox.yml       ICMP / HTTP / TCP probe modules
grafana/                    datasource + dashboard provisioning, 4 dashboards (JSON)
snmpsim/                    simulated device image (snmpsim + optional tc netem) and per-device SNMP data
docs/runbooks/              one runbook per alert
uptime_report/              Python uptime/CSV/HTML tool
scripts/                    dashboard + SNMP data generators, post-deploy smoke test
tests/                      pytest suite
```

## Moving to real devices

1. On each switch/router (IOS XE), allow read-only SNMP from the monitoring server only:
   ```
   ip access-list standard SNMP-MONITORING
    permit host <prometheus-host-ip>
   snmp-server community <long-random-string> RO SNMP-MONITORING
   snmp-server location DC1 / Row A / Rack A01
   ```
   (Prefer SNMPv3 `authPriv` in production; add a v3 entry under `auths:` in `snmp.yml`.)
2. Change the community in `snmp_exporter/snmp.yml`, replace the hostnames in
   `prometheus/targets/snmp-devices.yml` with your devices' IPs and rack labels.
3. Remove the `dc1-*` simulator services and the demo PDU target.
4. Uncomment a receiver in `alertmanager/alertmanager.yml` (email, Slack, webhook).
5. Port descriptions matter: alerts treat interfaces whose description starts with `Uplink` or
   `WAN` as critical.

## Notes on the simulation

The SNMP data is synthetic, written by `scripts/gen_snmprec.py` in the structure of a real Cisco walk
(standard OIDs, realistic interface names, descriptions, speeds and sysObjectIDs). Counters are
driven by snmpsim's `numeric` variation module so they increase like live traffic. It is not a
capture from real hardware.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `SNMPPollingFailed` for every device | `docker compose ps` — are the `dc1-*` containers healthy? `docker compose logs dc1-core-sw01` |
| ICMP probes all fail | blackbox needs `NET_RAW`; on some Docker setups the `net.ipv4.ping_group_range` sysctl is refused — remove the `sysctls:` lines, `NET_RAW` alone is enough |
| WAN router shows no latency | `docker compose logs dc1-wan-rtr01` should print `netem applied`; Docker Desktop needs the `NET_ADMIN` capability (already set) |
| Grafana shows "No data" | wait 1-2 minutes for the first scrapes; check Prometheus *Status → Targets* |
| Port 3000/9090/9093 already in use | change the left side of `ports:` in `docker-compose.yml` |
