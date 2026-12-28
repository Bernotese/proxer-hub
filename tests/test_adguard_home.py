"""adguard-home: the first settings, the administrator's login, versions, and who holds port 53. What needs a
real AdGuard Home or systemd was tried in containers; here the helper runs against stand-ins for the programs
it calls."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from proxer.engine import NullReporter
from proxer.engine.modules import (
    build_step,
    check_inputs,
    make_env,
    plan_lines,
    resolve_inputs,
    run_modules,
    vm_context,
)
from proxer.models import VM

from helpers import ROOT, Guest, ctx, hub_modules, render, step

MOD = "adguard-home"
EVIL = "it's; $(touch /tmp/x) \"q\" \\"
HELPER = ROOT / "modules/adguard-home/files/proxer-adguard-home"
FIRST = "First settings (AdGuard Home owns them afterwards)"
RELEASE = "Release of AdGuard Home"
SECRET = {"admin_password": "correct-horse"}


@pytest.fixture
def box(tmp_path):
    """The helper with its folders in tmp_path and stand-ins for ss, ip, systemctl and runuser."""
    text = HELPER.read_text()
    for path in ("/opt/adguard-home", "/var/lib/adguard-home", "/etc/systemd/resolved.conf.d", "/etc/resolv.conf",
                 "/run/systemd/resolve/resolv.conf"):
        assert path in text
        text = text.replace(path, str(tmp_path / path.strip("/").replace("/", "-")))
    (tmp_path / "helper").write_text(text)
    for folder in ("opt-adguard-home", "var-lib-adguard-home", "bin", "state"):
        (tmp_path / folder).mkdir()
    stubs = {
        "ss": 'cat "$STATE/ss" 2>/dev/null || true',
        "ip": "echo '2: eth0    inet 10.0.0.5/24 scope eth0'; echo '2: eth0    inet6 fd00:0:0:0::5/64'",
        "runuser": 'shift 3; exec "$@"',  # -u adguard-home --
        "journalctl": "exit 0",
        # a restart of systemd-resolved frees the port, unless the test says it does not
        "systemctl": 'echo "$*" >> "$STATE/systemctl"; case "$*" in "restart systemd-resolved") '
                     '[ -e "$STATE/stubborn" ] || : > "$STATE/ss" ;; esac; exit 0',
    }
    for name, body in stubs.items():
        (tmp_path / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (tmp_path / "bin" / name).chmod(0o755)

    def run(*args, stdin=""):
        env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "STATE": str(tmp_path / "state")}
        return subprocess.run(["bash", str(tmp_path / "helper"), *args], input=stdin, capture_output=True, text=True,
                              env=env)

    run.root = tmp_path
    run.config = tmp_path / "var-lib-adguard-home/AdGuardHome.yaml"
    run.ss = tmp_path / "state/ss"
    run.resolv = tmp_path / "etc-resolv.conf"
    run.uplink = tmp_path / "run-systemd-resolve-resolv.conf"
    run.dropin = tmp_path / "etc-systemd-resolved.conf.d/proxer-adguard-home.conf"
    return run


def first_settings(inputs=None, password="correct-horse"):
    """What the step hands to the helper: the password, then the settings."""
    cmd = step(MOD, FIRST, inputs, secrets={"admin_password": password}).p("cmd")
    printf, helper = cmd.rsplit("|", 1)
    assert helper.split()[:2] == ["/usr/local/sbin/proxer-adguard-home", "first-settings"]
    return subprocess.run(["bash", "-c", printf], capture_output=True, text=True, check=True).stdout


# --- module ------------------------------------------------------------------------------------------
def test_lints_and_previews():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and mod.conflicts == ["dns-forwarder"]
    assert check_inputs(mod, {}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {}, SECRET), vm_context(VM(name="web01"), None, {}, [MOD]))
    assert lines and not any("!" in x for x in lines), lines


def test_runs_on_the_scripted_guest():
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, {"web_port": 8088})], hub_modules(),
                      {MOD: SECRET}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    assert "--web-addr 0.0.0.0:8088" in conn.files()


def test_needs_a_password():
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, {})], hub_modules(), {}, NullReporter())
    assert res.failed and "useradd" not in "\n".join(conn.scripts)


@pytest.mark.parametrize("given", [{"upstream": ["9.9.9.9; reboot"]}, {"allowed_networks": ["everybody"]},
                                   {"web_port": 0}, {"admin_user": 'a"b'}, {"version": "1.1.0-b.3"}, {"sha256": "abc"}])
def test_bad_values_are_refused(given):
    assert check_inputs(hub_modules()[MOD], given)


def test_service():
    unit = render(MOD, "adguard-home.service.j2", {"listen_address": "127.0.0.1"})
    assert "--no-check-update" in unit and "--web-addr 127.0.0.1:3000\n" in unit and "User=adguard-home" in unit
    # systemd does not ask a Condition...= at its own restarts, and without settings the setup page would be open
    assert "ExecCondition=/usr/bin/test -s /var/lib/adguard-home/AdGuardHome.yaml" in unit


def test_version_of_the_module_and_a_newer_one():
    own = step(MOD, RELEASE)
    pinned = re.search(r"/v([0-9.]+)/AdGuardHome_linux_amd64", own.p("url"))[1]
    text = (ROOT / "modules/adguard-home/module.yaml").read_text()
    assert set(re.findall(r"else '([0-9.]+)'", text)) == {pinned} and f"Empty = {pinned}," in text
    assert set(re.findall(r"> (\[[0-9, ]+\])", text)) == {str([int(x) for x in pinned.split(".")])}
    assert len(own.p("sha256")) == 64
    newer = {"version": "1.10.0", "sha256": "A" * 64}
    assert "/v1.10.0/" in step(MOD, RELEASE, newer).p("url") and step(MOD, RELEASE, newer).p("sha256") == "a" * 64
    assert step(MOD, "Program in the wanted version", newer).p("cmd").endswith("install 1.10.0")
    # once the module is ahead, the version entered before no longer counts
    older = step(MOD, RELEASE, {"version": "1.0.1", "sha256": "a" * 64})
    assert older.params == own.params


def test_arm64_gets_its_own_program():
    mod, c = ctx(MOD)
    raw = next(s for s in mod.steps if s.get("name") == RELEASE)
    c = {**c, "facts": {**c["facts"], "arch": "arm64"}}
    arm = build_step(raw, make_env(Path(mod.path)), c, Path(mod.path))
    assert arm.p("url").endswith("_arm64.tar.gz") and arm.p("sha256") != step(MOD, RELEASE).p("sha256")


# --- settings and login --------------------------------------------------------------------------------
def test_first_settings():
    given = {"upstream": ["[/lab.example/]192.0.2.1", "9.9.9.9"], "web_port": 8088}
    password, _, text = first_settings(given).partition("\n")
    conf = yaml.safe_load(text)
    assert password == "correct-horse" and conf["http"]["address"] == "0.0.0.0:8088"
    assert conf["dns"]["upstream_dns"] == ["[/lab.example/]192.0.2.1", "9.9.9.9"]
    assert {"127.0.0.0/8", "::1", "192.168.0.0/16"} <= set(conf["dns"]["allowed_clients"])
    everybody = yaml.safe_load(first_settings({"allowed_networks": []}).partition("\n")[2])
    assert everybody["dns"]["allowed_clients"] == []  # what AdGuard Home reads as: no restriction


@pytest.mark.parametrize("password", ["correct-horse", EVIL, "pässwörd-ü", "x" * 72])
def test_login_is_written_and_recognised(box, password):
    r = box("first-settings", "admin", stdin=first_settings(password=password))
    assert r.returncode == 0, r.stderr
    conf = yaml.safe_load(box.config.read_text())
    assert [u["name"] for u in conf["users"]] == ["admin"]
    assert re.match(r"\$2b\$10\$.{53}$", conf["users"][0]["password"])
    assert conf["dns"]["upstream_dns"] and conf["schema_version"] == 35
    assert box.config.stat().st_mode & 0o777 == 0o600 and password not in box.config.read_text()
    assert box("login-ok", "admin", stdin=password + "\n").returncode == 0
    assert box("login-ok", "admin", stdin="another-one\n").returncode == 1
    assert box("login-ok", "root", stdin=password + "\n").returncode == 1
    assert box("has-settings").returncode == 1  # until AdGuard Home has answered once with them
    (box.root / "opt-adguard-home/first-run").unlink()
    assert box("has-settings").returncode == 0


def test_a_new_password_changes_nothing_else(box):
    """The file as AdGuard Home writes it, with a second user, a rewrite and a client that also has a name."""
    before = ('http:\n  address: 0.0.0.0:3000\nusers:\n  - name: admin\n    password: $2a$10$old\n'
              '  - name: "eve"\n    password: $2a$10$eve\n'
              "auth_attempts: 5\nfiltering:\n  rewrites:\n    - domain: web01.lab.example\n      answer: 192.0.2.7\n"
              "clients:\n  persistent:\n    - name: admin\n      password: no\n")
    box.config.write_text(before)
    assert box("set-login", "admin", stdin="correct-horse\n").returncode == 0
    old, new = yaml.safe_load(before), yaml.safe_load(box.config.read_text())
    assert new["users"][0]["password"] != "$2a$10$old" and new["users"][1] == old["users"][1]
    assert {k: v for k, v in new.items() if k != "users"} == {k: v for k, v in old.items() if k != "users"}
    assert box("set-login", "boss", stdin="correct-horse\n").returncode == 0  # another name is added
    assert [u["name"] for u in yaml.safe_load(box.config.read_text())["users"]] == ["admin", "eve", "boss"]
    calls = (box.root / "state/systemctl").read_text().splitlines()
    assert calls.index("stop adguard-home.service") < calls.index("start adguard-home.service")


@pytest.mark.parametrize("password, why", [("", "empty"), ("ü" * 40, "72 bytes")])
def test_passwords_adguard_home_does_not_take(box, password, why):
    box.config.write_text("users: []\n")
    r = box("set-login", "admin", stdin=password + "\n")
    assert r.returncode == 1 and why in r.stderr and box.config.read_text() == "users: []\n"


def test_a_link_in_the_data_folder_leads_nowhere(box):
    """The folder is the service's own. What a hacked AdGuard Home leaves there must not send root to another file."""
    other = box.root / "other"
    other.write_text("untouched\n")
    for name in ("AdGuardHome.yaml.new", ".new.yaml"):
        (box.config.parent / name).symlink_to(other)
    box.config.write_text("users: []\n")
    assert box("set-login", "admin", stdin="correct-horse\n").returncode == 0
    assert other.read_text() == "untouched\n" and "admin" in box.config.read_text()
    # and root itself neither reads nor writes there
    lines = [x for x in HELPER.read_text().splitlines() if "$CONFIG" in x and not x.lstrip().startswith("#")]
    assert all("as_owner" in x or "-s \"$CONFIG\"" in x or "' sh \"$CONFIG\"" in x for x in lines), lines


