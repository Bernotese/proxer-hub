"""syncthing: what the helper changes in Syncthing's settings and what it leaves alone. It runs here against a small
stand-in for Syncthing's API; the real program was tried in containers."""
import http.server
import json
import os
import re
import runpy
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.models import VM

from helpers import ROOT, Guest, hub_modules, step

MOD = "syncthing"
EVIL = "it's; $(touch /tmp/x) \"q\" ä \\"
HELPER = ROOT / "modules/syncthing/files/proxer-syncthing"
ME, PHONE, LAPTOP = ("-".join([c * 7] * 8) for c in "MPL")
APPLY = "Folders, devices and settings"


class FakeSyncthing:
    """The parts of the API the helper uses, with the settings in memory."""

    def __init__(self, config: Path):
        self.config, self.password, self.writes = config, "", []
        self.options = {"globalAnnounceEnabled": True, "relaysEnabled": True, "natEnabled": True, "urAccepted": 0,
                        "crashReportingEnabled": True, "maxSendKbps": 7}
        self.gui = {"user": "", "password": "", "address": "127.0.0.1:8384"}
        self.devices = {ME: {"deviceID": ME, "name": "box"}}
        self.folders, self.ignores = {}, {}
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def handle_one(self):
                data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "null")
                code, out = fake.answer(self.command, self.path, data, self.headers["X-API-Key"])
                self.send_response(code)
                self.end_headers()
                self.wfile.write(b"" if out is None else json.dumps(out).encode())

            do_GET = do_PUT = do_PATCH = do_POST = do_DELETE = handle_one

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.save()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def save(self):
        """config.xml always names the port of this stand-in, whatever address was set."""
        self.config.write_text(f"<configuration><gui tls='false'><address>127.0.0.1:{self.server.server_port}</address>"
                               "<apikey>k</apikey></gui></configuration>")

    def answer(self, method, path, data, key):
        path, _, query = path.partition("?")
        if path == "/rest/noauth/health":
            return 200, {"status": "OK"}
        if path == "/rest/noauth/auth/password":
            good = data == {"username": self.gui["user"], "password": self.password}
            return (204, None) if good else (403, None)
        if key != "k":
            return 403, None
        if method != "GET":
            self.writes.append((method, path))
        if path == "/rest/system/status":
            return 200, {"myID": ME}
        if path == "/rest/db/ignores":
            ident = query.removeprefix("folder=")
            if method == "POST":
                self.ignores[ident] = data["ignore"]
            return 200, {"ignore": self.ignores.get(ident)}
        kind, _, ident = path.removeprefix("/rest/config/").partition("/")
        if kind in ("options", "gui"):
            target = getattr(self, kind)
            if method == "PATCH":
                if "password" in data:
                    self.password = data["password"]
                    data = {**data, "password": "$2a$hash"}
                target.update(data)
            return 200, target
        table = getattr(self, kind)
        if method == "GET":
            return 200, list(table.values())
        if method == "DELETE":
            del table[ident]
            if kind == "devices":
                for f in self.folders.values():
                    f["devices"] = [d for d in f["devices"] if d["deviceID"] != ident]
        elif method == "PUT":
            if kind == "devices" and ident.startswith("BBB"):
                return 400, None
            table[ident] = data
            if kind == "folders":
                os.makedirs(data["path"] + "/.stfolder", exist_ok=True)
        else:
            table[ident].update(data)
        return 200, None


@pytest.fixture
def box(tmp_path, monkeypatch):
    """The helper's functions with a fake Syncthing, and `runuser` taken away: everything runs as this account."""
    env = runpy.run_path(str(HELPER))
    fake = FakeSyncthing(tmp_path / "config.xml")
    glob = env["settle"].__globals__
    monkeypatch.setitem(glob, "STATE", str(tmp_path / "state"))
    monkeypatch.setitem(glob, "config_file", lambda user: str(fake.config))
    monkeypatch.setitem(glob, "as_user", lambda user, *cmd: subprocess.run(cmd, capture_output=True, text=True))
    me = glob["pwd"].getpwuid(os.getuid()).pw_name
    monkeypatch.setattr(glob["time"], "sleep", lambda s: None)

    def run(act=True, **given):
        want = {"user": me, "folders": [], "devices": [], "ignore": [], "internet": True, "web_on_network": False,
                "web_port": 8384, "web_user": "admin", "web_password": None, **given}
        fake.writes.clear()
        return env["settle"](want, env["Api"](me), act)

    run.fake, run.dir = fake, tmp_path
    yield run
    fake.server.shutdown()


