# MonitoringTargetDown

| Severity | Team | Source | Fires when |
|---|---|---|---|
| critical | noc | Prometheus `up` | a monitoring component (Alertmanager, exporters, Grafana) cannot be scraped for 2 minutes |

## What it means
Part of the monitoring system itself is down. If snmp_exporter or blackbox_exporter is down,
**every** SNMP or probe alert stops working, so you are blind until it is fixed. (If Alertmanager is
down, this alert cannot be delivered either — check the Prometheus *Alerts* page directly.)

## First checks
1. Prometheus → *Status → Targets*: which job, and what is the scrape error?
2. `docker compose ps` — is the container running, restarting, or exited?
3. `docker compose logs --tail 100 <service>` — config error after a change? Out of memory?
4. Config changed recently? Validate it: `promtool check config`, `amtool check-config`,
   `blackbox_exporter --config.check`, `snmp_exporter --dry-run`.

## Fix / mitigation
- `docker compose up -d <service>` after fixing the config; `docker compose restart <service>` if it hung.
- Roll back the last config change if it broke the service.

## Escalation
Whoever owns the monitoring platform (NOC). Raise priority if it lasts more than 15 minutes:
during that time no network alert can fire.
