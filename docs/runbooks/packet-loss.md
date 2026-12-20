# PacketLoss

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | noc | blackbox_exporter ICMP `probe_success` | more than 5% of pings failed over 15 minutes (for 5 minutes) |

## What it means
Some, but not all, pings fail. Total loss is `DeviceUnreachable`; partial loss means an unhealthy path:
congestion drops, a link with CRC errors, a flapping interface, or CoPP rate-limiting ICMP.

## First checks
1. *Latency & Packet Loss* → "Packet loss": which devices, and since when?
2. `ping <device> repeat 1000 size 1400` (IOS) or `mtr -rwc 200 <device>` — where does loss start?
3. Check the interfaces on the path for errors/discards (`InterfaceHighErrorRate`,
   `InterfaceHighDiscardRate`) and flapping.
4. Loss only to the device itself but not **through** it? Control-plane policing may be dropping ICMP;
   check `show policy-map control-plane`.

## Fix / mitigation
- Physical errors: replace cable/optic (see the error-rate runbook).
- Congestion: add capacity or move traffic.
- CoPP: adjust the ICMP class if monitoring pings are being policed.

## Escalation
NOC ticket. Escalate to the **network on-call** if loss is above ~2% on a production path or users
report slowness; to the ISP for WAN circuits.