# --- module ------------------------------------------------------------------------------------------
def test_lints_and_previews():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and mod.notes and mod.checks
    given = {"user": "sam", "folders": ["/srv/notes/vault"]}
    assert check_inputs(mod, given) == []
    lines = plan_lines(mod, resolve_inputs(mod, given, {}), vm_context(VM(name="web01"), None, {}, [MOD]))
    assert lines and not any("!" in x for x in lines), lines


def test_runs_on_the_scripted_guest():
    conn = Guest()
    given = {"user": "sam", "folders": ["/srv/notes/my vault"], "devices": [f"phone={PHONE}"]}
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, given)], hub_modules(), {}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    assert "syncthing@sam" in "\n".join(conn.scripts)


@pytest.mark.parametrize("given", [{"user": "root"}, {"user": "sam; reboot"}, {"folders": ["notes"]},
                                   {"folders": ["/"]}, {"devices": ["phone"]}, {"devices": ["phone=ABC-DEF"]},
                                   {"web_port": 80}])
def test_bad_values_are_refused(given):
    assert check_inputs(hub_modules()[MOD], {"user": "sam", **given})


def test_an_account_whose_name_begins_with_root_is_fine():
    assert check_inputs(hub_modules()[MOD], {"user": "rooty"}) == []


def test_what_the_helper_gets_is_what_was_entered():
    given = {"user": "sam", "folders": [f"/srv/{EVIL}"], "web_user": "sam"}
    s = step(MOD, APPLY, given, secrets={"web_password": EVIL})
    for line in (s.p("cmd"), s.p("unless")):
        printf, helper = line.rsplit("|", 1)
        assert helper.split()[0] == "/usr/local/sbin/proxer-syncthing"
        got = json.loads(subprocess.run(["bash", "-c", printf], capture_output=True, text=True, check=True).stdout)
        assert got["folders"] == [f"/srv/{EVIL}"] and got["web_password"] == EVIL and got["internet"] is True


def test_the_network_reaches_the_page_only_with_a_password():
    name = "The web page has a password before the network reaches it"

    def first_step(**secrets):
        given = {"user": "sam", "web_on_network": True}
        res = run_modules(Guest(), vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, given)], hub_modules(),
                          {MOD: secrets}, NullReporter())
        return {r.step: r.status for r in res.results}.get(name, "skipped")

    assert first_step() != "skipped" and first_step(web_password="correct-horse") == "skipped"
    raw = next(s for s in hub_modules()[MOD].steps if s["name"] == name)["command"]
    assert raw["unless"] == "false" and "exit 1" in raw["cmd"]


def test_removal_keeps_files_settings_and_package():
    text = str(hub_modules()[MOD].remove)
    assert "disable --now" in text and "package" not in text and "/var/lib/proxer-syncthing" not in text


# --- helper ------------------------------------------------------------------------------------------
def test_first_run_and_then_nothing_to_do(box):
    vault = box.dir / "notes" / "vault"
    given = {"folders": [str(vault)], "devices": [f"phone={PHONE}", LAPTOP, ME], "ignore": [".obsidian/workspace.json"],
             "web_password": EVIL, "web_user": "sam"}
    assert box(act=False, **given) and not box.fake.writes and not vault.exists()
    assert box(**given)
    assert box.fake.devices[PHONE]["name"] == "phone" and set(box.fake.devices) == {ME, PHONE, LAPTOP}
    folder, = box.fake.folders.values()
    assert folder["path"] == str(vault) and folder["label"] == "vault"
    assert [d["deviceID"] for d in folder["devices"]] == [ME, PHONE, LAPTOP]
    assert box.fake.ignores[folder["id"]] == [".obsidian/workspace.json"]
    assert box.fake.options["urAccepted"] == -1 and not box.fake.options["crashReportingEnabled"]
    assert box.fake.options["maxSendKbps"] == 7 and box.fake.password == EVIL
    assert box(**given) == [] and not box.fake.writes


