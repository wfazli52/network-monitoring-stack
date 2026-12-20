# PrometheusRuleFailures

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | noc | Prometheus `prometheus_rule_evaluation_failures_total` | any rule evaluation failed in the last 10 minutes |

## What it means
Prometheus tried to evaluate a recording/alerting rule and got an error (for example
"many-to-many matching not allowed" after a label change). The affected alert **silently stops
working** until the rule is fixed.

## First checks
1. Prometheus → *Status → Rules* (or *Alerts*) shows the failing rule and the exact error.
2. `docker compose logs prometheus | grep -i "rule"`.
3. What changed? New labels on targets, a renamed metric in `snmp.yml`, an edited rules file.
4. Validate locally: `promtool check rules prometheus/rules/*.yml` and
   `promtool test rules prometheus/tests/*.yml`.

## Fix / mitigation
Fix the expression (add `on(...)` / `ignoring(...)`, aggregate away duplicate labels), run the unit
tests, then reload Prometheus: `curl -X POST http://localhost:9090/-/reload`.

## Escalation
Monitoring platform owner (NOC). No paging needed unless a critical alert is affected.
