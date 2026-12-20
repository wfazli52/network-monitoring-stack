# InterfaceHighErrorRate

| Severity | Team | Source | Fires when |
|---|---|---|---|
| warning | network | IF-MIB `ifInErrors`, `ifOutErrors`, `ifHC*UcastPkts` | errors > 1% of packets for 5 minutes |

## What it means
Frames are arriving corrupted (CRC/FCS errors, runts, giants, alignment errors). This is almost
always **layer 1**: cable, connector, optic, patch panel, or a duplex mismatch. Corrupted frames are
dropped, so applications see retransmits and slowness rather than an outage.

## First checks
1. `show interfaces <port> | include CRC|errors|runts|giants|collisions`. Clear the counters
   (`clear counters <port>`) and watch whether they keep increasing.
2. Input errors only on this side → the problem is the cable/optic **towards** this port or the
   far-end transmitter. Errors on both ends → the cable/patch panel in the middle.
3. Collisions or late collisions on a full-duplex link → duplex mismatch; check both ends.
4. Fibre: `show interfaces <port> transceiver detail` — Rx/Tx power and temperature within thresholds?
5. *Network Interfaces* dashboard → "Error ratio" — when did it start? Correlate with recent cabling work.

## Fix / mitigation (DC tech)
1. Inspect and clean fibre connectors on both ends (scope → clean → re-scope).
2. Replace the patch cable with a known-good, tested one.
3. Swap the optic; if errors follow the optic, RMA it.
4. Move to a different patch panel port if the panel is suspect.
5. Re-check: error counter must stay flat after `clear counters`.

## Escalation
Ticket to the **network team** / DC ops for cable replacement. Escalate to the on-call if it is an
uplink and errors exceed ~5% (user-visible packet loss).

## Demo note
`dc1-r01-tor01 Gi1/0/3` (backup server) is simulated with ~3% CRC errors, so this alert fires.
