"""Static checks on the monitoring stack's configuration (no Docker needed).

These catch the mistakes that otherwise only show up after `docker compose up`:
YAML/JSON syntax, alerts without runbooks, dashboards pointing at the wrong
datasource, SNMP metrics the simulator cannot answer, and so on.
"""
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "prometheus" / "rules" / "network-alerts.yml"
RUNBOOKS = ROOT / "docs" / "runbooks"
DASHBOARDS = sorted((ROOT / "grafana" / "dashboards").glob("*.json"))
SNMPREC = sorted((ROOT / "snmpsim" / "data").glob("*/public.snmprec"))

YAML_FILES = sorted(p for p in ROOT.rglob("*.y*ml")
                    if ".venv" not in p.parts and ".git" not in p.parts and p.suffix in {".yml", ".yaml"})


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def all_rules():
    return [r for g in load_yaml(RULES)["groups"] for r in g["rules"] if "alert" in r]


# ------------------------------------------------------------------ syntax
@pytest.mark.parametrize("path", YAML_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_yaml_parses(path):
    load_yaml(path)


@pytest.mark.parametrize("path", DASHBOARDS, ids=lambda p: p.name)
def test_dashboard_json_parses_and_is_well_formed(path):
    dash = json.loads(path.read_text(encoding="utf-8"))
    assert dash["uid"] and dash["title"] and dash["panels"]
    ids = [p["id"] for p in dash["panels"]]
    assert len(ids) == len(set(ids)), "panel ids must be unique"
    for panel in dash["panels"]:
        pos = panel["gridPos"]
        assert 0 <= pos["x"] and pos["x"] + pos["w"] <= 24, f"{panel['title']} overflows the grid"
        for t in panel.get("targets", []):
            assert t["datasource"]["uid"] == "prometheus", f"{panel['title']} uses an unknown datasource"
            assert t["expr"].count("(") == t["expr"].count(")"), f"unbalanced parens in {panel['title']}"


def test_required_dashboards_exist():
    uids = {json.loads(p.read_text(encoding="utf-8"))["uid"] for p in DASHBOARDS}
    assert {"dc-overview", "net-interfaces", "device-health", "latency-loss"} <= uids
    assert len(uids) == len(DASHBOARDS), "dashboard uids must be unique"


def test_dashboards_are_up_to_date_with_generator():
    """grafana/dashboards/*.json must match what scripts/build_dashboards.py produces."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_dashboards", ROOT / "scripts" / "build_dashboards.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for filename, build in mod.DASHBOARDS.items():
        on_disk = json.loads((ROOT / "grafana" / "dashboards" / filename).read_text(encoding="utf-8"))
        assert on_disk == build(), f"{filename} is stale: run python scripts/build_dashboards.py"


# ------------------------------------------------------------------ alerts
def test_required_alerts_exist():
    names = {r["alert"] for r in all_rules()}
    assert {"InterfaceDown", "InterfaceHighErrorRate", "DeviceUnreachable", "HighLatency",
            "PacketLoss", "SNMPPollingFailed"} <= names


@pytest.mark.parametrize("rule", all_rules(), ids=lambda r: f"{r['alert']}-{r['labels']['severity']}")
def test_alert_has_severity_summary_and_existing_runbook(rule):
    assert rule["labels"]["severity"] in {"critical", "warning", "info"}
    assert rule["labels"].get("team")
    ann = rule["annotations"]
    assert ann.get("summary") and ann.get("description")
    runbook = ROOT / ann["runbook_url"]
    assert runbook.is_file(), f"{rule['alert']} points at missing runbook {ann['runbook_url']}"


def test_every_runbook_is_used_and_has_the_standard_sections():
    used = {Path(r["annotations"]["runbook_url"]).name for r in all_rules()}
    files = {p.name for p in RUNBOOKS.glob("*.md") if p.name != "README.md"}
    assert files == used, f"unused runbooks: {files - used}; missing: {used - files}"
    for name in files:
        text = (RUNBOOKS / name).read_text(encoding="utf-8")
        for section in ("## What it means", "## First checks", "## Escalation"):
            assert section in text, f"{name} is missing '{section}'"


def test_rule_unit_tests_reference_real_alerts():
    tests = load_yaml(ROOT / "prometheus" / "tests" / "network-alerts.test.yml")
    names = {r["alert"] for r in all_rules()}
    for case in tests["tests"]:
        for check in case["alert_rule_test"]:
            assert check["alertname"] in names


def test_alertmanager_routes_point_at_defined_receivers():
    am = load_yaml(ROOT / "alertmanager" / "alertmanager.yml")
    receivers = {r["name"] for r in am["receivers"]}

    def walk(route):
        assert route["receiver"] in receivers
        for child in route.get("routes", []):
            walk(child)
    walk(am["route"])


# -------------------------------------------------------------------- SNMP
def snmprec_oids(path):
    return [line.split("|", 1)[0] for line in path.read_text(encoding="utf-8").splitlines() if line]


def oid_key(oid):
    return tuple(int(x) for x in oid.split("."))


def test_snmprec_files_exist_for_every_compose_device():
    compose = load_yaml(ROOT / "docker-compose.yml")
    devices = {name for name, svc in compose["services"].items() if "./snmpsim" in str(svc.get("build", ""))}
    assert devices == {p.parent.name for p in SNMPREC}


@pytest.mark.parametrize("path", SNMPREC, ids=lambda p: p.parent.name)
def test_snmprec_sorted_and_answers_every_walked_oid(path):
    oids = snmprec_oids(path)
    assert oids == sorted(oids, key=oid_key), "snmpsim needs records in OID order"
    assert len(oids) == len(set(oids)), "duplicate OIDs"
    module = load_yaml(ROOT / "snmp_exporter" / "snmp.yml")["modules"]["cisco_dc"]
    for walk in module["walk"]:
        assert any(o == walk or o.startswith(walk + ".") for o in oids), f"{path.parent.name} has no data under {walk}"


def test_snmp_module_walks_every_metric_and_lookup_oid():
    module = load_yaml(ROOT / "snmp_exporter" / "snmp.yml")["modules"]["cisco_dc"]
    walked = set(module["walk"])
    for metric in module["metrics"]:
        assert metric["oid"] in walked, f"{metric['name']} ({metric['oid']}) is not walked"
        for lookup in metric.get("lookups", []):
            assert lookup["oid"] in walked, f"lookup {lookup['labelname']} for {metric['name']} is not walked"


def test_prometheus_uses_defined_snmp_module_and_auth():
    prom = load_yaml(ROOT / "prometheus" / "prometheus.yml")
    snmp_cfg = load_yaml(ROOT / "snmp_exporter" / "snmp.yml")
    job = next(j for j in prom["scrape_configs"] if j["job_name"] == "snmp")
    assert job["params"]["module"][0] in snmp_cfg["modules"]
    assert job["params"]["auth"][0] in snmp_cfg["auths"]


def test_blackbox_jobs_use_defined_modules():
    prom = load_yaml(ROOT / "prometheus" / "prometheus.yml")
    modules = load_yaml(ROOT / "blackbox" / "blackbox.yml")["modules"]
    for job in prom["scrape_configs"]:
        if job["job_name"].startswith("blackbox_") and "params" in job:
            assert job["params"]["module"][0] in modules


def test_file_sd_target_files_exist_and_have_rack_labels():
    prom = load_yaml(ROOT / "prometheus" / "prometheus.yml")
    for job in prom["scrape_configs"]:
        for sd in job.get("file_sd_configs", []):
            for f in sd["files"]:
                local = ROOT / "prometheus" / Path(f).relative_to("/etc/prometheus")
                assert local.is_file(), f"{job['job_name']} references missing {f}"
                if job["job_name"] in {"snmp", "blackbox_icmp"}:
                    for group in load_yaml(local):
                        assert {"site", "rack", "role"} <= set(group["labels"]), f"{local.name} lacks rack labels"


def test_metrics_used_by_alerts_and_dashboards_are_exported():
    """Every SNMP metric name used in PromQL must be defined in snmp.yml."""
    snmp_metrics = {m["name"] for m in load_yaml(ROOT / "snmp_exporter" / "snmp.yml")["modules"]["cisco_dc"]["metrics"]}
    snmp_like = re.compile(r"\b((?:if|sys|cpm|ciscoEnvMon)[A-Za-z0-9]+)\s*[{\[]")
    exprs = [r["expr"] for r in all_rules()]
    for p in DASHBOARDS:
        dash = json.loads(p.read_text(encoding="utf-8"))
        exprs += [t["expr"] for panel in dash["panels"] for t in panel.get("targets", [])]
    used = {m for e in exprs for m in snmp_like.findall(e)}
    assert used, "expected some SNMP metrics in use"
    assert used <= snmp_metrics, f"not exported by snmp_exporter: {used - snmp_metrics}"


def test_compose_bind_mounts_exist():
    compose = load_yaml(ROOT / "docker-compose.yml")
    for name, svc in compose["services"].items():
        for vol in svc.get("volumes", []):
            src = vol.split(":", 1)[0]
            if src.startswith("./"):
                assert (ROOT / src).exists(), f"{name} mounts missing path {src}"
