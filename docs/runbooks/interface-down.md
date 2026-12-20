# InterfaceDown

| Severity | Team | Source | Fires when |
|---|---|---|---|
| critical (uplinks/WAN) · warning (other ports) | network | IF-MIB `ifOperStatus`, `ifAdminStatus` | admin **up** but oper **down** for 2 min (uplink) / 5 min (other) |

## What it means
A port that is configured to be up (`no shutdown`) has no link. Ports that are intentionally shut
(`ifAdminStatus = down`) never alert. Interfaces whose description (`ifAlias`) starts with
`Uplink` or `WAN` are critical because they carry a whole rack or site.

## First checks
1. Which port and what does it connect to? The alert shows `ifName` and the description (`ifAlias`).
   A good port description (`description Uplink: dc1-core-sw01 Te1/0/2`) saves the most time here.
2. On the device:
   - `show interfaces <port>` — `down/down` (no light/cable) vs `up/down` (L2 problem) vs
     `administratively down`.
   - `show interfaces status err-disabled` and `show errdisable recovery`.
   - `show logging | include <port>` — when did it go down; any `%LINK-3-UPDOWN`,
     `%PM-4-ERR_DISABLE`, BPDU guard or port-security violation?
   - Fibre: `show interfaces <port> transceiver detail` — Rx power far below threshold = dirty or
     broken fibre / failed optic.
3. Check the other end of the link (`show cdp neighbors <port> detail` from before the outage, or
   the cabling database).
4. **At the rack (DC tech):** link LEDs on both ends, cable seated, correct patch panel port,
   clean fibre connectors (inspect with a scope, clean, re-test), swap the optic with a known-good one.

## Fix / mitigation
- err-disabled: fix the cause (loop, BPDU on an edge port, port-security), then `shutdown` /
  `no shutdown`.
- Physical: replace patch cable / optic; label the new cable.
- Uplink down on a redundant pair: confirm traffic failed over (`show etherchannel summary`,
  `show spanning-tree`), then fix in normal hours.

## Escalation
- Uplink or WAN circuit with no redundancy left: **network on-call now**; for a carrier circuit open
  a ticket with the ISP (circuit ID is in the description).
- Server port: ticket to the server owner and network team.

## Demo note
`dc1-wan-rtr01 Gi0/0/2` (ISP-B backup circuit) is admin-up/oper-down in the simulator, so the
critical variant fires. `Gi0/0/3` is shut and correctly does **not** alert.
