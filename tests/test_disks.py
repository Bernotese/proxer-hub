"""The module `disks`: partitions, file systems and mounts of a machine's data disks."""
import subprocess
from pathlib import Path

from proxer.engine import NullReporter
from proxer.engine.modules import plan_lines, resolve_inputs, run_modules, vm_context
from proxer.engine.ssh import Result
from proxer.models import VM

from helpers import hub_modules
from test_base_modules import Guest, ctx

TWO = [{"size_gb": 100, "partitions": [{"mount": "/var/log", "size_gb": 20}, {"fs": "swap", "size_gb": 4},
                                       {"mount": "/data", "fs": "xfs", "options": "defaults,noatime"}]},
       {"size_gb": 20, "storage": "tank", "partitions": [{"mount": "/srv/backup", "size_gb": 20, "label": "backup"}]}]


def test_disks_module_does_nothing_without_data_disks():
    mod, c = ctx("disks")
    assert mod.errors == [] and mod.order == 0 and not mod.inputs
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [("disks", {})], hub_modules(), {},
                      NullReporter())
    assert not res.failed and res.results == []
    assert "proxer-disks" not in "\n".join(conn.scripts)
    # a disk without partitions is attached on Proxmox and left alone on the guest
    conn = Guest()
    raw = VM(name="web01", disks=[{"size_gb": 10}])
    res = run_modules(conn, vm_context(raw, "10.0.0.5"), [("disks", {})], hub_modules(), {}, NullReporter())
    assert res.results == [] and "proxer-disks" not in "\n".join(conn.scripts)


def test_disks_module_sets_up_every_partition_in_order():
    vm = VM(name="db01", disks=TWO)
    mod = hub_modules()["disks"]
    lines = plan_lines(mod, resolve_inputs(mod, {}, {}), vm_context(vm, None, {}, ["disks"]))
    assert lines and not any("!" in x for x in lines), lines

    class Fresh(Guest):
        """A guest with new, empty disks: every "is it there already" question of the helper says no."""
        def run(self, script, timeout=900):
            r = super().run(script, timeout)
            return Result(1, "", "") if "proxer-disks is-" in script and "os-release" not in script else r

    conn = Fresh()
    res = run_modules(conn, vm_context(vm, "10.0.0.5"), [("disks", {})], hub_modules(), {}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    joined = "\n".join(conn.scripts)
    dev = "/dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_drive-scsi1"
    order = [joined.index(x) for x in (
        f"proxer-disks is-table {dev}0", f"proxer-disks is-part {dev}0 1", f"proxer-disks is-part {dev}0 3",
        f"proxer-disks is-part {dev}1 1", f"proxer-disks is-fs {dev}0 1 ext4", f"proxer-disks is-fs {dev}0 2 swap",
        f"proxer-disks is-fs {dev}0 3 xfs", f"proxer-disks is-mounted {dev}0 1 ext4 /var/log defaults",
        f"proxer-disks is-mounted {dev}0 2 swap none sw",
        f"proxer-disks is-mounted {dev}0 3 xfs /data defaults,noatime")]
    assert order == sorted(order)
    for cmd in (f"proxer-disks part {dev}0 1 20 linux", f"proxer-disks part {dev}0 2 4 swap",
                f"proxer-disks part {dev}0 3 rest linux", f"proxer-disks part {dev}1 1 rest linux",
                f"proxer-disks mkfs {dev}1 1 ext4 backup", f"proxer-disks grow {dev}0 3"):
        assert cmd in joined, cmd
    assert "xfsprogs" in joined and "/usr/local/sbin/proxer-disks" in joined


def test_helper_script_is_valid_shell_and_never_formats_twice():
    script = Path(hub_modules()["disks"].path) / "files" / "proxer-disks.sh"
    assert subprocess.run(["bash", "-n", str(script)], capture_output=True).returncode == 0
    text = script.read_text()
    assert "set -Eeuo pipefail" in text or "set -euo pipefail" in text
    assert "wipefs -a" not in text and "mkfs" in text and "blkid" in text  # asks first, never wipes