# --- updates -------------------------------------------------------------------------------------------
def program(version):
    return f"#!/bin/bash\necho 'AdGuard Home, version v{version}'\n"


@pytest.fixture
def updated(box):
    """AdGuard Home 1.0.3 is installed, the release that was downloaded is 1.0.4. It never answers: nothing listens."""
    app = box.root / "opt-adguard-home"
    (app / "AdGuardHome").write_text(program("1.0.3"))
    (app / "AdGuardHome").chmod(0o755)
    box.config.write_text("schema_version: 35\n")
    new = box.root / "new/AdGuardHome"
    new.mkdir(parents=True)
    (new / "AdGuardHome").write_text(program("1.0.4"))
    (new / "AdGuardHome").chmod(0o755)
    subprocess.run(["tar", "-czf", app / "AdGuardHome.tar.gz", "-C", new.parent, "AdGuardHome"], check=True)
    # do not wait half a minute for an answer
    helper = box.root / "helper"
    helper.write_text(helper.read_text().replace("SECONDS + 30", "SECONDS + 1"))
    box.app = app
    return box


def test_an_update_that_does_not_answer_is_taken_back(updated):
    r = updated("install", "1.0.4")
    assert r.returncode == 1 and "1.0.4 did not answer" in r.stderr
    assert "1.0.3" in (updated.app / "AdGuardHome").read_text() and not (updated.app / "updating").exists()
    assert updated("installed", "1.0.3").returncode == 0 and updated("installed", "1.0.4").returncode == 1


