# InterfaceHighDiscardRate

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | IF-MIB `ifInDiscards`, `ifOutDiscards` | discards > 0.5% of packets for 10 minutes |

## What it means
Packets were dropped **without** being corrupted. Output discards mean the egress queue was full
(congestion or microbursts, e.g. many servers sending to one at the same time). Input discards
usually mean the device could not accept the frame (buffer exhaustion, unknown VLAN/protocol).

## First checks
1. `show interfaces <port> | include drops|discard` and `show platform hardware fed active qos queue
   stats interface <port>` (Catalyst 9k) — which queue is dropping?
2. Is the link near line rate? *Network Interfaces* → "Utilisation". Averages hide microbursts, so
   discards with only 30-50% average use still point to bursts.
3. Speed mismatch: 10G server sending into a 1G port, or many 10G ports into one 10G uplink.
4. Input discards: frames for a VLAN not allowed on the trunk? `show interfaces trunk`.

## Fix / mitigation
- Add capacity (another member in the port-channel, faster uplink) or rebalance servers across ports.
- Tune QoS/buffers (`qos queue-softmax-multiplier` on Catalyst 9k) for bursty storage/backup traffic.
- Fix trunk allowed-VLAN lists.

## Escalation
Ticket to the **network team** with the dashboard screenshot and the busy time window.
