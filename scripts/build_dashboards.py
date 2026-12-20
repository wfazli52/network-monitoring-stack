#!/usr/bin/env python3
"""Build the provisioned Grafana dashboards (grafana/dashboards/*.json).

Dashboards are generated from Python so the four of them share one style,
datasource and set of helpers. Edit this file, then run:

    python scripts/build_dashboards.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "grafana" / "dashboards"
DS = {"type": "prometheus", "uid": "prometheus"}

UP_DOWN_MAPPING = [{
    "type": "value",
    "options": {
        "0": {"text": "DOWN", "color": "red", "index": 0},
        "1": {"text": "UP", "color": "green", "index": 1},
    },
}]
IF_STATUS_MAPPING = [{
    "type": "value",
    "options": {
        "1": {"text": "up", "color": "green", "index": 0},
        "2": {"text": "down", "color": "red", "index": 1},
        "3": {"text": "testing", "color": "yellow", "index": 2},
        "5": {"text": "dormant", "color": "blue", "index": 3},
        "7": {"text": "lowerLayerDown", "color": "red", "index": 4},
    },
}]


def thresholds(*steps: tuple[float | None, str]) -> dict:
    return {"mode": "absolute", "steps": [{"value": v, "color": c} for v, c in steps]}


GREEN_ONLY = thresholds((None, "green"))


def target(expr: str, legend: str = "", ref: str = "A", instant: bool = False, table: bool = False) -> dict:
    t = {"datasource": DS, "refId": ref, "expr": expr, "legendFormat": legend or "__auto"}
    if instant:
        t["instant"] = True
        t["range"] = False
    if table:
        t["format"] = "table"
    return t


class Layout:
    """Places panels left-to-right on Grafana's 24-column grid."""

    def __init__(self) -> None:
        self.x = 0
        self.y = 0
        self.row_h = 0
        self.next_id = 1

    def place(self, w: int, h: int) -> dict:
        if self.x + w > 24:
            self.x, self.y, self.row_h = 0, self.y + self.row_h, 0
        pos = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.x += w
        self.row_h = max(self.row_h, h)
        return pos

    def new_id(self) -> int:
        self.next_id += 1
        return self.next_id - 1


def row(lay: Layout, title: str) -> dict:
    if lay.x:
        lay.x, lay.y, lay.row_h = 0, lay.y + lay.row_h, 0
    p = {"type": "row", "id": lay.new_id(), "title": title, "collapsed": False,
         "gridPos": {"x": 0, "y": lay.y, "w": 24, "h": 1}, "panels": []}
    lay.y += 1
    return p


def stat(lay: Layout, title: str, targets: list[dict], w: int = 4, h: int = 4, unit: str = "short",
         th: dict | None = None, mappings: list | None = None, color_mode: str = "background",
         description: str = "", text_size: int | None = None, decimals: int | None = None) -> dict:
    defaults = {"unit": unit, "thresholds": th or GREEN_ONLY, "mappings": mappings or [],
                "color": {"mode": "thresholds"}}
    if decimals is not None:
        defaults["decimals"] = decimals
    options = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
               "colorMode": color_mode, "graphMode": "none", "justifyMode": "center",
               "textMode": "auto", "orientation": "auto", "wideLayout": True}
    if text_size:
        options["text"] = {"valueSize": text_size}
    return {"type": "stat", "id": lay.new_id(), "title": title, "description": description,
            "datasource": DS, "gridPos": lay.place(w, h), "targets": targets,
            "fieldConfig": {"defaults": defaults, "overrides": []}, "options": options}


def timeseries(lay: Layout, title: str, targets: list[dict], w: int = 12, h: int = 8,
               unit: str = "short", description: str = "", overrides: list | None = None,
               th: dict | None = None, threshold_style: str = "off", min_: float | None = None,
               max_: float | None = None, stack: bool = False) -> dict:
    custom = {"drawStyle": "line", "lineWidth": 1, "fillOpacity": 10, "showPoints": "never",
              "spanNulls": False, "axisBorderShow": False,
              "thresholdsStyle": {"mode": threshold_style},
              "stacking": {"mode": "normal" if stack else "none", "group": "A"}}
    defaults = {"unit": unit, "custom": custom, "color": {"mode": "palette-classic"},
                "thresholds": th or GREEN_ONLY}
    if min_ is not None:
        defaults["min"] = min_
    if max_ is not None:
        defaults["max"] = max_
    return {"type": "timeseries", "id": lay.new_id(), "title": title, "description": description,
            "datasource": DS, "gridPos": lay.place(w, h), "targets": targets,
            "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
            "options": {"legend": {"displayMode": "table", "placement": "right", "showLegend": True,
                                   "calcs": ["mean", "max", "lastNotNull"]},
                        "tooltip": {"mode": "multi", "sort": "desc"}}}


