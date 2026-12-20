"""The modules of the base setup (set `base`), sudo, logrotate, the monitoring modules and Portainer."""
import base64
import configparser
import re
from pathlib import Path

import pytest
import yaml
from proxer.engine import NullReporter
from proxer.engine.modules import (
    build_step,
    check_inputs,
    make_env,
    order_modules,
    plan_lines,
    resolve_inputs,
    run_modules,
    vm_context,
)
from proxer.engine.ssh import Result
from proxer.models import VM, Host

from helpers import hub_modules, hub_set

BASE = hub_set("base")["modules"]


ADDED = ["apt", "unattended-upgrades", "sudo", "journald", "logrotate", "timezone", "qemu-guest-agent",
         "ssh-hardening", "node-exporter", "prometheus", "grafana", "portainer"]


FACTS = {"os_id": "debian", "os_version": "13", "codename": "trixie", "arch": "amd64", "hostname": "web01",
         "cpus": 2, "memory_mb": 2048, "interfaces": []}


def ctx(mid, given=None, vm=None, secrets=None):
    mod = hub_modules()[mid]
    return mod, {"inputs": resolve_inputs(mod, given or {}, secrets or {}),
                 "vm": vm_context(vm or VM(name="web01"), "10.0.0.5", {}, [mid]), "facts": FACTS,
                 "registered": {}, "item": None}


def render(mid, tpl, given=None, **kw):
    mod, c = ctx(mid, given, **kw)
    return make_env(Path(mod.path)).get_template(tpl).render(**c)


def step(mid, name, given=None, **kw):
    mod, c = ctx(mid, given, **kw)
    raw = next(s for s in mod.steps if s.get("name") == name)
    return build_step(raw, make_env(Path(mod.path)), c, Path(mod.path))


class Guest:
    """Answers the facts script; everything else succeeds with no output. Keeps what was written."""
    host = "web01"

    def __init__(self):
        self.scripts: list[str] = []

    def run(self, script, timeout=900):
        self.scripts.append(script)
        if "/etc/os-release" in script:
            return Result(0, "debian\n13\ntrixie\namd64\nweb01\n2\n2048\n[]\n", "")
        if "id -nG" in script:
            return Result(0, "proxer sudo\n/bin/bash\n", "")
        return Result(0, "", "")

    def files(self) -> str:
        blobs = re.findall(r"printf '%s' '?([A-Za-z0-9+/=]{20,})'? \| base64 -d", "\n".join(self.scripts))
        return "\n".join(base64.b64decode(b).decode() for b in blobs)


# --- the catalog ------------------------------------------------------------------------------------
@pytest.mark.parametrize("mid", ADDED)
def test_modules_lint_and_preview(mid):
    mod = hub_modules()[mid]
    assert mod.errors == []
    assert mod.notes and mod.category and mod.icon
    for key, spec in mod.inputs.items():
        assert spec.label, f"{mid}.{key} has no label"
    assert check_inputs(mod, {}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {}, {}), vm_context(VM(name="web01"), None, {}, [mid]))
    assert lines and not any("!" in x for x in lines), lines


def test_the_base_set_runs_first():
    mods = hub_modules()
    assert all(i in mods for i in BASE)
    # the base setup still runs first, before a firewall, Docker or an application
    order, warn = order_modules(["nginx", "docker", "firewall", *reversed(BASE)], mods)
    assert warn == [] and set(order[:len(BASE)]) == set(BASE) and order[len(BASE):] == ["firewall", "docker", "nginx"]
    assert mods["portainer"].requires == ["docker"]
    for mid in ("router-firewall", "port-forward"):
        assert mods[mid].requires == ["router"]


@pytest.mark.parametrize("mids", [BASE, ["sudo", "logrotate"], ["node-exporter", "prometheus", "grafana"],
                                  ["docker", "portainer"]])
def test_modules_run_end_to_end_on_a_fake_guest(mids):
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(m, {}) for m in mids], hub_modules(), {},
                      NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    assert {r.module for r in res.results} == set(mids) - {"disks"}  # no data disks: nothing to do there


