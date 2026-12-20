# HighLatency

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | noc | blackbox_exporter ICMP `probe_icmp_duration_seconds{phase="rtt"}` | 5-minute average RTT > 50 ms for 5 minutes |

## What it means
Round-trip time from the monitoring server to the device is high. Inside a data center RTT should be
well under 1 ms, so even 5-10 ms is unusual; 50 ms+ means congestion, a long/backup path, or a busy
device answering pings slowly (ICMP to the control plane is low priority).

## First checks
1. *Latency & Packet Loss* dashboard: one device or many? Many devices behind the same uplink point
   at that uplink.
2. `traceroute <device>` / `mtr <device>` — which hop adds the delay?
3. Is traffic taking a backup path? `show ip route <dest>`, check routing changes and whether a
   primary link is down.
4. Is the device CPU high (`DeviceHighCPU`)? Pings to a busy CPU are slow even if transit traffic is fine.
5. Is the link congested? Check utilisation and discards on the path.
6. For WAN/ISP links: compare with the carrier's SLA and their status page.

## Fix / mitigation
- Congestion: see [interface-high-utilization.md](interface-high-utilization.md).
- Wrong path: fix the routing (metric/cost) or restore the primary link.
- Carrier: open a ticket with the ISP with timestamps, traceroutes and RTT graphs.

## Escalation
NOC ticket. Escalate to the **network on-call** if latency affects production applications or the
WAN SLA is breached.

## Demo note
`dc1-wan-rtr01` runs behind `tc netem delay 70ms 15ms loss 10%`, so this alert fires in the lab.
