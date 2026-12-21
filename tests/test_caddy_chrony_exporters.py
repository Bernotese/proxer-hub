"""Caddy, the time server and the exporters for databases and containers."""
import subprocess

import pytest
import yaml
from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, order_modules, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.models import VM

from helpers import hub_modules
from test_base_modules import Guest, render, step

NEW = ["caddy", "chrony", "postgres-exporter", "mysql-exporter", "cadvisor"]


@pytest.mark.parametrize("mid", NEW)
def test_modules_lint_preview_and_run(mid):
    mod = hub_modules()[mid]
    assert mod.errors == [] and mod.notes and mod.icon
    assert check_inputs(mod, {}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {}, {}), vm_context(VM(name="web01"), None, {}, [mid]))
    assert lines and not any("!" in x for x in lines), lines
    res = run_modules(Guest(), vm_context(VM(name="web01"), "10.0.0.5"), [(mid, {})], hub_modules(), {},
                      NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]


@pytest.mark.parametrize("mid", NEW)
def test_shell_is_valid(mid):
    mod = hub_modules()[mid]
    names = [s["name"] for s in mod.steps if "command" in s]
    for given in ({}, {"https": "files"}, {"table_sizes": True}):
        given = {k: v for k, v in given.items() if k in mod.inputs}
        for name in names:
            s = step(mid, name, given)
            for script in (s.p("cmd"), s.p("unless")):
                r = subprocess.run(["bash", "-n"], input=script or "", capture_output=True, text=True)
                assert r.returncode == 0 and not r.stderr, (name, r.stderr)


def test_exporters_run_after_their_databases():
    mods = hub_modules()
    order, warn = order_modules(["mysql-exporter", "postgres-exporter", "mariadb", "postgresql"], mods)
    assert warn == []
    assert order.index("mariadb") < order.index("mysql-exporter")
    assert order.index("postgresql") < order.index("postgres-exporter")


# --- caddy ------------------------------------------------------------------------------------------
SITES = "# mine\na.lab, b.lab, :8081 = /srv/www\npve.lab=https://10.0.0.2:8006\n*.x.lab = 10.0.0.3:80\n"


def test_caddy_sites():
    out = render("caddy", "Caddyfile.j2", {"sites": SITES, "https": "internal", "insecure_targets": True})
    assert "\na.lab, b.lab {\n\ttls internal\n\tencode zstd gzip\n\troot * /srv/www\n\tfile_server\n}" in out
    # no host name, nothing to certify: plain HTTP
    assert "\nhttp://:8081 {\n\tencode zstd gzip\n\troot * /srv/www" in out
    assert "reverse_proxy https://10.0.0.2:8006 {\n\t\ttransport http {\n\t\t\ttls_insecure_skip_verify" in out
    assert "\n*.x.lab {" in out and "\treverse_proxy 10.0.0.3:80\n}" in out
    assert out.count("{") == out.count("}") and "/usr/share/caddy" not in out
    out = render("caddy", "Caddyfile.j2", {"sites": SITES, "https": "off", "compress": False})
    assert "\nhttp://a.lab, http://b.lab, http://:8081 {" in out
    assert "tls" not in out.replace("tls_", "") and "encode" not in out and "skip_verify" not in out
    out = render("caddy", "Caddyfile.j2", {"sites": SITES, "https": "public", "email": "a@example.org"})
    assert "\temail a@example.org\n" in out and "\ttls" not in out
    assert ":80 {\n\troot * /usr/share/caddy" in render("caddy", "Caddyfile.j2")
    assert "/usr/share/caddy" not in render("caddy", "Caddyfile.j2", {"extra": ":81 {\n\trespond hi\n}"})


