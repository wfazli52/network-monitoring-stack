# DeviceLowMemory

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | CISCO-PROCESS-MIB `cpmCPUMemoryFree` / `Used` | free memory < 10% for 10 minutes |

## What it means
The device is running out of processor memory. When it runs out, new routing table entries,
SSH sessions and SNMP requests fail, and some platforms reload.

## First checks
1. `show processes memory sorted` — which process holds the memory? Is it growing (leak)?
2. `show memory statistics` and compare with the same platform elsewhere in the DC.
3. Large routing/ARP/MAC tables? `show ip route summary`, `show mac address-table count`.
4. Known bug? Check the IOS XE release notes for memory leaks in the running version.

## Fix / mitigation
- Leak in a known process: plan a reload in a maintenance window, then upgrade to a fixed release.
- Table growth: summarise routes, check for a MAC flood / loop.

## Escalation
Ticket to the **network team**; vendor TAC for suspected leaks. Page only if free memory keeps
dropping quickly on a core/WAN device.
