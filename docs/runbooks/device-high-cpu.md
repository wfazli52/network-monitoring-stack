# DeviceHighCPU

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | CISCO-PROCESS-MIB `cpmCPUTotal5minRev` | 5-minute CPU average > 80% for 10 minutes |

## What it means
The control plane is busy. Forwarding on hardware switches is mostly done in ASICs, but a pegged CPU
delays routing protocol hellos, SNMP, SSH and ARP, and can drop OSPF/BGP/STP adjacencies.

## First checks
1. `show processes cpu sorted 5min` — which process? Typical culprits: `IP Input` (traffic punted
   to CPU), `ARP Input` (ARP storm / scanning), `SNMP ENGINE` (polling too aggressive),
   `Spanning Tree` (topology changes).
2. `show processes cpu history` — sudden spike or slow climb?
3. `show interfaces | include line protocol|broadcasts` — a broadcast storm or loop shows up here.
4. `show spanning-tree detail | include ieee|occurr|from|is exec` — frequent topology changes?
5. Check whether a new monitoring/backup job started polling the device.

## Fix / mitigation
- Loop/storm: shut the offending access port, enable storm-control and BPDU guard on edge ports.
- SNMP load: increase the scrape interval or trim the walked OIDs.
- Punted traffic: review CoPP (control-plane policing) policy.

## Escalation
Ticket to the **network team**. Page the on-call if routing adjacencies are flapping or the device
becomes unreachable.
