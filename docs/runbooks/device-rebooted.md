# DeviceRebooted

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | SNMP sysUpTime | `sysUpTime / 100 < 900` (restarted in the last 15 minutes) |

## What it means
The device's uptime counter reset, so the device reloaded, crashed, lost power, or (less often) only
its SNMP agent restarted. The alert clears by itself after 15 minutes of uptime; the job is to find
out **why** it restarted.

## First checks
1. Was it planned? Check the change calendar / maintenance window.
2. `show version | include uptime|returned|reload` — the "System returned to ROM by ..." line gives
   the reason (`power-on`, `reload`, `crash`, `watchdog`).
3. `show logging` around the restart and `dir crashinfo:` for crash files.
4. If the reason is power-on: check both PSUs (`show environment power`) and the PDU/UPS for the rack.
5. Look at *Device Uptime & Health* → "Restarts in the last 24h". More than one is a reload loop.

## Fix / mitigation
- Unplanned crash: save crashinfo and `show tech-support` before anything else; they are lost on the
  next reload on some platforms.
- Power: move to a different PDU feed and raise a facilities ticket.

## Escalation
- Unplanned reload of a core/WAN device, or repeated reloads: **network on-call** + vendor TAC.
- Single planned reload: no escalation, just note it in the change record.

## Demo note
`dc1-r02-tor01` starts with an uptime of 0, so this alert fires for the first 15 minutes after
`docker compose up`.