def test_caddy_certificate_from_files():
    out = render("caddy", "Caddyfile.j2", {"sites": SITES, "https": "files"})
    assert "\ttls /run/caddy-tls/cert.pem /run/caddy-tls/key.pem\n" in out
    s = step("caddy", "Certificate for the service", {"https": "files", "key_path": "/etc/ssl/k.pem"})
    assert s.p("state") == "present" and "-m 0400 /etc/ssl/k.pem /run/caddy-tls/key.pem" in s.p("content")
    assert step("caddy", "Certificate for the service").p("state") == "absent"


def test_caddy_refuses_bad_sites():
    mod = hub_modules()["caddy"]
    assert check_inputs(mod, {"sites": SITES}) == []
    for bad in ("a.lab", "a.lab = ", "a.lab = /srv/{x}", "a.lab = http://h:80/path", "a b = h:1", "a.lab { = h:1"):
        assert check_inputs(mod, {"sites": bad}), bad


# --- chrony -----------------------------------------------------------------------------------------
def test_chrony_config():
    out = render("chrony", "chrony.conf.j2")
    assert "\npool 2.pool.ntp.org iburst maxsources 4\n" in out
    assert "\nallow 192.168.0.0/16\n" in out and "\nlocal stratum 10\n" in out
    out = render("chrony", "chrony.conf.j2", {"sources": ["192.168.1.1", "fd00::1", "time.cloudflare.com"], "nts": True,
                                              "allow": [], "dhcp_sources": False})
    assert "\nserver 192.168.1.1 iburst nts\n" in out and "\nserver fd00::1 iburst nts\n" in out
    assert "\npool time.cloudflare.com iburst maxsources 4 nts\n" in out
    # nobody may ask: no time server, and no made-up time either
    assert "allow" not in out and "local" not in out and "sourcedir" not in out
    mod = hub_modules()["chrony"]
    assert check_inputs(mod, {"allow": ["all"]}) and check_inputs(mod, {"sources": []})


# --- exporters --------------------------------------------------------------------------------------
def test_mysql_exporter_reads_tables_only_when_asked():
    name = "Database user for the exporter"
    plain, sizes = step("mysql-exporter", name), step("mysql-exporter", name, {"table_sizes": True})
    assert "GRANT PROCESS, REPLICATION CLIENT ON *.*" in plain.p("cmd") and "&& ! {" in plain.p("unless")
    assert "GRANT PROCESS, REPLICATION CLIENT, SELECT ON *.*" in sizes.p("cmd") and "! {" not in sizes.p("unless")
    assert "--collect.info_schema.tables" in step("mysql-exporter", "Settings", {"table_sizes": True}).p("content")
    assert "--collect" not in step("mysql-exporter", "Settings").p("content")


def test_exporter_settings():
    given = {"listen_address": "10.0.0.5", "port": 9999, "extra_args": "--log.level=warn"}
    for mid in ("postgres-exporter", "mysql-exporter"):
        content = step(mid, "Settings", given).p("content")
        assert '--web.listen-address=10.0.0.5:9999 --log.level=warn"' in content
        assert check_inputs(hub_modules()[mid], {"extra_args": '"; x'})


def test_cadvisor_compose():
    svc = yaml.safe_load(render("cadvisor", "compose.yaml.j2"))["services"]["cadvisor"]
    assert svc["ports"] == ["9338:8080"] and "privileged" not in svc
    svc = yaml.safe_load(render("cadvisor", "compose.yaml.j2", {"listen_address": "10.0.0.5", "interval": 30}))
    svc = svc["services"]["cadvisor"]
    assert svc["ports"] == ["10.0.0.5:9338:8080"] and "--housekeeping_interval=30s" in svc["command"]


# --- ssl --------------------------------------------------------------------------------------------
def test_ssl_skips_services_that_are_not_installed_yet():
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [("ssl", {"reload": ["caddy"]})], hub_modules(),
                      {"ssl": {"certificate": "certificate", "private_key": "private-key"}}, NullReporter())
    assert not res.failed
    script = conn.scripts[-1]
    assert "if installed caddy; then systemctl try-reload-or-restart caddy; fi" in script
