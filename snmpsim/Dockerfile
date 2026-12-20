# Simulated SNMP device: snmpsim answering SNMPv2c on UDP/161 from /data/public.snmprec.
# Optional WAN impairment: set NETEM (e.g. "delay 70ms 15ms loss 8%") and grant NET_ADMIN.
FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir snmpsim==1.3.0 cryptography \
 && groupadd --system snmpsim \
 && useradd --system --gid snmpsim --no-create-home snmpsim

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
COPY snmp-healthcheck.py /usr/local/bin/snmp-healthcheck.py
RUN chmod 0755 /usr/local/bin/entrypoint.sh

EXPOSE 161/udp
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
