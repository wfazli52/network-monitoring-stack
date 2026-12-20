#!/bin/sh
# Start a simulated SNMP agent. Runs as root only long enough to apply optional
# tc/netem impairment and bind UDP/161, then snmpsim drops to the snmpsim user.
set -eu

if [ -n "${NETEM:-}" ]; then
  # shellcheck disable=SC2086  # NETEM is intentionally word-split into tc arguments
  if tc qdisc replace dev eth0 root netem ${NETEM}; then
    echo "netem applied on eth0: ${NETEM}"
  else
    echo "WARNING: could not apply netem (is NET_ADMIN granted?); continuing without impairment" >&2
  fi
fi

exec snmpsim-command-responder \
  --data-dir=/data \
  --cache-dir=/tmp/snmpsim \
  --agent-udpv4-endpoint=0.0.0.0:161 \
  --process-user=snmpsim \
  --process-group=snmpsim