# --- the base setup, module by module -------------------------------------------------------------------
def test_base_setup_writes_what_the_base_module_wrote():
    """Same files, same settings as the single `base` module had with its defaults."""
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(m, {}) for m in BASE], hub_modules(), {},
                      NullReporter())
    assert not res.failed
    joined, files = "\n".join(conn.scripts), conn.files()
    for path in ("/etc/apt/apt.conf.d/20auto-upgrades", "/etc/apt/apt.conf.d/52proxer-unattended-upgrades",
                 "/etc/ssh/sshd_config.d/10-proxer.conf", "/etc/systemd/journald.conf.d/10-proxer.conf"):
        assert path in joined
    assert "qemu-guest-agent" in joined and "= Europe/Berlin ]" in joined
    assert re.search(r"install .*curl htop vim", joined) and "unattended-upgrades" in joined
    assert "apt-get -y -q -o DPkg::Lock::Timeout=600 -o Dpkg::Options::=--force-confold upgrade" not in joined
    for line in ('APT::Periodic::Unattended-Upgrade "1";', 'Unattended-Upgrade::Automatic-Reboot "false";',
                 'Unattended-Upgrade::Automatic-Reboot-Time "04:00";',
                 'Unattended-Upgrade::Remove-Unused-Kernel-Packages "true";',
                 "PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password",
                 "[Journal]\nSystemMaxUse=500M"):
        assert line in files, line
    assert "Origins-Pattern" not in files and "Remove-Unused-Dependencies" not in files


def test_switches_of_the_base_setup():
    assert step("unattended-upgrades", "Unattended upgrades", {"enabled": False}).p("state") == "absent"
    assert step("unattended-upgrades", "Daily update schedule", {"enabled": False}).p("state") == "absent"
    assert step("ssh-hardening", "SSH hardening", {"enabled": False}).p("state") == "absent"
    out = render("unattended-upgrades", "52proxer-unattended-upgrades.j2", {
        "auto_reboot": True, "reboot_time": "03:30", "all_updates": True, "blacklist": ["docker-ce", "linux-"],
        "mail": "ops@example.org", "remove_unused_dependencies": True})
    assert 'Automatic-Reboot "true";' in out and 'Automatic-Reboot-Time "03:30";' in out
    assert 'Origins-Pattern:: "origin=*";' in out and 'Package-Blacklist:: "linux-";' in out
    assert 'Mail "ops@example.org";' in out and 'MailReport "only-on-error";' in out
    assert 'Remove-Unused-Dependencies "true";' in out
    assert check_inputs(hub_modules()["unattended-upgrades"], {"reboot_time": "25:00"})
    assert check_inputs(hub_modules()["timezone"], {"timezone": "a b"})
    # a physical host keeps its initramfs and gets no guest agent
    mod, c = ctx("qemu-guest-agent", vm=Host(name="pi", address="10.0.0.9"))
    assert all("skipped: when" in x for x in plan_lines(mod, c["inputs"], c["vm"]))


def test_journald_only_writes_what_is_set():
    assert render("journald", "journald.conf.j2").strip().splitlines()[1:] == ["[Journal]", "SystemMaxUse=500M"]
    out = render("journald", "journald.conf.j2", {"max_use": "", "retention": "2week", "storage": "volatile",
                                                  "compress": False, "forward_to_syslog": True, "keep_free": "1G"})
    assert "SystemMaxUse" not in out
    for line in ("MaxRetentionSec=2week", "Storage=volatile", "Compress=no", "ForwardToSyslog=yes",
                 "SystemKeepFree=1G"):
        assert line in out
    # every field empty: the file goes (as with `journal_max: ""` of the base module)
    mod, c = ctx("journald", {"max_use": ""})
    lines = plan_lines(mod, c["inputs"], c["vm"])
    assert "skipped" in lines[0] and "skipped" not in lines[1]
    assert check_inputs(mod, {"max_use": "lots"})


def test_apt_proxy_sources_and_removed_packages():
    s = step("apt", "APT proxy", {"proxy": "http://apt-cache.lab:3142"})
    assert s.p("state") == "present" and 'Acquire::http::Proxy "http://apt-cache.lab:3142";' in s.p("content")
    assert step("apt", "APT proxy").p("state") == "absent"
    assert step("apt", "Recommended packages", {"install_recommends": False}).p("state") == "present"
    line = "deb [signed-by=/etc/apt/keyrings/x.asc] https://apt.example.org stable main"
    s = step("apt", "Extra package sources", {"sources": f"# mine\n{line}\n"})
    assert s.p("state") == "present" and s.p("content").splitlines()[1:] == [line]
    assert step("apt", "Extra package sources").p("state") == "absent"
    assert step("apt", "Removed packages", {"absent": ["nano"]}).p("state") == "absent"
    mod = hub_modules()["apt"]
    assert check_inputs(mod, {"sources": line}) == []
    for bad in ("deb https://x.org stable main; rm -rf /", "rpm https://x.org stable", "deb file:///tmp x"):
        assert check_inputs(mod, {"sources": bad}), bad
    assert check_inputs(mod, {"proxy": "http://cache.lab:3142\"; x"})
    assert check_inputs(mod, {"packages": ["curl; id"]})


