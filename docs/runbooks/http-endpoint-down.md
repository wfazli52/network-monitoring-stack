# HTTPEndpointDown

| Severity | Team | Source | Fires when |
|---|---|---|---|
| critical | noc | blackbox_exporter `http_2xx` | `probe_success{job="blackbox_http"} == 0` for 2 minutes |

## What it means
An HTTP(S) health endpoint did not return a 2xx status in time. In this stack these are the
monitoring tools themselves (Grafana, Prometheus, Alertmanager); in production they would be the
web services the network delivers.

## First checks
1. Prometheus → *Explore*: `probe_http_status_code{instance="<url>"}` and `probe_failed_due_to_regex`.
   0 = no response at all (DNS/TCP/TLS failure); 4xx/5xx = the app answered with an error.
2. `probe_http_duration_seconds` by phase: which phase failed — `resolve`, `connect`, `tls`,
   `processing`?
3. `curl -v <url>` from the monitoring host.
4. For the lab: `docker compose ps` and `docker compose logs <service>`.

## Fix / mitigation
- Service down: restart it (`docker compose restart <service>`) and read its logs for the cause.
- DNS/TCP failure: check the network path and firewall (see TCPServiceDown).

## Escalation
Page the **service owner** (app team). Involve the network team only if the TCP connect phase fails.
