"""The app monitoring: loki and alloy, how the four modules find each other on one machine, Grafana's data sources next
to those somebody made by hand, and the dashboards."""
import json
import os
import re
import sqlite3
import subprocess
import sys

import pytest
import yaml
from proxer.engine import NullReporter
from proxer.engine.modules import (
    build_step,
    check_inputs,
    make_env,
    order_modules,
    plan_lines,
    render_checks,
    resolve_inputs,
    run_modules,
    vm_context,
)
from proxer.engine.steps import as_list
from proxer.models import VM
from test_service_checks import FACTS, MODULES

from helpers import ROOT, Guest, hub_app, hub_modules

SET = ["prometheus", "loki", "grafana", "alloy"]
URLS = {"prometheus_url": "http://monitor.lab:9090/", "loki_url": "http://monitor.lab:3100"}
SOURCES = ROOT / "modules/grafana/files/proxer-grafana-sources"


def context(mid, given=None, on=None, name="web01", **facts):
    """What the templates of `mid` see on a machine that has the modules `on`."""
    return {"inputs": resolve_inputs(hub_modules()[mid], given or {}, {}), "facts": {**FACTS, **facts},
            "vm": vm_context(VM(name=name), "10.0.0.5", {}, on or [mid]), "registered": {}, "item": None}


def step(mid, name, given=None, on=None, **facts):
    folder = ROOT / "modules" / mid
    raw = next(s for s in hub_modules()[mid].steps if s["name"] == name)
    return build_step(raw, make_env(folder), context(mid, given, on, **facts), folder)


def wanted(mid, given=None, on=None):
    """Names of the steps whose `when` is true."""
    env, ctx = make_env(None), context(mid, given, on)
    return [s["name"] for s in hub_modules()[mid].steps
            if env.compile_expression(str(s.get("when", "true")), undefined_to_none=False)(**ctx)]


def config(given=None, on=None, **kw):
    return make_env(ROOT / "modules/alloy").get_template("config.alloy.j2").render(**context("alloy", given, on, **kw))


# --- the app ----------------------------------------------------------------------------------------
def test_the_app_runs_with_nothing_filled_in():
    mods, (found, errors) = hub_modules(), hub_app("monitoring")
    assert errors == [] and [m.key for m in found.modules] == SET and found.shared == []
    assert order_modules(SET[::-1], mods)[1] == [] and all(mods[k].remove for k in SET)
    given = [(m.key, m.inputs) for m in found.modules]
    secret = given[2][1].pop("admin_password")
    assert secret.startswith("${secret:inputs/_app.monitoring/admin_password|generate,")
    for mid, inputs in given:
        lines = plan_lines(mods[mid], resolve_inputs(mods[mid], inputs, {}),
                           vm_context(VM(name="web01"), None, {}, SET))
        assert lines and not any("!" in x for x in lines), lines
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5", {}, SET), given, mods, {}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    files = conn.files()
    assert "--web.enable-remote-write-receiver" in files and "retention_period: 30d" in files
    assert 'url = "http://127.0.0.1:9090/api/v1/write"' in files
    assert '"http://127.0.0.1:3100/loki/api/v1/push"' in files and "/etc/grafana/proxer-dashboards" in files


def test_the_answers_of_the_app_reach_the_modules():
    found, errors = hub_app("monitoring", metrics_retention="1y", logs_retention="", port=3001)
    prometheus, loki, grafana, alloy = (m.inputs for m in found.modules)
    assert errors == [] and prometheus == {"retention": "1y", "remote_write": "always"}
    assert loki == {"retention": ""} and alloy == {} and grafana["port"] == 3001 and grafana["root_url"] == ""
    assert hub_app("monitoring", metrics_retention="0d")[1] and hub_app("monitoring", logs_retention="12h")[1]


