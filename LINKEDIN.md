# LinkedIn and resume copy

## LinkedIn — Projects section

**Title:** Network Monitoring Stack for a Simulated Data Center (SNMP · Prometheus · Grafana)

**Skills:** SNMP · Network Monitoring · Prometheus · Grafana · Alertmanager · Docker · Python · Cisco IOS XE · Data Center Operations · Incident Response

**Description (paste as is):**

> I built a Docker-based network monitoring platform like the ones NOC and data center teams use,
> monitoring a simulated data center of four Cisco devices (WAN router, core switch, two top-of-rack
> switches) so it runs without any hardware.
>
> • Polls devices over SNMPv2c (IF-MIB, CISCO-PROCESS-MIB, CISCO-ENVMON-MIB) for interface status,
>   64-bit traffic counters, CRC errors, discards, CPU, memory, temperature and uptime.
> • Probes reachability with ICMP, HTTP and TCP checks, with simulated WAN latency and packet loss (Linux tc/netem).
> • 17 alert rules (interface down, CRC errors, device unreachable, high latency, packet loss,
>   overheating…), unit tested with promtool and routed by severity in Alertmanager, with inhibition
>   so a dead switch raises one alert, not twenty.
> • A runbook for every alert: what it means, first checks (IOS XE commands and at-the-rack physical
>   checks), fix, and escalation path.
> • Four Grafana dashboards, including a rack-by-rack data center overview.
> • A Python tool that pings and TCP-checks a host list from YAML and produces CSV/HTML uptime reports (pytest-tested).
>
> Stack: Prometheus, Grafana, Alertmanager, snmp_exporter, blackbox_exporter, snmpsim, Docker Compose, Python, GitHub Actions.

## Resume bullets

- Built a containerised network monitoring stack (Prometheus, Grafana, Alertmanager, snmp_exporter,
  blackbox_exporter) that polls Cisco switches and routers over SNMP for interface status, traffic,
  errors, CPU, temperature and uptime, and probes ICMP/HTTP/TCP reachability, latency and packet loss.
- Wrote 17 severity-based alert rules with promtool unit tests and Alertmanager routing and inhibition,
  plus a runbook for every alert covering first checks (IOS XE commands, cabling, optics, cooling) and escalation.
- Developed a Python CLI that checks host reachability from a YAML inventory and generates CSV/HTML
  uptime reports, with 30+ pytest tests and a GitHub Actions pipeline that validates configs and smoke-tests the full stack.
