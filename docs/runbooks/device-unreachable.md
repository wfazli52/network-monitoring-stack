# DeviceUnreachable

| Severity | Team | Source | Fires when |
|---|---|---|---|
| critical | noc | blackbox_exporter ICMP | `probe_success{job="blackbox_icmp"} == 0` for 2 minutes |

## What it means
The device has not answered a single ping for at least 2 minutes. Either the device is down
(power, crash, reload loop), or something between the monitoring server and the device is broken
(uplink, VLAN, ACL, routing). Alertmanager suppresses the device's interface, SNMP, latency and loss
alerts while this one fires, so this is usually the root alert to work.

## First checks
1. **How big is it?** Open *Data Center Overview*. One device or a whole rack? A whole rack down
   points to the ToR switch, the rack PDU or the rack's uplink, not the individual devices.
2. **Ping it yourself** from the monitoring host and from a host in another VLAN:
   `ping <device>` / `traceroute <device>`. Note the last hop that answers.
3. **Check the upstream port** on the switch it connects to:
   `show interfaces status | include <port>` and `show logging | include <port>`.
   Look for `notconnect`, `err-disabled`, or a recent link-down log.
4. **Out-of-band:** try the console server / OOB management IP. If the console answers, the device
   is alive and the problem is in-band (mgmt VLAN, ACL, routing).
5. **Physical (DC tech):** at the rack check power LEDs on both PSUs, the PDU outlet status, and the
   link lights on the uplink. Reseat only after recording what you saw.
6. Check the change calendar: was there planned work on this device or its uplink?

## Fix / mitigation
- Power issue: move the PSU to a known-good PDU outlet; open a facilities ticket for the PDU.
- Uplink down: see [interface-down.md](interface-down.md).
- Device hung: power-cycle via the PDU only after the network on-call agrees, and capture
  `show logging` / crashinfo afterwards.

## Escalation
- Core/WAN device or a whole rack: page the **network on-call** immediately.
- Single access device, redundant path still up: ticket to the **network team**, next business hours.
- Hardware failure confirmed: open a vendor TAC case (serial number, `show version`, logs).

## Demo note
`dc1-r03-pdu01` (192.0.2.10, TEST-NET-1) is intentionally unreachable in this lab so the alert
pipeline always has something to show.
