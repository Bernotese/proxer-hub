"""proxmox-backup-server: what the module writes, and its setup script run against stand-ins for Proxmox' tools."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.models import VM

from helpers import hub_modules
from test_base_modules import Guest, step

MID = "proxmox-backup-server"
SECRETS = {"password": "man'age $me", "storage_password": 'st"ore\\it'}
NFS = "nas.lab:/mnt/tank/pbs"


def script() -> Path:
    return Path(hub_modules()[MID].path) / "files" / "proxer-pbs.sh"


def test_module_lints_and_runs_on_a_fake_guest():
    mod = hub_modules()[MID]
    assert mod.errors == [] and mod.notes
    ctx = vm_context(VM(name="pbs"), None, {}, [MID])
    lines = plan_lines(mod, resolve_inputs(mod, {"nfs": NFS}, SECRETS), ctx)
    assert lines and not any("{{" in x for x in lines), lines
    assert not any(s in x for s in SECRETS.values() for x in lines)
    res = run_modules(Guest(), ctx, [(MID, {"nfs": NFS})], hub_modules(), {MID: SECRETS}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]


def test_inputs_are_checked():
    mod = hub_modules()[MID]
    for good in ("", NFS, "10.0.0.9:/export/a-b_c.d"):
        assert check_inputs(mod, {"nfs": good}) == [], good
    for bad in ("nas", "/mnt/x", "nas:/a b", "nas:/a;reboot", "nas:relative"):
        assert check_inputs(mod, {"nfs": bad}), bad
    for bad in ("ab", "a/b", "-abc", "x" * 33):
        assert check_inputs(mod, {"datastore": bad}), bad


def test_only_one_repository_is_on():
    enterprise = step(MID, "Enterprise repository on or off")
    assert "Enabled: no\n" in enterprise.p("content")
    assert step(MID, "Repository without subscription").p("state") == "present"
    assert "Enabled: yes\n" in step(MID, "Enterprise repository on or off", {"subscription": True}).p("content")
    assert step(MID, "Repository without subscription", {"subscription": True}).p("state") == "absent"


# --- the script ------------------------------------------------------------------------------------------
MANAGER = r'''
echo "$*" >> "$STATE/calls"
case "$1 $2" in
  "datastore list") cat "$STATE/datastores" ;;
  "datastore create") echo "[{\"name\":\"$3\"}]" > "$STATE/datastores" ;;
  "task list") cat "$STATE/tasks" ;;
  "user list") cat "$STATE/users" ;;
  "user create") jq -c --arg u "$3" '. + [{userid: $u}]' "$STATE/users" > "$STATE/n" && mv "$STATE/n" "$STATE/users" ;;
  "acl list") cat "$STATE/acl" ;;
  "acl update") jq -c --arg p "$3" --arg r "$4" --arg u "$6" '. + [{ugid: $u, roleid: $r, path: $p}]' \
    "$STATE/acl" > "$STATE/n" && mv "$STATE/n" "$STATE/acl" ;;
esac
'''
# The login: right when the password on stdin is the one that was set for the account.
CURL = r'''
for a in "$@"; do [[ "$a" == username=* ]] && user="${a#username=}"; done
[[ "$(cat "${@: -1}" 2>/dev/null; cat)" == "$(cat "$STATE/pw-$user" 2>/dev/null)" && -e "$STATE/pw-$user" ]]
'''
DEBUG = 'echo "debug $1 $2 $3 $4 $5" >> "$STATE/calls"\nprintf %s "$7" > "$STATE/pw-$5"\n'


@pytest.fixture
def server(tmp_path):
    if not shutil.which("jq"):
        pytest.skip("no jq")
    fakes, store = tmp_path / "bin", tmp_path / "store"
    fakes.mkdir()
    (store / "backup").mkdir(parents=True)
    for name, body in {"proxmox-backup-manager": MANAGER, "curl": CURL, "proxmox-backup-debug": DEBUG,
                       "runuser": 'shift 3; exec "$@"\n'}.items():
        (fakes / name).write_text("#!/bin/bash\n" + body)
        (fakes / name).chmod(0o755)
    for f in ("datastores", "tasks", "users", "acl"):
        (tmp_path / f).write_text("[]")
    conf = tmp_path / "config"
    conf.write_text(step(MID, "Settings", secrets=SECRETS).p("content"))
    text = script().read_text()
    for old, new in {"/etc/proxer-pbs/config": str(conf), "/mnt/datastore/": f"{store}/", "folders=65536": "folders=16",
                     "seq 0 65535": "seq 0 15", "$EUID -eq 0": "1 -eq 1",
                     "PATH=/usr/local/sbin:": f"PATH={fakes}:/usr/local/sbin:"}.items():
        assert old in text, old
        text = text.replace(old, new)
    (tmp_path / "script.sh").write_text(text)

    def call(*args):
        return subprocess.run(["bash", str(tmp_path / "script.sh"), *args], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, env={"PATH": os.environ["PATH"], "STATE": str(tmp_path)})

    call.dir, call.state = store / "backup", tmp_path
    call.calls = lambda: (tmp_path / "calls").read_text()
    return call


def test_settings_survive_every_character(server):
    s = step(MID, "Settings", secrets=SECRETS)
    assert s.p("mode") == "0600" and s.p("sensitive") is True
    out = subprocess.run(["bash", "-c", f'. {server.state}/config; echo "$MANAGE_PASSWORD|$STORAGE_PASSWORD"'],
                         capture_output=True, text=True).stdout
    assert out == f"{SECRETS['password']}|{SECRETS['storage_password']}\n"


def test_a_new_datastore_in_an_empty_folder(server):
    assert server("ready", "datastore").returncode != 0
    r = server("apply", "datastore")
    assert r.returncode == 0, r.stderr
    assert "--reuse-datastore" not in server.calls()
    assert server("ready", "datastore").returncode == 0


def test_a_folder_with_other_files_is_refused(server):
    (server.dir / "photo.jpg").write_text("x")
    r = server("apply", "datastore")
    assert r.returncode != 0 and "is not empty and holds no datastore" in r.stderr
    assert "datastore create" not in server.calls()


def test_the_datastore_of_an_earlier_server_is_taken_over(server):
    (server.dir / ".chunks" / "0003").mkdir(parents=True)
    (server.dir / ".chunks" / "0003" / "chunk").write_text("data")
    (server.dir / "vm").mkdir()
    r = server("apply", "datastore")
    assert r.returncode == 0, r.stderr
    assert "--reuse-datastore true" in server.calls()
    assert len(list((server.dir / ".chunks").iterdir())) == 16
    assert (server.dir / ".chunks" / "0003" / "chunk").read_text() == "data"


def test_not_ready_while_the_server_still_creates_it(server):
    (server.state / "datastores").write_text('[{"name": "backup"}]')
    (server.state / "tasks").write_text(json.dumps([{"worker_type": "create-datastore", "worker_id": "backup"}]))
    assert server("ready", "datastore").returncode != 0
    (server.state / "tasks").write_text(json.dumps([{"worker_type": "create-datastore", "worker_id": "backup",
                                                     "endtime": 1}]))
    assert server("ready", "datastore").returncode == 0


def test_accounts_their_rights_and_a_changed_password(server):
    assert server("ready", "users").returncode != 0
    r = server("apply", "users")
    assert r.returncode == 0, r.stderr
    acl = {(a["ugid"], a["roleid"], a["path"]) for a in json.loads((server.state / "acl").read_text())}
    # the account Proxmox uses cannot remove backups
    assert acl == {("proxer@pbs", "DatastoreAdmin", "/datastore/backup"), ("proxer@pbs", "Audit", "/system"),
                   ("pve@pbs", "DatastoreBackup", "/datastore/backup")}
    assert server("ready", "users").returncode == 0
    assert (server.state / "pw-proxer@pbs").read_text() == SECRETS["password"]
    (server.state / "pw-pve@pbs").write_text("changed by hand")
    assert server("ready", "users").returncode != 0
    assert server("apply", "users").returncode == 0
    assert (server.state / "pw-pve@pbs").read_text() == SECRETS["storage_password"]
    assert server.calls().count("user create") == 2


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="no shellcheck")
def test_script_shellcheck():
    r = subprocess.run(["shellcheck", str(script())], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