def table(lay: Layout, title: str, targets: list[dict], w: int = 24, h: int = 8,
          transformations: list | None = None, overrides: list | None = None,
          description: str = "", sort_by: str | None = None) -> dict:
    options = {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}}
    if sort_by:
        options["sortBy"] = [{"displayName": sort_by, "desc": False}]
    return {"type": "table", "id": lay.new_id(), "title": title, "description": description,
            "datasource": DS, "gridPos": lay.place(w, h), "targets": targets,
            "transformations": transformations or [],
            "fieldConfig": {"defaults": {"custom": {"align": "auto", "filterable": True,
                                                    "cellOptions": {"type": "auto"}},
                                         "thresholds": GREEN_ONLY, "mappings": []},
                            "overrides": overrides or []},
            "options": options}


def bargauge(lay: Layout, title: str, targets: list[dict], w: int = 12, h: int = 8, unit: str = "short",
             th: dict | None = None, min_: float = 0, max_: float | None = None, description: str = "") -> dict:
    defaults = {"unit": unit, "min": min_, "thresholds": th or GREEN_ONLY, "color": {"mode": "thresholds"}}
    if max_ is not None:
        defaults["max"] = max_
    return {"type": "bargauge", "id": lay.new_id(), "title": title, "description": description,
            "datasource": DS, "gridPos": lay.place(w, h), "targets": targets,
            "fieldConfig": {"defaults": defaults, "overrides": []},
            "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                        "orientation": "horizontal", "displayMode": "gradient",
                        "showUnfilled": True, "valueMode": "color", "namePlacement": "left",
                        "sizing": "auto", "minVizHeight": 16, "maxVizHeight": 300}}


def override(name: str, *props: tuple[str, object], by: str = "byName") -> dict:
    return {"matcher": {"id": by, "options": name},
            "properties": [{"id": k, "value": v} for k, v in props]}


def query_var(name: str, label: str, query: str, multi: bool = True) -> dict:
    return {"type": "query", "name": name, "label": label, "datasource": DS,
            "query": {"qryType": 1, "query": query, "refId": f"{name}-var"},
            "definition": query, "refresh": 2, "sort": 1, "multi": multi,
            "includeAll": True, "allValue": ".*",
            "current": {"selected": True, "text": ["All"], "value": ["$__all"]}}


def dashboard(uid: str, title: str, panels: list[dict], description: str,
              variables: list | None = None, refresh: str = "30s", time_from: str = "now-1h") -> dict:
    return {
        "uid": uid, "title": title, "description": description,
        "tags": ["network", "datacenter", "snmp"], "timezone": "browser",
        "editable": True, "graphTooltip": 1, "schemaVersion": 39, "version": 1,
        "refresh": refresh, "time": {"from": time_from, "to": "now"},
        "templating": {"list": variables or []},
        "annotations": {"list": [{
            "builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
            "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
            "name": "Annotations & Alerts", "type": "dashboard"}]},
        "links": [{"type": "dashboards", "tags": ["network"], "asDropdown": True,
                   "title": "Network dashboards", "includeVars": False, "keepTime": True}],
        "panels": panels,
    }


