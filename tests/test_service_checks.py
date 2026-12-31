"""The service checks of the modules: they render with the defaults, and what listens on a port has one."""
import subprocess
from pathlib import Path

import pytest
from proxer.engine.modules import load_module, render_checks, vm_context
from proxer.engine.servicechecks import script
from proxer.models import VM

ROOT = Path(__file__).resolve().parent.parent / "modules"
MODULES = {d.name: load_module(d, "workspace") for d in sorted(ROOT.iterdir()) if d.is_dir()}
FACTS = {"os_id": "debian", "os_version": "13", "codename": "trixie", "arch": "amd64", "hostname": "t1", "cpus": 1,
         "memory_mb": 1024, "interfaces": [{"name": "eth0", "mac": "", "addresses": ["10.0.0.5/24"]},
                                           {"name": "eth1", "mac": "", "addresses": ["10.10.0.1/24"]}]}


def checks(mid: str, **inputs) -> dict[str, dict]:
    vm = vm_context(VM(name="t1", user="root"), "10.0.0.5", {}, [mid])
    found, bad = render_checks(MODULES[mid], inputs, vm, FACTS)
    assert not bad, bad
    return {c["name"]: c for c in found}


@pytest.mark.parametrize("mid", [m for m, mod in MODULES.items() if mod.checks])
def test_checks_render_with_the_defaults(mid):
    given = {"interface": "eth1"} if "interface" in MODULES[mid].inputs else {}
    for c in checks(mid, **given).values():
        r = subprocess.run(["bash", "-n"], input=script(c), text=True, capture_output=True)
        assert r.returncode == 0, r.stderr


def test_a_module_that_opens_a_port_says_what_must_answer():
    assert [m for m, mod in MODULES.items() if mod.ports and not mod.checks] == []


def test_caddy_asks_every_site():
    sites = "app.lab, www.app.lab = http://10.0.0.5:3000\n:8080 = /srv/www\n*.lab = 10.0.0.6:80"
    got = checks("caddy", sites=sites, https="internal")
    assert [(c.get("target"), c.get("verify")) for n, c in got.items() if n.startswith("Site")] == \
        [("https://app.lab/", False), ("http://127.0.0.1:8080/", False)]
    assert "verify" not in checks("caddy", sites=sites)["Site app.lab"]
    assert checks("caddy", sites=sites, https="off")["Site app.lab"]["target"] == "http://app.lab/"
    assert list(checks("caddy")) == ["Caddy", "Welcome page"]


def test_addresses_follow_the_inputs():
    assert checks("prometheus", external_url="https://x.lab/prom/")["Prometheus is ready"]["target"] == \
        "http://127.0.0.1:9090/prom/-/ready"
    assert checks("prometheus", external_url="https://x.lab")["Prometheus is ready"]["target"] == \
        "http://127.0.0.1:9090/-/ready"
    assert checks("grafana", listen_address="10.0.0.5", port=80)["Web interface"]["target"] == \
        "http://10.0.0.5:80/api/health"
    assert "/dev/udp/10.10.0.1/53" in checks("dns-forwarder", interface="eth1")["DNS answers"]["target"]
    assert list(checks("nginx")) == ["Web page"]
    assert list(checks("nginx", proxy_pass="http://127.0.0.1:3000")) == ["Page behind the proxy"]
    assert list(checks("container", check_url="http://127.0.0.1:8080/")) == ["Container runs", "Page of the container"]
    assert list(checks("container")) == ["Container runs"]


def test_chrony_does_not_take_its_own_clock_for_a_time_source(tmp_path):
    ask = script(checks("chrony")["Clock is synchronised"])
    for ref, leap, ok in (("C0A80101 (192.168.1.1)", "Normal", True), ("7F7F0101 ()", "Normal", False),
                          ("00000000 ()", "Not synchronised", False)):
        text = f"Reference ID    : {ref}\nLeap status     : {leap}"
        (tmp_path / "chronyc").write_text(f"#!/bin/sh\necho '{text}'\n")
        (tmp_path / "chronyc").chmod(0o755)
        r = subprocess.run(["bash"], input=ask, text=True, capture_output=True,
                           env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
        assert ("@@check ok" in r.stdout) is ok, r.stdout + r.stderr


def test_what_needs_the_network_is_not_asked_in_a_restore_test():
    """The copy of a machine that Proxer restores to test a backup has no network."""
    assert {m for m, mod in MODULES.items() if any(c.get("isolated") is False for c in mod.checks)} == \
        {"chrony", "nfs", "mysql-exporter", "postgres-exporter", "restic-backup", "gitlab-runner",
         "ai-projects", "alloy", "proton-mail-relay"}
