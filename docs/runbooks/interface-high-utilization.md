# InterfaceHighUtilization

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | IF-MIB `ifHCInOctets`, `ifHCOutOctets`, `ifHighSpeed` | busiest direction > 90% of line rate for 15 minutes |

## What it means
The link is close to full. Above ~90% sustained, queues build up and latency, jitter and discards
rise. For an uplink this affects everything behind it.

## First checks
1. *Network Interfaces* → "Throughput" and "Top 10 busiest interfaces": one direction or both?
   Expected (backup window, replication) or new?
2. Who is sending? Check the busiest server ports on the ToR, or NetFlow/sFlow if available.
3. Port-channel: are all members up and is traffic balanced? `show etherchannel summary`,
   `show etherchannel load-balance`.
4. WAN: is the backup circuit down and everything on one link (see `InterfaceDown`)?

## Fix / mitigation
- Short term: move or rate-limit the heavy flow (reschedule the backup job).
- Long term: capacity upgrade or add port-channel members; record the trend for capacity planning.

## Escalation
Ticket to the **network team** (capacity). Page the on-call only if it is a WAN/core link and users
report impact.