@pytest.mark.parametrize("address, url", [
    ({"name": "graphs.example.com"}, "http://graphs.example.com:3000"),
    ({"name": "graphs.example.com", "proxy": "npm"}, "http://graphs.example.com"),
    ({"name": "graphs.example.com", "proxy": "npm", "certificate": "certs/lab"}, "https://graphs.example.com"),
])
def test_grafana_knows_the_address_people_use(address, url):
    found, errors = hub_app("monitoring", address=address)
    assert errors == [] and found.modules[2].inputs["root_url"] == url


def test_all_use_the_same_repository():
    repos = [s["apt_repo"] for m in ("loki", "grafana", "alloy") for s in hub_modules()[m].steps if "apt_repo" in s]
    assert len(repos) == 3 and repos[0] == repos[1] == repos[2]


# --- prometheus -------------------------------------------------------------------------------------
@pytest.mark.parametrize("given, on, is_on", [
    ({}, ["prometheus"], False), ({}, ["prometheus", "grafana"], False), ({}, ["prometheus", "alloy"], True),
    ({"remote_write": "always"}, ["prometheus"], True), ({"remote_write": "never"}, ["prometheus", "alloy"], False),
])
def test_prometheus_is_opened_only_when_asked_to(given, on, is_on):
    args = step("prometheus", "Start options", given, on).p("content")
    assert ("remote-write-receiver" in args) == is_on
    if not is_on:  # exactly what version 1.1.0 wrote, so an update restarts nothing
        assert args.endswith('ARGS="--web.listen-address=:9090 --storage.tsdb.retention.time=15d"\n')


def test_the_old_prometheus_of_ubuntu_2204_has_another_switch():
    args = step("prometheus", "Start options", {"remote_write": "always"}, os_id="ubuntu", os_version="22.04")
    assert "--enable-feature=remote-write-receiver" in args.p("content") and "--web.enable" not in args.p("content")


# --- loki -------------------------------------------------------------------------------------------
def loki(given=None):
    template = make_env(ROOT / "modules/loki").get_template("config.yml.j2")
    return yaml.safe_load(template.render(**context("loki", given)))


def test_loki_deletes_what_is_older():
    cfg = loki({"retention": "14d", "listen_address": "10.0.0.5", "port": 3200})
    assert cfg["compactor"] == {"retention_enabled": True, "delete_request_store": "filesystem"}
    assert cfg["limits_config"]["retention_period"] == "14d" and cfg["auth_enabled"] is False
    assert cfg["server"]["http_listen_address"] == "10.0.0.5" and cfg["server"]["http_listen_port"] == 3200
    assert cfg["server"]["grpc_listen_address"] == "127.0.0.1"
    schema = cfg["schema_config"]["configs"]
    assert [(s["store"], s["schema"], s["index"]["period"]) for s in schema] == [("tsdb", "v13", "24h")]
    assert loki()["server"]["http_listen_address"] == "0.0.0.0"


def test_loki_keeps_everything_without_a_time():
    cfg = loki({"retention": ""})
    assert "compactor" not in cfg and "retention_period" not in cfg["limits_config"]


@pytest.mark.parametrize("value", ["12h", "0d", "forever", "30"])
def test_loki_refuses_a_time_it_cannot_use(value):
    assert check_inputs(hub_modules()["loki"], {"retention": value})


@pytest.mark.parametrize("mid, program", [("loki", "loki -verify-config"), ("alloy", "alloy validate")])
def test_a_new_configuration_is_checked_first(mid, program):
    cmd = step(mid, "Configuration checked and in place", URLS if mid == "alloy" else {}).p("cmd")
    assert cmd.index(program) < cmd.index("exit 1") < cmd.index("install -m")


@pytest.mark.parametrize("mid", SET)
def test_removing_keeps_the_data_and_what_others_use(mid):
    remove = hub_modules()[mid].remove
    assert "/var/lib" not in str(remove) and "grafana.sources" not in str(remove) and "purge" not in str(remove)
    packages = {n for s in remove if "package" in s for n in as_list(s["package"]["name"])}
    assert packages == ({mid, "grafana-enterprise"} if mid == "grafana" else {mid})
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5", {}, [mid]), [(mid, {})], hub_modules(), {},
                      NullReporter(), remove=True)
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    for s in remove:  # what is already gone is no error: a command has a guard, the rest check by themselves
        assert "command" not in s or s["command"]["onlyif"]


