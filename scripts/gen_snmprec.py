#!/usr/bin/env python3
"""Generate snmpsim data files (.snmprec) for the simulated data-center devices.

Each device gets ``snmpsim/data/<device>/public.snmprec`` so snmpsim answers on the
community string ``public``. The records model the parts of a Cisco walk that the
monitoring stack uses: SNMPv2-MIB system group, IF-MIB ifTable/ifXTable,
CISCO-PROCESS-MIB CPU/memory and CISCO-ENVMON-MIB temperature.

Counters use snmpsim's ``numeric`` variation module so they keep increasing while
the simulator runs, which gives Grafana real traffic graphs.

Run:  python scripts/gen_snmprec.py
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "snmpsim" / "data"

# snmprec type tags
INTEGER, OCTETS, OCTETS_HEX, OID, COUNTER32, GAUGE32, TIMETICKS, COUNTER64 = (
    "2", "4", "4x", "6", "65", "66", "67", "70")

SYS = "1.3.6.1.2.1.1"
IF_NUMBER = "1.3.6.1.2.1.2.1.0"
IF_TABLE = "1.3.6.1.2.1.2.2.1"
IFX_TABLE = "1.3.6.1.2.1.31.1.1.1"
CPM_CPU = "1.3.6.1.4.1.9.9.109.1.1.1.1"
ENVMON_TEMP = "1.3.6.1.4.1.9.9.13.1.3.1"


@dataclass
class Interface:
    index: int
    name: str          # ifName, e.g. Te1/0/1
    descr: str         # ifDescr, e.g. TenGigabitEthernet1/0/1
    alias: str         # ifAlias (the "description" line in IOS)
    speed_mbps: int
    admin_up: bool = True
    oper_up: bool = True
    util: float = 0.2          # average utilisation of the link, 0..1
    error_ratio: float = 0.0   # fraction of received packets with errors


@dataclass
class Device:
    name: str
    descr: str
    object_id: str
    location: str
    uptime_days: float
    cpu_pct: float
    temp_c: float
    mem_used_kb: int
    mem_free_kb: int
    interfaces: list[Interface] = field(default_factory=list)


def ten_gig(index: int, port: str, alias: str, **kw) -> Interface:
    return Interface(index, f"Te{port}", f"TenGigabitEthernet{port}", alias, 10_000, **kw)


def gig(index: int, port: str, alias: str, **kw) -> Interface:
    return Interface(index, f"Gi{port}", f"GigabitEthernet{port}", alias, 1_000, **kw)


DEVICES = [
    Device(
        name="dc1-wan-rtr01",
        descr="Cisco IOS XE Software, Version 17.09.04a, ISR4451-X/K9 (simulated)",
        object_id="1.3.6.1.4.1.9.1.1861",
        location="DC1 / Row A / Rack A01 (MDF)",
        uptime_days=212.4, cpu_pct=22, temp_c=38, mem_used_kb=1_450_000, mem_free_kb=2_550_000,
        interfaces=[
            gig(1, "0/0/0", "WAN: ISP-A circuit 100M", util=0.45),
            gig(2, "0/0/1", "LAN: to dc1-core-sw01 Te1/0/1", util=0.35),
            gig(3, "0/0/2", "WAN: ISP-B backup circuit", oper_up=False, util=0.0),
            gig(4, "0/0/3", "unused", admin_up=False, oper_up=False, util=0.0),
        ],
    ),
    Device(
        name="dc1-core-sw01",
        descr="Cisco IOS XE Software, Version 17.12.03, Catalyst L3 Switch C9500-24Y4C (simulated)",
        object_id="1.3.6.1.4.1.9.1.2494",
        location="DC1 / Row A / Rack A01 (MDF)",
        uptime_days=148.9, cpu_pct=14, temp_c=41, mem_used_kb=3_200_000, mem_free_kb=4_800_000,
        interfaces=[
            ten_gig(1, "1/0/1", "Uplink: dc1-wan-rtr01 Gi0/0/1", util=0.035),
            ten_gig(2, "1/0/2", "Downlink: dc1-r01-tor01 Te1/1/1", util=0.30),
            ten_gig(3, "1/0/3", "Downlink: dc1-r02-tor01 Te1/1/1", util=0.25),
            ten_gig(4, "1/0/4", "Downlink: dc1-r03-tor01 (rack not yet cabled)",
                    admin_up=False, oper_up=False, util=0.0),
        ],
    ),
    Device(
        name="dc1-r01-tor01",
        descr="Cisco IOS XE Software, Version 17.12.03, Catalyst L3 Switch C9300-48P (simulated)",
        object_id="1.3.6.1.4.1.9.1.2495",
        location="DC1 / Row B / Rack B01",
        uptime_days=96.2, cpu_pct=31, temp_c=44, mem_used_kb=880_000, mem_free_kb=1_120_000,
        interfaces=[
            gig(1, "1/0/1", "srv: esx-b01-01 vmnic0", util=0.40),
            gig(2, "1/0/2", "srv: esx-b01-02 vmnic0", util=0.55),
            # Bad cable / dirty optic: CRC errors on ~3% of received frames.
            gig(3, "1/0/3", "srv: backup-b01-01 eth0", util=0.30, error_ratio=0.03),
            gig(4, "1/0/4", "srv: idrac-b01 mgmt", util=0.01),
            ten_gig(5, "1/1/1", "Uplink: dc1-core-sw01 Te1/0/2", util=0.30),
        ],
    ),
    Device(
        name="dc1-r02-tor01",
        descr="Cisco IOS XE Software, Version 17.12.03, Catalyst L3 Switch C9300-48P (simulated)",
        object_id="1.3.6.1.4.1.9.1.2495",
        location="DC1 / Row B / Rack B02",
        uptime_days=0.0,  # freshly rebooted: demonstrates the DeviceRebooted alert
        cpu_pct=18, temp_c=39, mem_used_kb=760_000, mem_free_kb=1_240_000,
        interfaces=[
            gig(1, "1/0/1", "srv: k8s-b02-01 eno1", util=0.60),
            gig(2, "1/0/2", "srv: k8s-b02-02 eno1", util=0.50),
            gig(3, "1/0/3", "srv: k8s-b02-03 eno1", util=0.45),
            ten_gig(4, "1/1/1", "Uplink: dc1-core-sw01 Te1/0/3", util=0.25),
        ],
    ),
]

AVG_FRAME_BYTES = 800  # used to derive packet counters from octet counters


def counter(tag: str, per_second: float, jitter: float = 0.2) -> tuple[str, str]:
    """A cumulative counter that grows by ~per_second every second.

    snmpsim adds ``offset * elapsed_seconds`` plus ``sin(t) * scale`` on every
    poll, so the counter always rises but the per-poll rate wobbles like real
    traffic. ``scale`` is sized for the 30s SNMP scrape interval so the per-poll
    increase never goes negative (snmpsim would then freeze the counter).
    """
    if per_second <= 0:
        return tag, "0"
    scale = per_second * 30 * jitter
    return (f"{tag}:numeric",
            f"cumulative=1,offset={per_second:.0f},function=sin,scale={scale:.0f},wrap=1")


def gauge_wave(tag: str, base: float, amplitude: float, period_s: float = 600) -> tuple[str, str]:
    """A gauge that slowly oscillates around ``base`` (CPU, temperature)."""
    rate = 6.283185 / period_s
    return (f"{tag}:numeric",
            f"function=sin,rate={rate:.6f},scale={amplitude},offset={base},min=0")


def device_records(dev: Device) -> list[tuple[str, str, str]]:
    recs: list[tuple[str, str, str]] = []

    def add(oid: str, tag: str, value) -> None:
        recs.append((oid, tag, str(value)))

    add(f"{SYS}.1.0", OCTETS, dev.descr)
    add(f"{SYS}.2.0", OID, dev.object_id)
    # sysUpTime in hundredths of a second, rising 100 ticks per second.
    initial_ticks = int(dev.uptime_days * 86400 * 100)
    add(f"{SYS}.3.0", f"{TIMETICKS}:numeric", f"rate=100,initial={initial_ticks}")
    add(f"{SYS}.4.0", OCTETS, "noc@example.net")
    add(f"{SYS}.5.0", OCTETS, dev.name)
    add(f"{SYS}.6.0", OCTETS, dev.location)
    add(f"{SYS}.7.0", INTEGER, 6)

    add(IF_NUMBER, INTEGER, len(dev.interfaces))
    for i in dev.interfaces:
        x = i.index
        bytes_per_s = i.speed_mbps * 1_000_000 / 8 * i.util if i.oper_up else 0
        in_bps, out_bps = bytes_per_s, bytes_per_s * 0.7
        in_pps, out_pps = in_bps / AVG_FRAME_BYTES, out_bps / AVG_FRAME_BYTES
        mac = f"00a3d1{(zlib.crc32(dev.name.encode()) & 0xFFFF):04x}{x:02x}"
        add(f"{IF_TABLE}.1.{x}", INTEGER, x)
        add(f"{IF_TABLE}.2.{x}", OCTETS, i.descr)
        add(f"{IF_TABLE}.3.{x}", INTEGER, 6)  # ethernetCsmacd
        add(f"{IF_TABLE}.4.{x}", INTEGER, 9198 if i.speed_mbps >= 10_000 else 1500)
        add(f"{IF_TABLE}.5.{x}", GAUGE32, min(i.speed_mbps * 1_000_000, 4_294_967_295))
        add(f"{IF_TABLE}.6.{x}", OCTETS_HEX, mac[:12])
        add(f"{IF_TABLE}.7.{x}", INTEGER, 1 if i.admin_up else 2)
        add(f"{IF_TABLE}.8.{x}", INTEGER, 1 if i.oper_up else 2)
        add(f"{IF_TABLE}.9.{x}", TIMETICKS, 4200)
        add(f"{IF_TABLE}.13.{x}", *counter(COUNTER32, in_pps * 0.00002))   # ifInDiscards
        add(f"{IF_TABLE}.14.{x}", *counter(COUNTER32, in_pps * i.error_ratio, jitter=0.1))  # ifInErrors
        add(f"{IF_TABLE}.19.{x}", *counter(COUNTER32, out_pps * 0.00001))  # ifOutDiscards
        add(f"{IF_TABLE}.20.{x}", COUNTER32, 0)                             # ifOutErrors

        add(f"{IFX_TABLE}.1.{x}", OCTETS, i.name)
        add(f"{IFX_TABLE}.6.{x}", *counter(COUNTER64, in_bps))     # ifHCInOctets
        add(f"{IFX_TABLE}.7.{x}", *counter(COUNTER64, in_pps))     # ifHCInUcastPkts
        add(f"{IFX_TABLE}.10.{x}", *counter(COUNTER64, out_bps))   # ifHCOutOctets
        add(f"{IFX_TABLE}.11.{x}", *counter(COUNTER64, out_pps))   # ifHCOutUcastPkts
        add(f"{IFX_TABLE}.15.{x}", GAUGE32, i.speed_mbps)          # ifHighSpeed
        add(f"{IFX_TABLE}.18.{x}", OCTETS, i.alias)

    # CISCO-PROCESS-MIB: one CPU entry (index 1)
    add(f"{CPM_CPU}.8.1", *gauge_wave(GAUGE32, dev.cpu_pct, 6))   # cpmCPUTotal5minRev
    add(f"{CPM_CPU}.12.1", GAUGE32, dev.mem_used_kb)              # cpmCPUMemoryUsed
    add(f"{CPM_CPU}.13.1", GAUGE32, dev.mem_free_kb)              # cpmCPUMemoryFree

    # CISCO-ENVMON-MIB: inlet temperature sensor (index 1)
    add(f"{ENVMON_TEMP}.2.1", OCTETS, "Inlet Temp Sensor")
    add(f"{ENVMON_TEMP}.3.1", *gauge_wave(GAUGE32, dev.temp_c, 2))
    add(f"{ENVMON_TEMP}.6.1", INTEGER, 1)  # normal

    # snmpsim needs records in OID order for GETNEXT/GETBULK walks.
    recs.sort(key=lambda r: tuple(int(p) for p in r[0].split(".")))
    return recs


def main() -> None:
    for dev in DEVICES:
        out_dir = DATA_DIR / dev.name
        out_dir.mkdir(parents=True, exist_ok=True)
        lines = [f"{oid}|{tag}|{value}" for oid, tag, value in device_records(dev)]
        (out_dir / "public.snmprec").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {out_dir.relative_to(ROOT)}/public.snmprec ({len(lines)} records)")


if __name__ == "__main__":
    main()
