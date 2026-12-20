# InterfaceFlapping

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | IF-MIB `ifOperStatus` | more than 4 state changes in 15 minutes |

## What it means
The link keeps going up and down. Each flap can trigger spanning-tree/routing reconvergence and drop
traffic, which is often worse than a link that stays down.

## First checks
1. `show logging | include <port>` — how often, and is there a pattern (every few seconds vs hourly)?
2. `show interfaces <port>` — CRC/input errors and `carrier transitions` counter.
3. Fibre: `show interfaces <port> transceiver detail` — Rx power near the low threshold flaps.
4. Speed/duplex or auto-negotiation mismatch with the far end.
5. Server side: NIC teaming/bonding misconfiguration, or a server rebooting in a loop.

## Fix / mitigation
- Replace cable/optic, clean fibre ends, hard-set speed/duplex if negotiation is the problem.
- Stop the impact while you investigate: `shutdown` the port if the path is redundant, or configure
  `link state` dampening (`dampening` on IOS XE interfaces).

## Escalation
Ticket to the **network team**. Page the on-call if it is an uplink and the flapping is causing
reconvergence (STP topology changes, OSPF/BGP neighbour resets).