# --- alloy ------------------------------------------------------------------------------------------
def components(text):
    """The components of a configuration; every one that is named as a receiver or a source has to exist."""
    assert text.count("{") == text.count("}") and text.count("[") == text.count("]")
    found = {f"{kind}.{label}" for kind, label in re.findall(r'^([a-z_.]+) "(\w+)" \{$', text, re.M)}
    exports = "receiver|rules|targets|output"
    used = set(re.findall(rf"\b((?:prometheus|loki|discovery)\.[a-z_.]+?\.\w+)\.(?:{exports})\b", text))
    assert used <= found, used - found
    return found


def test_alloy_on_another_machine():
    text = config(URLS)
    assert components(text) == {"prometheus.exporter.unix.proxer", "discovery.relabel.proxer",
                                "prometheus.scrape.proxer", "prometheus.remote_write.proxer", "loki.relabel.journal",
                                "loki.source.journal.proxer", "loki.write.proxer"}
    assert 'url = "http://monitor.lab:9090/api/v1/write"' in text
    assert '"http://monitor.lab:3100/loki/api/v1/push"' in text
    assert 'instance = "web01"' in text and 'replacement  = "web01"' in text and "docker.sock" not in text


def test_alloy_sends_only_what_has_a_target():
    metrics, logs = config({"prometheus_url": "http://m.lab"}), config({"loki_url": "http://m.lab"})
    assert "loki" not in metrics and "127.0.0.1" not in metrics and components(metrics)
    assert "remote_write" not in logs and "exporter" not in logs and components(logs)
    assert "127.0.0.1:3100" in config(on=["alloy", "loki"]) and "remote_write" not in config(on=["alloy", "loki"])
    # a URL that is filled in comes before the service on this machine
    assert "127.0.0.1" not in config(URLS, on=SET)


@pytest.mark.parametrize("interval, timeout", [("30s", "10s"), ("5s", "5s"), ("1m", "10s")])
def test_the_timeout_fits_into_the_interval(interval, timeout):
    text = config({**URLS, "scrape_interval": interval})
    assert f'scrape_interval = "{interval}"\n  scrape_timeout  = "{timeout}"' in text


def test_alloy_needs_somewhere_to_send_to():
    assert "Somewhere to send to" in wanted("alloy")
    assert "Somewhere to send to" not in wanted("alloy", {"loki_url": "http://m.lab"})
    assert "Somewhere to send to" not in wanted("alloy", on=["alloy", "prometheus"])


def test_alloy_reads_files_and_containers_on_request():
    text = config({**URLS, "docker_logs": True, "log_files": ["/var/log/nginx/*.log", "/srv/app.log"],
                   "extra_config": 'local.file "x" {\n  filename = "/etc/hostname"\n}'})
    assert {"loki.source.file.proxer", "loki.relabel.files", "discovery.docker.proxer", "loki.source.docker.proxer",
            "local.file.x"} <= components(text)
    assert '{__path__ = "/var/log/nginx/*.log", job = "files", instance = "web01"},' in text
    assert "Access to Docker" in wanted("alloy", {**URLS, "docker_logs": True})
    assert "No access to Docker" in wanted("alloy", URLS) and "Access to Docker" not in wanted("alloy", URLS)