# ----------------------------------------------------------------------------
def dc_overview() -> dict:
    lay = Layout()
    icmp = 'probe_success{job="blackbox_icmp"}'
    p = [row(lay, "DC1 at a glance")]
    p.append(stat(lay, "Devices up", [target(f"count({icmp} == 1) or vector(0)", instant=True)],
                  th=GREEN_ONLY, description="Devices answering ICMP right now."))
    p.append(stat(lay, "Devices down", [target(f"count({icmp} == 0) or vector(0)", instant=True)],
                  th=thresholds((None, "green"), (1, "red")),
                  description="Devices failing ICMP probes right now."))
    p.append(stat(lay, "Firing alerts", [target('count(ALERTS{alertstate="firing"}) or vector(0)', instant=True)],
                  th=thresholds((None, "green"), (1, "orange"), (5, "red"))))
    p.append(stat(lay, "Interfaces down",
                  [target('count(ifOperStatus{job="snmp"} != 1 and on (instance, ifIndex) '
                          'ifAdminStatus{job="snmp"} == 1) or vector(0)', instant=True)],
                  th=thresholds((None, "green"), (1, "orange")),
                  description="Ports that are admin-up but oper-down (shut ports are not counted)."))
    p.append(stat(lay, "DC throughput (in)",
                  [target('sum(rate(ifHCInOctets{job="snmp"}[$__rate_interval])) * 8')],
                  unit="bps", color_mode="value", th=thresholds((None, "blue"))))
    p.append(stat(lay, "Availability (range)",
                  [target(f"avg(avg_over_time({icmp}[$__range])) * 100", instant=True)],
                  unit="percent", decimals=2,
                  th=thresholds((None, "red"), (99, "orange"), (99.9, "green")),
                  description="Average ICMP availability of all devices over the dashboard time range."))

    p.append(row(lay, "Rack status"))
    p.append(stat(lay, "Racks (worst device per rack)",
                  [target(f"min by (rack) ({icmp})", legend="Rack {{rack}}", instant=True)],
                  w=24, h=4, mappings=UP_DOWN_MAPPING,
                  th=thresholds((None, "red"), (1, "green")), text_size=28,
                  description="A rack is DOWN if any device in it fails ICMP."))
    p.append(stat(lay, "Devices",
                  [target(icmp, legend="{{rack}} · {{device}}", instant=True)],
                  w=24, h=4, mappings=UP_DOWN_MAPPING,
                  th=thresholds((None, "red"), (1, "green"))))

    p.append(row(lay, "Inventory"))
    inv_targets = [
        target(f"max by (device, site, row, rack, role, model) ({icmp})", ref="A", instant=True, table=True),
        target('max by (device, site, row, rack, role, model) (sysUpTime{job="snmp"} / 100)',
               ref="B", instant=True, table=True),
        target('max by (device, site, row, rack, role, model) (cpmCPUTotal5minRev{job="snmp"})',
               ref="C", instant=True, table=True),
        target('max by (device, site, row, rack, role, model) (ciscoEnvMonTemperatureStatusValue{job="snmp"})',
               ref="D", instant=True, table=True),
        target(f"max by (device, site, row, rack, role, model) (probe_icmp_duration_seconds{{job=\"blackbox_icmp\", phase=\"rtt\"}})",
               ref="E", instant=True, table=True),
    ]
    p.append(table(
        lay, "Device inventory", inv_targets, h=9, sort_by="Rack",
        transformations=[
            {"id": "merge", "options": {}},
            {"id": "organize", "options": {
                "excludeByName": {"Time": True},
                "indexByName": {"site": 0, "row": 1, "rack": 2, "device": 3, "role": 4, "model": 5,
                                "Value #A": 6, "Value #E": 7, "Value #B": 8, "Value #C": 9, "Value #D": 10},
                "renameByName": {"site": "Site", "row": "Row", "rack": "Rack", "device": "Device",
                                 "role": "Role", "model": "Model", "Value #A": "Ping",
                                 "Value #B": "Uptime", "Value #C": "CPU 5m", "Value #D": "Temp",
                                 "Value #E": "RTT"}}},
        ],
        overrides=[
            override("Ping", ("mappings", UP_DOWN_MAPPING),
                     ("custom.cellOptions", {"type": "color-background"})),
            override("Uptime", ("unit", "dtdurations")),
            override("CPU 5m", ("unit", "percent"),
                     ("thresholds", thresholds((None, "green"), (70, "orange"), (85, "red"))),
                     ("custom.cellOptions", {"type": "color-text"})),
            override("Temp", ("unit", "celsius"),
                     ("thresholds", thresholds((None, "green"), (50, "orange"), (55, "red"))),
                     ("custom.cellOptions", {"type": "color-text"})),
            override("RTT", ("unit", "s"), ("decimals", 1)),
        ]))
    p.append(table(
        lay, "Firing alerts", [target('ALERTS{alertstate="firing"}', instant=True, table=True)], h=8,
        transformations=[{"id": "organize", "options": {
            "excludeByName": {"Time": True, "Value": True, "__name__": True, "alertstate": True,
                              "job": True, "instance": True, "phase": True, "ifDescr": True,
                              "ifIndex": True, "model": True, "row": True},
            "indexByName": {"severity": 0, "alertname": 1, "site": 2, "rack": 3, "device": 4,
                            "ifName": 5, "ifAlias": 6, "team": 7}}}],
        overrides=[override("severity", ("custom.cellOptions", {"type": "color-background"}),
                            ("mappings", [{"type": "value", "options": {
                                "critical": {"color": "red", "index": 0},
                                "warning": {"color": "orange", "index": 1},
                                "info": {"color": "blue", "index": 2}}}]))],
        description="Alerts currently firing in Prometheus. Silence or acknowledge them in Alertmanager (:9093)."))
    return dashboard("dc-overview", "Data Center Overview", p,
                     "Site, rack and device status for DC1: what is down, what is alerting, and where it is.")


