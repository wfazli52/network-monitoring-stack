# SNMPPollingFailed

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | snmp_exporter | `up{job="snmp"} == 0` for 5 minutes |

## What it means
Prometheus asked snmp_exporter to walk the device and the walk failed (timeout, wrong community,
or the agent refused). The device may be perfectly healthy, but its interface, CPU and temperature
data are stale, so other alerts for it **cannot fire**. Treat it as a monitoring blind spot.

## First checks
1. Does the device answer ping? If `DeviceUnreachable` is also firing, work that alert instead.
2. Look at the scrape error: Prometheus → *Status → Targets* → job `snmp`, or
   `curl "http://localhost:9116/snmp?target=<device>&module=cisco_dc&auth=dc_public_v2"`.
3. Test SNMP from the monitoring host: `snmpwalk -v2c -c <community> <device> 1.3.6.1.2.1.1`.
4. On the device: `show snmp`, `show running-config | include snmp-server`,
   and any ACL applied to the community (`snmp-server community <x> RO <acl>`).
   Was the monitoring server's IP removed from the ACL?
5. Check `scrape_duration_seconds{job="snmp"}`: walks that creep up to the 25s timeout point to a
   busy control plane (`show processes cpu sorted`) or a lossy path.

## Fix / mitigation
- Restore the community/ACL entry, or update `snmp_exporter/snmp.yml` if the community was rotated.
- Slow walks: reduce what is walked, raise `timeout`, or lower `max_repetitions` in the module.

## Escalation
Ticket to the **network team**. Raise to the on-call only if it affects a core/WAN device for more
than 30 minutes (no visibility on critical links).