def test_only_what_the_module_added_goes_again(box):
    theirs = {"id": "own", "path": str(box.dir / "own"), "label": "own",
              "devices": [{"deviceID": ME}, {"deviceID": LAPTOP}]}
    (box.dir / "own").mkdir()
    box.fake.devices[LAPTOP] = {"deviceID": LAPTOP, "name": "laptop"}
    box.fake.folders["own"] = theirs
    box(folders=[str(box.dir / "own"), str(box.dir / "new")], devices=[PHONE])
    assert {d["deviceID"] for d in box.fake.folders["own"]["devices"]} == {ME, LAPTOP, PHONE}
    assert len(box.fake.folders) == 2
    box()
    assert set(box.fake.devices) == {ME, LAPTOP} and list(box.fake.folders) == ["own"]
    assert {d["deviceID"] for d in box.fake.folders["own"]["devices"]} == {ME, LAPTOP}
    assert (box.dir / "new").is_dir()
    assert box() == []


def test_a_folder_in_the_home_is_recognised(box):
    home = os.path.expanduser("~")
    box.fake.folders["own"] = {"id": "own", "path": "~/x-not-there", "label": "x", "devices": [{"deviceID": ME}]}
    assert box(act=False, folders=[f"{home}/x-not-there/"], devices=[]) == [
        "no usage statistics and crash reports to the makers of Syncthing"]


def test_patterns_are_added_and_the_rest_stays(box):
    box(folders=[str(box.dir / "v")])
    ident, = box.fake.folders
    box.fake.ignores[ident] = ["*.tmp"]
    box(folders=[str(box.dir / "v")], ignore=["*.tmp", ".DS_Store"])
    assert box.fake.ignores[ident] == [".DS_Store", "*.tmp"]


def test_an_answer_about_statistics_stays(box):
    box.fake.options["urAccepted"] = 3
    box()
    assert box.fake.options["urAccepted"] == 3 and box.fake.options["crashReportingEnabled"]


def test_without_the_internet_and_with_a_new_password(box):
    box(web_password="first-one")
    assert box(act=False, web_password="other-one", internet=False) == [
        "devices are found over the internet: no", "login of the web page"]
    box(web_password="other-one", internet=False)
    assert box.fake.password == "other-one"
    assert not any(box.fake.options[k] for k in ("globalAnnounceEnabled", "relaysEnabled", "natEnabled"))
    # no password entered: the one that is set stays
    assert box(internet=False) == []


def test_a_wrong_device_id_is_said(box, capsys):
    with pytest.raises(SystemExit):
        box(devices=["-".join(["BBBBBBB"] * 8)])
    assert "copied completely" in capsys.readouterr().err


@pytest.mark.skipif(os.getuid() == 0, reason="root may write everywhere")
def test_a_folder_of_somebody_else_is_refused(box, capsys):
    with pytest.raises(SystemExit):
        box(folders=["/usr/lib"])
    assert "may not read and write /usr/lib" in capsys.readouterr().err and not box.fake.folders


def test_another_syncthing_is_noticed(tmp_path):
    stub = tmp_path / "systemctl"
    stub.write_text("#!/bin/sh\necho 'syncthing@kim.service loaded active running Syncthing'\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    other = subprocess.run([sys.executable, str(HELPER), "alone", "sam"], capture_output=True, text=True, env=env)
    assert other.returncode == 1 and "syncthing@kim.service runs here already" in other.stderr
    assert subprocess.run([sys.executable, str(HELPER), "alone", "kim"], env=env).returncode == 0


def test_helper_needs_nothing_new_from_python():
    """Debian 11 has Python 3.9."""
    text = HELPER.read_text()
    assert not re.search(r"^\s*match |removeprefix|\bstr \| ", text, re.M)
    compile(text, str(HELPER), "exec")