def interfaces() -> dict:
    lay = Layout()
    sel = 'job="snmp", device=~"$device", ifName=~"$interface"'
    p = [row(lay, "Throughput")]
    p.append(timeseries(
        lay, "Throughput (in positive, out negative)",
        [target(f"rate(ifHCInOctets{{{sel}}}[$__rate_interval]) * 8", "{{device}} {{ifName}} in", "A"),
         target(f"rate(ifHCOutOctets{{{sel}}}[$__rate_interval]) * 8", "{{device}} {{ifName}} out", "B")],
        w=24, h=9, unit="bps",
        overrides=[override("/ out$/", ("custom.transform", "negative-Y"), by="byRegexp")]))
    p.append(timeseries(
        lay, "Utilisation (busiest direction)",
        [target(f"max by (device, ifName) ("
                f"label_replace(rate(ifHCInOctets{{{sel}}}[$__rate_interval]), \"dir\", \"in\", \"\", \"\") or "
                f"label_replace(rate(ifHCOutOctets{{{sel}}}[$__rate_interval]), \"dir\", \"out\", \"\", \"\"))"
                f" * 8 / on (device, ifName) max by (device, ifName) (ifHighSpeed{{{sel}}} * 1e6 > 0)",
                "{{device}} {{ifName}}")],
        w=12, unit="percentunit", min_=0, max_=1,
        th=thresholds((None, "green"), (0.7, "orange"), (0.9, "red")), threshold_style="line+area"))
    p.append(bargauge(
        lay, "Top 10 busiest interfaces (in)",
        [target(f"topk(10, rate(ifHCInOctets{{{sel}}}[5m]) * 8)", "{{device}} {{ifName}}", instant=True)],
        w=12, unit="bps", th=thresholds((None, "blue"))))

    p.append(row(lay, "Errors and discards"))
    p.append(timeseries(
        lay, "Errors per second",
        [target(f"rate(ifInErrors{{{sel}}}[$__rate_interval])", "{{device}} {{ifName}} in", "A"),
         target(f"rate(ifOutErrors{{{sel}}}[$__rate_interval])", "{{device}} {{ifName}} out", "B")],
        unit="pps", description="CRC/framing errors. Any sustained non-zero value means a physical-layer problem."))
    p.append(timeseries(
        lay, "Discards per second",
        [target(f"rate(ifInDiscards{{{sel}}}[$__rate_interval])", "{{device}} {{ifName}} in", "A"),
         target(f"rate(ifOutDiscards{{{sel}}}[$__rate_interval])", "{{device}} {{ifName}} out", "B")],
        unit="pps", description="Packets dropped without errors: congestion, microbursts or buffer exhaustion."))
    p.append(timeseries(
        lay, "Error ratio (errors / packets)",
        [target(f"(rate(ifInErrors{{{sel}}}[$__rate_interval]) + rate(ifOutErrors{{{sel}}}[$__rate_interval])) / "
                f"clamp_min(rate(ifHCInUcastPkts{{{sel}}}[$__rate_interval]) + rate(ifHCOutUcastPkts{{{sel}}}[$__rate_interval]), 1)",
                "{{device}} {{ifName}}")],
        w=24, unit="percentunit", min_=0,
        th=thresholds((None, "green"), (0.01, "red")), threshold_style="line"))

    p.append(row(lay, "Interface status"))
    p.append(table(
        lay, "Interface status",
        [target(f"max by (device, ifName, ifAlias) (ifAdminStatus{{{sel}}})", ref="A", instant=True, table=True),
         target(f"max by (device, ifName, ifAlias) (ifOperStatus{{{sel}}})", ref="B", instant=True, table=True),
         target(f"max by (device, ifName, ifAlias) (ifHighSpeed{{{sel}}})", ref="C", instant=True, table=True),
         target(f"max by (device, ifName, ifAlias) (rate(ifHCInOctets{{{sel}}}[5m]) * 8)", ref="D", instant=True, table=True),
         target(f"max by (device, ifName, ifAlias) (rate(ifHCOutOctets{{{sel}}}[5m]) * 8)", ref="E", instant=True, table=True)],
        h=12, sort_by="Device",
        transformations=[
            {"id": "merge", "options": {}},
            {"id": "organize", "options": {
                "excludeByName": {"Time": True},
                "indexByName": {"device": 0, "ifName": 1, "ifAlias": 2, "Value #A": 3, "Value #B": 4,
                                "Value #C": 5, "Value #D": 6, "Value #E": 7},
                "renameByName": {"device": "Device", "ifName": "Interface", "ifAlias": "Description",
                                 "Value #A": "Admin", "Value #B": "Oper", "Value #C": "Speed",
                                 "Value #D": "In", "Value #E": "Out"}}},
        ],
        overrides=[
            override("Admin", ("mappings", IF_STATUS_MAPPING), ("custom.cellOptions", {"type": "color-text"})),
            override("Oper", ("mappings", IF_STATUS_MAPPING), ("custom.cellOptions", {"type": "color-background"})),
            override("Speed", ("unit", "Mbits")),
            override("In", ("unit", "bps")),
            override("Out", ("unit", "bps")),
        ]))
    return dashboard(
        "net-interfaces", "Network Interfaces", p,
        "Per-interface throughput, utilisation, errors, discards and status from SNMP (IF-MIB).",
        variables=[query_var("device", "Device", 'label_values(ifOperStatus{job="snmp"}, device)'),
                   query_var("interface", "Interface", 'label_values(ifOperStatus{job="snmp", device=~"$device"}, ifName)')])