def test_logrotate_rules():
    out = render("logrotate", "proxer.j2", {"paths": ["/var/log/myapp/*.log", "/srv/x.log"], "paths_max_size": "100M",
                                            "copytruncate": True, "paths_frequency": "daily", "paths_rotate": 14})
    assert out.splitlines()[1] == "/var/log/myapp/*.log /srv/x.log {" and out.rstrip().endswith("}")
    for line in ("\tdaily", "\trotate 14", "\tmaxsize 100M", "\tcompress", "\tcopytruncate", "\tmissingok"):
        assert line in out.splitlines()
    assert "compress" not in render("logrotate", "proxer.j2", {"paths": ["/x.log"], "compress": False})
    assert step("logrotate", "Compression", {"compress": False}).p("line") == "#compress"
    assert step("logrotate", "How often", {"frequency": "monthly"}).p("line") == "monthly"
    assert check_inputs(hub_modules()["logrotate"], {"paths": ["/var/log/x.log { }"]})


# --- sudo -----------------------------------------------------------------------------------------------
def test_sudo_rules_keep_proxer_in():
    out = render("sudo", "sudoers.j2", {
        "admins": ["alice", "%ops", "bob"], "nopasswd_admins": ["bob", "proxer"], "log_commands": True,
        "rules": "# restart only\ndeploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart myapp\n",
        "timestamp_timeout": 0})
    lines = out.splitlines()
    assert "alice ALL=(ALL:ALL) ALL" in lines and "%ops ALL=(ALL:ALL) ALL" in lines
    assert "bob ALL=(ALL:ALL) NOPASSWD: ALL" in lines and "bob ALL=(ALL:ALL) ALL" not in lines
    assert "deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart myapp" in lines
    assert "Defaults timestamp_timeout=0" in lines and 'Defaults logfile="/var/log/sudo.log"' in lines
    assert lines[-1] == "proxer ALL=(ALL:ALL) NOPASSWD: ALL" and lines.count(lines[-1]) == 1  # always, and last
    root = render("sudo", "sudoers.j2", vm=VM(name="web01", user="root"))
    assert "NOPASSWD" not in root and "Defaults use_pty" in root
    assert "Defaults !use_pty" in render("sudo", "sudoers.j2", {"use_pty": False})
    assert check_inputs(hub_modules()["sudo"], {"admins": ["Alice Smith"]})
    # never written straight into /etc/sudoers.d: staged, checked by visudo, then moved
    mod = hub_modules()["sudo"]
    assert step("sudo", "New sudo rules").p("dest") == "/etc/proxer/60-proxer-sudo.new"
    cmd = step("sudo", "sudo rules checked and in place").p("cmd")
    assert cmd.index("visudo -cf") < cmd.index("/etc/sudoers.d/60-proxer-sudo") and "exit 1" in cmd
    assert not any("sudoers.d" in str(s.get("file", {}).get("dest", "")) for s in mod.steps)


# --- monitoring -----------------------------------------------------------------------------------------
def test_node_exporter_arguments():
    assert 'ARGS="--web.listen-address=:9100"' in step("node-exporter", "Settings").p("content")
    args = step("node-exporter", "Settings", {"port": 9200, "listen_address": "10.0.0.5", "collectors": ["systemd"],
                                              "disabled_collectors": ["wifi"]}).p("content")
    assert 'ARGS="--web.listen-address=10.0.0.5:9200 --collector.systemd --no-collector.wifi"' in args
    mod = hub_modules()["node-exporter"]
    assert check_inputs(mod, {"collectors": ["x --web.config.file=/etc/shadow"]})
    assert check_inputs(mod, {"extra_args": 'a" ; id "'})  # read by systemd (EnvironmentFile), never by a shell
    assert check_inputs(mod, {"extra_args": "--collector.filesystem.mount-points-exclude=^/(dev|proc)($|/)"}) == []