def test_an_update_that_was_cut_off_is_not_taken_for_done(updated):
    (updated.app / "AdGuardHome").rename(updated.app / "AdGuardHome.before-update")
    (updated.app / "AdGuardHome").write_text(program("1.0.4"))
    (updated.app / "AdGuardHome").chmod(0o755)
    (updated.app / "settings.before-update").write_text("schema_version: 35\n")
    (updated.app / "updating").touch()
    updated.config.write_text("schema_version: 36\n")
    assert updated("installed", "1.0.4").returncode == 1
    assert updated("install", "1.0.3").returncode == 0
    assert "1.0.3" in (updated.app / "AdGuardHome").read_text()
    assert updated.config.read_text() == "schema_version: 35\n"


def test_settings_of_a_newer_version_are_not_given_to_an_older_one(updated):
    (updated.app / "AdGuardHome").unlink()  # as after a removal
    (updated.app / "newest-version").write_text("1.1.0\n")
    r = updated("install", "1.0.4")
    assert r.returncode == 1 and "Enter 1.1.0 or newer" in r.stderr and not (updated.app / "AdGuardHome").exists()


# --- port 53 -------------------------------------------------------------------------------------------
STUB = 'udp UNCONN 0 0 127.0.0.53%lo:53 0.0.0.0:* users:(("systemd-resolve",pid=999999,fd=14))\n'
DNSMASQ = 'udp UNCONN 0 0 10.0.0.5:53 0.0.0.0:* users:(("dnsmasq",pid=999998,fd=4))\n'