def device_health() -> dict:
    lay = Layout()
    dev = 'job="snmp", device=~"$device"'
    p = [row(lay, "Uptime and availability")]
    p.append(stat(lay, "Uptime", [target(f"sysUpTime{{{dev}}} / 100", "{{device}}", instant=True)],
                  w=24, h=4, unit="dtdurations", color_mode="background",
                  th=thresholds((None, "orange"), (86400, "green")),
                  description="Time since the device (SNMP agent) last restarted. Orange = restarted in the last 24h."))
    p.append(bargauge(
        lay, "Ping availability over selected range",
        [target('avg_over_time(probe_success{job="blackbox_icmp", device=~"$device"}[$__range]) * 100',
                "{{device}}", instant=True)],
        unit="percent", min_=90, max_=100,
        th=thresholds((None, "red"), (99, "orange"), (99.9, "green"))))
    p.append(bargauge(
        lay, "Restarts in the last 24h",
        [target(f"resets(sysUpTime{{{dev}}}[24h])", "{{device}}", instant=True)],
        th=thresholds((None, "green"), (1, "orange"))))

    p.append(row(lay, "Health"))
    p.append(timeseries(lay, "CPU (5 min average)",
                        [target(f"cpmCPUTotal5minRev{{{dev}}}", "{{device}}")], w=8, unit="percent", min_=0, max_=100,
                        th=thresholds((None, "green"), (80, "red")), threshold_style="line"))
    p.append(timeseries(lay, "Memory used",
                        [target(f"cpmCPUMemoryUsed{{{dev}}} / (cpmCPUMemoryUsed{{{dev}}} + cpmCPUMemoryFree{{{dev}}})",
                                "{{device}}")], w=8, unit="percentunit", min_=0, max_=1,
                        th=thresholds((None, "green"), (0.9, "red")), threshold_style="line"))
    p.append(timeseries(lay, "Temperature",
                        [target(f"ciscoEnvMonTemperatureStatusValue{{{dev}}}",
                                "{{device}} {{ciscoEnvMonTemperatureStatusDescr}}")], w=8, unit="celsius",
                        th=thresholds((None, "green"), (55, "red")), threshold_style="line"))
    p.append(timeseries(lay, "SNMP poll duration",
                        [target(f'scrape_duration_seconds{{{dev}}}', "{{device}}")], w=24, h=7, unit="s",
                        description="How long snmp_exporter takes to walk each device. Rising values often precede polling failures."))
    return dashboard(
        "device-health", "Device Uptime & Health", p,
        "Uptime, restarts, availability, CPU, memory and temperature for each network device.",
        variables=[query_var("device", "Device", 'label_values(sysUpTime{job="snmp"}, device)')])


