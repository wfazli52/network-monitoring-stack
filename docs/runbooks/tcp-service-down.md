# TCPServiceDown

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | noc | blackbox_exporter `tcp_connect` | `probe_success{job="blackbox_tcp"} == 0` for 2 minutes |

## What it means
A TCP connection to `host:port` could not be opened: nothing listening (RST), a firewall/ACL dropping
the SYN (timeout), or the host is unreachable. The upstream DNS checks (`1.1.1.1:53`, `8.8.8.8:53`)
test whether the data center can reach the internet.

## First checks
1. Does the host answer ping? If not, it is a reachability problem, not a service problem.
2. `Test-NetConnection <host> -Port <port>` (Windows) or `nc -vz <host> <port>` — refused vs timed out.
   Refused = host reachable, service not listening. Timeout = filtered or routed nowhere.
3. Recent firewall/ACL change? Check `show access-lists` hit counters on the path and the firewall logs.
4. For the internet DNS checks: is the WAN up (`InterfaceDown` on `dc1-wan-rtr01`)? Is NAT working?
   `show ip nat translations | include :53`.

## Fix / mitigation
- Service not listening: restart it / escalate to the owner.
- Filtered: roll back or fix the ACL/firewall rule via change control.
- Internet unreachable: follow the WAN runbooks; contact the ISP.

## Escalation
NOC ticket to the service owner; network on-call if internet reachability for the whole site is lost.