@pytest.mark.parametrize("unit, label", [
    ("session-12.scope", "session.scope"), ("run-u42.service", "run.service"), ("nginx.service", "nginx.service"),
    ("sshd@4-10.0.0.1:22-10.0.0.2:5000.service", "sshd@.service"), ("getty@tty1.service", "getty@tty1.service"),
    ("user@1000.service", "user@1000.service"), ("docker-0a1b2c.scope", "docker.scope"),
    ("docker.service", "docker.service"),
])
def test_unit_names_do_not_make_new_streams(unit, label):
    rules = re.findall(r'source_labels = \["unit"\]\n    regex +(?:= )"(.+)"\n    target_label  = "unit"\n'
                       r'    replacement   = "(.+)"', config(URLS))
    assert len(rules) == 2
    for regex, new in rules:
        if m := re.fullmatch(regex.replace("\\\\", "\\"), unit):
            unit = m.expand(re.sub(r"\$(\d)", r"\\g<\1>", new))
    assert unit == label


def test_alloy_opens_no_port_and_refuses_bad_values():
    args = step("alloy", "Start options", URLS).p("content")
    assert "--server.http.listen-addr=127.0.0.1:12345" in args and hub_modules()["alloy"].ports == []
    for bad in ({"log_files": ["/var/log/x; id"]}, {"log_files": ["relative.log"]}, {"prometheus_url": "ftp://x"},
                {"loki_url": 'http://x" }'}, {"scrape_interval": "often"}):
        assert check_inputs(hub_modules()["alloy"], bad), bad


def test_checks_ask_where_the_data_goes():
    def asked(given, on):
        found, bad = render_checks(MODULES["alloy"], given, vm_context(VM(name="web01"), "10.0.0.5", {}, on), FACTS)
        assert not bad, bad
        return {c["name"]: c for c in found}

    here, there = asked({}, SET), asked({**URLS, "log_files": ["/var/log/a.log"]}, ["alloy"])
    assert here["Metrics arrive in Prometheus"]["target"] == ("http://127.0.0.1:9090/api/v1/query?query=count%28"
                                                              "node_time_seconds%7Binstance%3D%22web01%22%7D%29")
    assert there["Metrics arrive in Prometheus"]["target"].startswith("http://monitor.lab:9090/api/v1/query?")
    assert there["Loki can be reached"]["target"] == "http://monitor.lab:3100/ready" and "Log files" in there
    # without Loki no file is read, so nobody has to be able to read it
    assert "Log files" not in asked({"prometheus_url": "http://m.lab", "log_files": ["/var/log/a.log"]}, ["alloy"])
    assert list(asked({"loki_url": "http://m.lab"}, ["alloy"])) == ["Alloy is running", "Loki can be reached"]


# --- grafana's data sources -------------------------------------------------------------------------
@pytest.fixture
def sources(tmp_path):
    """Runs the program with its files in tmp_path; `rows` are the data sources in Grafana's database."""
    import grp

    file, db = tmp_path / "proxer.yaml", tmp_path / "grafana.db"
    env = {**os.environ, "PROXER_GRAFANA_FILE": str(file), "PROXER_GRAFANA_DB": str(db),
           "PROXER_GRAFANA_GROUP": grp.getgrgid(os.getgid()).gr_name}

    def run(prometheus, loki, rows=()):
        db.unlink(missing_ok=True)
        if rows:
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE data_source (org_id INT, name TEXT, is_default BOOL, read_only BOOL)")
            con.executemany("INSERT INTO data_source VALUES (1, ?, ?, ?)", rows)
            con.commit()
            con.close()

        def call(verb):
            return subprocess.run([sys.executable, str(SOURCES), verb, prometheus, loki], env=env, text=True,
                                  capture_output=True)

        first = call("check").returncode
        assert call("write").returncode == 0 and call("check").returncode == 0
        got = yaml.safe_load(file.read_text())["datasources"] if file.exists() else []
        return first, [(d["name"], d["url"], d["isDefault"]) for d in got]

    run.file = file
    return run


PROM, LOKI = ("Prometheus", "http://127.0.0.1:9090"), ("Loki", "http://127.0.0.1:3100")