def test_prometheus_config_is_valid_yaml():
    cfg = yaml.safe_load(render("prometheus", "prometheus.yml.j2", {
        "node_targets": ["web01.lab", "10.0.0.6:9101"], "scrape_interval": "30s", "alertmanagers": ["127.0.0.1:9093"],
        "jobs": "docker=10.0.0.5:9323,10.0.0.6:9323\n# comment\nkuma=/metrics/x=10.0.0.7:3001",
        "rule_files": ["/etc/prometheus/rules/*.yml"],
        "extra_scrape_configs": "- job_name: extra\n  static_configs:\n    - targets: ['10.0.0.9:9000']"}))
    assert cfg["global"] == {"scrape_interval": "30s", "evaluation_interval": "30s"}
    jobs = {j["job_name"]: j for j in cfg["scrape_configs"]}
    assert list(jobs) == ["prometheus", "node", "docker", "kuma", "extra"]
    assert jobs["node"]["static_configs"][0]["targets"] == ["web01.lab:9100", "10.0.0.6:9101"]  # 9100 when left out
    assert jobs["docker"]["static_configs"][0]["targets"] == ["10.0.0.5:9323", "10.0.0.6:9323"]
    assert jobs["kuma"]["metrics_path"] == "/metrics/x" and jobs["extra"]["static_configs"][0]["targets"]
    assert cfg["alerting"]["alertmanagers"][0]["static_configs"][0]["targets"] == ["127.0.0.1:9093"]
    assert cfg["rule_files"] == ["/etc/prometheus/rules/*.yml"]
    assert yaml.safe_load(render("prometheus", "prometheus.yml.j2", {"scrape_self": False}))["scrape_configs"] == []
    args = step("prometheus", "Start options", {"retention": "30d", "retention_size": "10GB", "port": 9091,
                                                "external_url": "https://prom.lab"}).p("content")
    assert "--web.listen-address=:9091 --storage.tsdb.retention.time=30d --storage.tsdb.retention.size=10GB" in args
    assert "--web.external-url=https://prom.lab" in args
    mod = hub_modules()["prometheus"]
    assert check_inputs(mod, {"jobs": "bad job=10.0.0.1:1"}) and check_inputs(mod, {"node_targets": ["a b"]})
    assert check_inputs(mod, {"retention": "forever"}) and check_inputs(mod, {"external_url": 'x" --y'})
    # promtool checks the new file before it replaces the running one
    cmd = step("prometheus", "Configuration checked and in place").p("cmd")
    assert cmd.index("promtool check config") < cmd.index("install -m 0644")


def test_grafana_settings_and_data_source():
    ini = configparser.ConfigParser()
    ini.read_string(render("grafana", "grafana.ini.j2", {
        "port": 3001, "domain": "grafana.lab", "root_url": "https://grafana.lab/", "anonymous": True,
        "listen_address": "127.0.0.1"}, secrets={"admin_password": "s3cret-pw"}))
    assert ini["server"]["http_port"] == "3001" and ini["server"]["http_addr"] == "127.0.0.1"
    assert ini["server"]["domain"] == "grafana.lab" and ini["server"]["root_url"] == "https://grafana.lab/"
    assert ini["security"]["admin_user"] == "admin" and "s3cret-pw" in ini["security"]["admin_password"]
    assert ini["auth.anonymous"]["enabled"] == "true" and ini["users"]["allow_sign_up"] == "false"
    assert "admin_password" not in render("grafana", "grafana.ini.j2")  # empty: Grafana's own first login
    mod = hub_modules()["grafana"]
    assert mod.inputs["admin_password"].type == "secret"
    settings = next(s for s in mod.steps if s.get("name") == "Settings")["template"]
    assert settings["sensitive"] is True and settings["mode"] == "0640"  # the password never shows in a diff
    ds = yaml.safe_load(step("grafana", "Prometheus data source", {"prometheus_url": "http://127.0.0.1:9090"})
                        .p("content"))["datasources"][0]
    assert ds["type"] == "prometheus" and ds["url"] == "http://127.0.0.1:9090" and ds["isDefault"]
    assert step("grafana", "Grafana", {"edition": "enterprise"}).p("name") == "grafana-enterprise"
    assert check_inputs(mod, {"plugins": ["x; id"]}) and check_inputs(mod, {"prometheus_url": "ftp://x"})


def test_portainer_server_and_agent():
    server = yaml.safe_load(render("portainer", "compose.yaml.j2", {"http_port": 9000, "listen_address": "10.0.0.5"}))
    svc = server["services"]["portainer"]
    assert svc["image"] == "portainer/portainer-ce:lts" and svc["restart"] == "unless-stopped"
    assert svc["ports"] == ["10.0.0.5:9443:9443", "10.0.0.5:9000:9000"]
    assert "/var/run/docker.sock:/var/run/docker.sock" in svc["volumes"] and "./data:/data" in svc["volumes"]
    plain = yaml.safe_load(render("portainer", "compose.yaml.j2"))["services"]["portainer"]
    assert plain["ports"] == ["9443:9443"]  # HTTP and the edge tunnel are off unless asked for
    agent = yaml.safe_load(render("portainer", "compose.yaml.j2", {"mode": "agent", "version": "2.33.1"}))
    assert list(agent["services"]) == ["agent"] and agent["services"]["agent"]["image"] == "portainer/agent:2.33.1"
    assert agent["services"]["agent"]["ports"] == ["9001:9001"]
    ee = yaml.safe_load(render("portainer", "compose.yaml.j2", {"edition": "ee"}))
    assert ee["services"]["portainer"]["image"] == "portainer/portainer-ee:lts"
    assert check_inputs(hub_modules()["portainer"], {"version": "lts; id"})
    _, warn = order_modules(["portainer"], hub_modules())
    assert warn == ["'portainer' expects 'docker' on the same VM"]
