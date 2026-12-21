"""remove-snap: the guard for installed snaps and the purge, run with bash against a scripted machine."""
import os
import subprocess

import pytest
from proxer.engine.modules import check_inputs
from proxer.models import Host

from helpers import hub_modules
from test_base_modules import ctx

MOD = "remove-snap"


def raw(name):
    return next(s for s in hub_modules()[MOD].steps if s["name"] == name)


@pytest.fixture
def machine(tmp_path):
    """Runs a shell line of the module with /var/lib/snapd in tmp_path and stand-ins for the commands."""
    snapd, bin_ = tmp_path / "snapd", tmp_path / "bin"
    (snapd / "snaps").mkdir(parents=True)
    (snapd / "snapshots").mkdir()
    bin_.mkdir()
    log = tmp_path / "log"
    log.touch()

    def tool(name, body):
        (bin_ / name).write_text(f"#!/bin/bash\n{body}\n")
        (bin_ / name).chmod(0o755)

    tool("snap", f'echo "snap $*" >> {log}; [ "$1" != remove ] || rm -f {snapd}/snaps/"$3"_*.snap')
    tool("systemctl", "exit 0")
    tool("apt-get", f'if [ "$1" = -s ]; then cat {tmp_path}/plan; else echo "apt-get $*" >> {log}; fi')
    (tmp_path / "plan").write_text("Purg snapd [2.78]\n")

    class Machine:
        plan = tmp_path / "plan"

        def add(self, *names):
            for n in names:
                (snapd / ("snapshots" if n.endswith(".zip") else "snaps") / n).touch()

        def sh(self, script, strict=True):
            # The engine runs `cmd` with these flags, `unless` without them.
            script = ("set -euo pipefail\n" if strict else "") + script
            assert "{{" not in script
            return subprocess.run(["bash", "-c", script.replace("/var/lib/snapd", str(snapd))], text=True,
                                  capture_output=True, env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"})

        def log(self):
            return [x for x in log.read_text().splitlines() if "snap wait" not in x]

    return Machine()


def test_loads_and_deletes_nothing_by_default():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and check_inputs(mod, {}) == []
    assert mod.inputs["remove_installed"].default is False
    assert mod.os == ["ubuntu"]


def test_the_guard_comes_first():
    names = [s["name"] for s in hub_modules()[MOD].steps]
    assert names == ["No snaps in use", "snapd removed", "snapd blocked in APT"]


def test_does_nothing_on_a_physical_host():
    _, c = ctx(MOD, vm=Host(name="metal", address="10.0.0.9"))
    assert c["vm"]["kind"] != "vm"
    assert all("vm.kind == 'vm'" in s["when"] for s in hub_modules()[MOD].steps)


@pytest.mark.parametrize("files", [[], ["snapd_28332.snap", "core22_3177.snap", "core_1.snap", "bare_5.snap"]])
def test_guard_passes_without_snaps_of_your_own(machine, files):
    machine.add(*files)
    assert machine.sh(raw("No snaps in use")["command"]["unless"], strict=False).returncode == 0


@pytest.mark.parametrize("name", ["lxd_41628.snap", "hello-world_29.snap", "mine_x1.snap", "core-app_3.snap",
                                  "3_nextcloud_1_4.zip"])
def test_guard_stops_and_names_the_snap(machine, name):
    machine.add("core22_3177.snap", name)
    step = raw("No snaps in use")["command"]
    assert machine.sh(step["unless"], strict=False).returncode == 1
    fix = machine.sh(step["cmd"])
    assert fix.returncode == 1 and name in fix.stderr and "core22" not in fix.stderr
    assert machine.log() == []


def test_purge_removes_applications_before_their_bases(machine):
    machine.add("core22_3177.snap", "lxd_41628.snap", "lxd_41700.snap", "snapd_28332.snap")
    r = machine.sh(raw("snapd removed")["command"]["cmd"])
    assert r.returncode == 0, r.stderr
    assert machine.log() == ["snap remove --purge lxd", "snap remove --purge core22",
                             "apt-get -y -q -o DPkg::Lock::Timeout=600 purge snapd"]


def test_purge_accepts_metapackages_but_no_other_package(machine):
    cmd = raw("snapd removed")["command"]["cmd"]
    machine.plan.write_text("Remv ubuntu-server-minimal [1]\nPurg snapd [2.78]\n")
    assert machine.sh(cmd).returncode == 0
    done = machine.log()
    machine.plan.write_text("Remv firefox [1:1snap1]\nPurg snapd [2.78]\n")
    r = machine.sh(cmd)
    assert r.returncode == 1 and "firefox" in r.stderr
    assert machine.log() == done


def test_purge_goes_on_when_a_snap_cannot_be_removed(machine):
    machine.add("lxd_41628.snap")
    (machine.plan.parent / "bin" / "snap").write_text("#!/bin/bash\nexit 1\n")
    r = machine.sh(raw("snapd removed")["command"]["cmd"])
    assert r.returncode == 0 and "snap remove lxd failed" in r.stdout
    assert machine.log() == ["apt-get -y -q -o DPkg::Lock::Timeout=600 purge snapd"]