def test_sources_of_this_machine(sources):
    assert sources("auto", "auto") == (1, [(*PROM, True), (*LOKI, False)])
    data = yaml.safe_load(sources.file.read_text())
    assert data["prune"] is True and [d["type"] for d in data["datasources"]] == ["prometheus", "loki"]
    assert sources.file.stat().st_mode & 0o777 == 0o640
    # what Grafana took over from this file is read-only and does not count as made by hand
    assert sources("auto", "auto", [("Prometheus", 1, 1), ("Loki", 0, 1)]) == (0, [(*PROM, True), (*LOKI, False)])
    assert sources("none", "none") == (1, []) and not sources.file.exists()


def test_sources_made_by_hand_stay(sources):
    assert sources("auto", "auto", [("Prometheus", 1, 0)])[1] == [(*LOKI, False)]
    assert sources("auto", "auto", [("Loki", 0, 0)])[1] == [(*PROM, True)]
    assert sources("auto", "none", [("InfluxDB", 1, 0)])[1] == [(*PROM, False)]
    assert sources("auto", "none", [("Prometheus", 1, 0)])[1] == []


def test_a_url_that_is_filled_in_always_counts(sources):
    url = "http://monitor.lab:9090"
    assert sources(url, "none", [("Prometheus", 1, 0)])[1] == [("Prometheus", url, True)]
    assert sources("none", "http://monitor.lab:3100")[1] == [("Loki", "http://monitor.lab:3100", True)]


def test_sources_of_other_provisioning_files_stay(sources):
    """Two defaults in provisioning files keep Grafana from starting."""
    other = sources.file.with_name("mine.yaml")
    other.write_text("datasources:\n  - name: 'Loki'\n    isDefault: false\n"
                     "  # - name: Prometheus\n  #   isDefault: true\n")
    assert sources("auto", "auto")[1] == [(*PROM, True)]
    other.write_text("datasources:\n  - {name: InfluxDB, isDefault: true}\n")
    assert sources("auto", "auto", [("InfluxDB", 1, 1)])[1] == [(*PROM, False), (*LOKI, False)]
    assert sources("none", "http://m.lab")[1] == [("Loki", "http://m.lab", False)]


def test_which_sources_grafana_asks_for():
    def args(given=None, on=None):
        return step("grafana", "Data sources", given, on).p("cmd").split()[2:]

    assert args() == ["none", "none"] and args(on=SET) == ["auto", "auto"]
    assert args({"prometheus_url": "http://m.lab"}, ["grafana", "loki"]) == ["http://m.lab", "auto"]


# --- dashboards -------------------------------------------------------------------------------------
def test_dashboards_come_with_their_data():
    def files(given=None, on=None):
        return [n for n in wanted("grafana", given, on) if n.startswith(("Dashboard", "Folder"))]

    both = ["Dashboard Machines", "Dashboard Logs", "Folder of the dashboards"]
    assert files(on=SET) == both
    assert files(on=["grafana", "prometheus"]) == ["Dashboard Machines", "Dashboard Logs removed", both[2]]
    assert files() == files({"dashboards": False}, SET) == [f"{n} removed" for n in both]


@pytest.mark.parametrize("name", ["machines", "logs"])
def test_dashboards_name_no_data_source_of_their_own(name):
    text = (ROOT / f"modules/grafana/files/{name}.json").read_text()
    dash = json.loads(text)
    assert dash["uid"] == f"proxer-{name}" and "id" not in dash
    variables = {v["name"] for v in dash["templating"]["list"]}
    kind = {"machines": "prometheus", "logs": "loki"}[name]
    uid = "${" + kind + "}"
    assert kind in variables and "machine" in variables
    for panel in dash["panels"]:
        assert panel["title"] and panel["datasource"]["uid"] == uid
        for target in as_list(panel["targets"]):
            assert target["datasource"]["uid"] == uid and 'instance=~"$machine"' in target["expr"]
    ids = [p["id"] for p in dash["panels"]]
    used = set(re.findall(r"\$\{?(prometheus|loki|machine|service|level|search)", text))
    assert len(ids) == len(set(ids)) and used <= variables
