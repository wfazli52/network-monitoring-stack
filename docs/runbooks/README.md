# Runbooks

One runbook per alert. Each alert's `runbook_url` annotation points here, so the link is in every
notification. Every runbook has the same sections: **What it means**, **First checks**,
**Fix / mitigation** and **Escalation**.

| Alert | Severity | Runbook |
|---|---|---|
| DeviceUnreachable | critical | [device-unreachable.md](device-unreachable.md) |
| SNMPPollingFailed | warning | [snmp-polling-failed.md](snmp-polling-failed.md) |
| DeviceRebooted | warning | [device-rebooted.md](device-rebooted.md) |
| DeviceHighCPU | warning | [device-high-cpu.md](device-high-cpu.md) |
| DeviceLowMemory | warning | [device-low-memory.md](device-low-memory.md) |
| DeviceHighTemperature | critical | [device-high-temperature.md](device-high-temperature.md) |
| InterfaceDown | critical (uplink/WAN) / warning | [interface-down.md](interface-down.md) |
| InterfaceFlapping | warning | [interface-flapping.md](interface-flapping.md) |
| InterfaceHighErrorRate | warning | [interface-high-error-rate.md](interface-high-error-rate.md) |
| InterfaceHighDiscardRate | warning | [interface-high-discard-rate.md](interface-high-discard-rate.md) |
| InterfaceHighUtilization | warning | [interface-high-utilization.md](interface-high-utilization.md) |
| HighLatency | warning | [high-latency.md](high-latency.md) |
| PacketLoss | warning | [packet-loss.md](packet-loss.md) |
| HTTPEndpointDown | critical | [http-endpoint-down.md](http-endpoint-down.md) |
| TCPServiceDown | warning | [tcp-service-down.md](tcp-service-down.md) |
| MonitoringTargetDown | critical | [monitoring-target-down.md](monitoring-target-down.md) |
| PrometheusRuleFailures | warning | [prometheus-rule-failures.md](prometheus-rule-failures.md) |

## Severity guide

| Severity | Meaning | Response |
|---|---|---|
| critical | Outage or imminent outage of a shared path (uplink, WAN, rack, cooling) | Page on-call, acknowledge within 15 minutes |
| warning | Degraded, or a single non-redundant component affected | Ticket, fix within the shift / next business day |
| info | Worth knowing, no action required | Review in the daily NOC handover |