def test_another_dns_server_stops_the_run(box):
    box.ss.write_text(STUB + DNSMASQ)
    r = box("free", "3000")
    assert r.returncode == 1 and "dnsmasq (10.0.0.5:53)" in r.stderr and "systemd-resolve" not in r.stderr
    box.ss.write_text("")
    assert box("free", "3000").returncode == 0 and box("free", "53").returncode == 1


def test_a_hand_over_that_was_cut_off_is_finished(box):
    """The port is free, but the machine still asks the listener that is gone."""
    box.ss.write_text("")
    box.uplink.write_text("nameserver 192.0.2.53\n")
    box.resolv.write_text("nameserver 127.0.0.53\n")
    box.dropin.parent.mkdir()
    box.dropin.write_text("[Resolve]\nDNSStubListener=no\n")
    assert box("port53-free").returncode == 1
    assert box("free-port53").returncode == 0 and "192.0.2.53" in box.resolv.read_text()


def test_a_resolv_conf_somebody_wrote_since_stays(box):
    box.dropin.parent.mkdir()
    box.dropin.write_text("[Resolve]\nDNSStubListener=no\n")
    (box.root / "opt-adguard-home/resolv.conf.before").write_text("nameserver 127.0.0.53\n")
    box.resolv.write_text("nameserver 192.0.2.99\n")
    assert box("restore-resolver").returncode == 0
    assert box.resolv.read_text() == "nameserver 192.0.2.99\n" and not box.dropin.exists()


def test_systemd_resolved_gives_up_the_port_and_gets_it_back(box):
    box.ss.write_text(STUB)
    box.uplink.write_text("nameserver 192.0.2.53\n")
    box.resolv.write_text("nameserver 127.0.0.53\n")
    assert box("port53-free").returncode == 1
    r = box("free-port53")
    assert r.returncode == 0, r.stderr
    assert "DNSStubListener=no" in box.dropin.read_text() and "192.0.2.53" in box.resolv.read_text()
    assert box("port53-free").returncode == 0
    assert box("restore-resolver").returncode == 0
    assert not box.dropin.exists() and box.resolv.read_text() == "nameserver 127.0.0.53\n"
    assert not box.resolv.is_symlink()


@pytest.mark.parametrize("uplink, stubborn, why", [("# No DNS servers known.\n", False, "no DNS server of its own"),
                                                   ("nameserver 192.0.2.53\n", True, "could not give up port 53")])
def test_the_machine_keeps_its_dns_when_the_port_cannot_be_freed(box, uplink, stubborn, why):
    box.ss.write_text(STUB)
    box.uplink.write_text(uplink)
    box.resolv.write_text("nameserver 127.0.0.53\n")
    if stubborn:
        (box.root / "state/stubborn").touch()
    r = box("free-port53")
    assert r.returncode == 1 and why in r.stderr
    assert not box.dropin.exists() and box.resolv.read_text() == "nameserver 127.0.0.53\n"


@pytest.mark.parametrize("servers, fine", [(["192.0.2.53"], True), (["10.0.0.5", "192.0.2.53"], True),
                                           (["10.0.0.5"], False), (["127.0.0.1"], False),
                                           (["fd00::5", "::1", "::ffff:127.0.0.1"], False), (["fd00::53"], True),
                                           (["fe80::1%eth0"], True)])
def test_removal_needs_another_dns_server(box, servers, fine):
    box.resolv.write_text("".join(f"nameserver {s}\n" for s in servers))
    assert (box("own-dns").returncode == 0) is fine


# --- removal and shell ----------------------------------------------------------------------------------
def test_removal_keeps_the_data_and_asks_first():
    steps = hub_modules()[MOD].remove
    assert "own-dns" in steps[0]["command"]["onlyif"]
    gone = [p for s in steps if "file" in s for p in s.get("loop", [])]
    assert gone[-1] == "/usr/local/sbin/proxer-adguard-home"  # the steps before need it
    assert not any(p.startswith("/var/lib/adguard-home") for p in gone)


def test_every_shell_line_is_valid():
    mod, c = ctx(MOD, {"version": "1.10.0", "sha256": "a" * 64}, secrets={"admin_password": EVIL})
    env, seen = make_env(Path(mod.path)), 0
    for raw in [*mod.steps, *mod.remove, *mod.handlers.values()]:
        if "command" not in raw:
            continue
        s = build_step(raw, env, c, Path(mod.path))
        for line in filter(None, (s.p("cmd"), s.p("unless"), s.p("onlyif"))):
            r = subprocess.run(["bash", "-n"], input=line, capture_output=True, text=True)
            assert r.returncode == 0 and not r.stderr, (line, r.stderr)
            seen += 1
    assert seen > 20


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="needs shellcheck")
def test_helper_passes_shellcheck():
    r = subprocess.run(["shellcheck", str(HELPER)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