def latency_loss() -> dict:
    lay = Layout()
    icmp = 'job="blackbox_icmp", device=~"$device"'
    p = [row(lay, "ICMP")]
    p.append(timeseries(lay, "Round-trip time",
                        [target(f'probe_icmp_duration_seconds{{{icmp}, phase="rtt"}}', "{{device}}")],
                        w=16, h=9, unit="s", min_=0,
                        th=thresholds((None, "green"), (0.05, "red")), threshold_style="line"))
    p.append(bargauge(lay, "Average RTT (5m)",
                      [target(f'avg_over_time(probe_icmp_duration_seconds{{{icmp}, phase="rtt"}}[5m])',
                              "{{device}}", instant=True)],
                      w=8, h=9, unit="s", th=thresholds((None, "green"), (0.02, "orange"), (0.05, "red"))))
    p.append(timeseries(lay, "Packet loss (rolling 5m)",
                        [target(f"(1 - avg_over_time(probe_success{{{icmp}}}[5m])) * 100", "{{device}}")],
                        w=16, h=9, unit="percent", min_=0, max_=100,
                        th=thresholds((None, "green"), (5, "red")), threshold_style="line"))
    p.append(bargauge(lay, "Packet loss over selected range",
                      [target(f"(1 - avg_over_time(probe_success{{{icmp}}}[$__range])) * 100",
                              "{{device}}", instant=True)],
                      w=8, h=9, unit="percent", max_=100,
                      th=thresholds((None, "green"), (1, "orange"), (5, "red"))))

    p.append(row(lay, "Service probes (HTTP / TCP)"))
    p.append(stat(lay, "HTTP endpoints",
                  [target('probe_success{job="blackbox_http"}', "{{instance}}", instant=True)],
                  w=12, h=5, mappings=UP_DOWN_MAPPING, th=thresholds((None, "red"), (1, "green"))))
    p.append(stat(lay, "TCP services",
                  [target('probe_success{job="blackbox_tcp"}', "{{instance}}", instant=True)],
                  w=12, h=5, mappings=UP_DOWN_MAPPING, th=thresholds((None, "red"), (1, "green"))))
    p.append(timeseries(lay, "HTTP probe duration by phase",
                        [target('sum by (instance, phase) (probe_http_duration_seconds{job="blackbox_http"})',
                                "{{instance}} {{phase}}")], unit="s", stack=True))
    p.append(timeseries(lay, "TCP connect time",
                        [target('probe_duration_seconds{job="blackbox_tcp"}', "{{instance}}")], unit="s"))
    return dashboard(
        "latency-loss", "Latency & Packet Loss", p,
        "ICMP round-trip time and loss per device, plus HTTP and TCP service checks from blackbox_exporter.",
        variables=[query_var("device", "Device", 'label_values(probe_success{job="blackbox_icmp"}, device)')])


DASHBOARDS = {
    "dc-overview.json": dc_overview,
    "interfaces.json": interfaces,
    "device-health.json": device_health,
    "latency-loss.json": latency_loss,
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, build in DASHBOARDS.items():
        dash = build()
        (OUT_DIR / filename).write_text(json.dumps(dash, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote grafana/dashboards/{filename} ({len(dash['panels'])} panels)")


if __name__ == "__main__":
    main()
