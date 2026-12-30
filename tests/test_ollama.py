"""ollama: versions, the service and the download of models. The helper runs here against stand-ins for the programs it
calls; Ollama itself was tried in a container."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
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

from helpers import ROOT, Guest, ctx, hub_modules, step

MOD = "ollama"
HELPER = ROOT / "modules/ollama/files/proxer-ollama"
INSTALL = "Ollama in the wanted version"


@pytest.fixture
def box(tmp_path):
    """The helper with its folder in tmp_path and stand-ins for curl, systemctl, systemd-run and journalctl."""
    base = tmp_path / "ollama"
    base.mkdir()
    script = tmp_path / "helper"
    script.write_text(HELPER.read_text().replace("/opt/ollama", str(base)))
    script.chmod(0o755)
    stubs = {
        "curl": 'case "$*" in *releases*) while [ "$1" != -o ]; do shift; done; cp "$STATE/archive" "$2" ;; esac',
        # active once: the download runs while the helper looks for the first time
        "systemctl": 'case "$*" in "is-active --quiet proxer-ollama-pull") [ -e "$STATE/busy" ] ;; esac',
        "systemd-run": 'while [ "${1#--}" != "$1" ]; do shift; done; echo "$*" >> "$STATE/started"; '
                       '"$@" > "$STATE/journal" || true',
        "journalctl": 'cat "$STATE/journal"',
        "sleep": "exit 0",
        "df": "echo x; echo 'x 1 1 '\"${FREE:-9000000}\"' x x'",
    }
    (tmp_path / "bin").mkdir()
    for name, body in stubs.items():
        (tmp_path / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (tmp_path / "bin" / name).chmod(0o755)

    def run(*args, **env):
        return subprocess.run([str(script), *map(str, args)], capture_output=True, text=True,
                              env={**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
                                   "STATE": str(tmp_path), **env})

    def release(version):
        """An archive as Ollama publishes it; the program knows the models in the file "models"."""
        src = tmp_path / f"src-{version}"
        (src / "bin").mkdir(parents=True)
        (src / "bin/ollama").write_text(
            '#!/bin/bash\ncase "$1" in\n  show) grep -qx "$2" "$STATE/models" 2>/dev/null ;;\n'
            '  pull) case "$2" in bad*) echo "pulling"; echo "Error: file does not exist" >&2; exit 1 ;; esac; '
            'echo "$2" >> "$STATE/models" ;;\nesac\n')
        (src / "bin/ollama").chmod(0o755)
        subprocess.run(["tar", "--zstd", "-cf", tmp_path / "archive", "-C", src, "bin"], check=True)
        return hashlib.sha256((tmp_path / "archive").read_bytes()).hexdigest()

    run.base, run.state, run.release = base, tmp_path, release
    return run


needs_zstd = pytest.mark.skipif(not shutil.which("zstd"), reason="zstd is missing")


# --- module ------------------------------------------------------------------------------------------
def test_lints_and_previews():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and mod.notes and mod.checks and check_inputs(mod, {}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {}, {}), vm_context(VM(name="web01"), None, {}, [MOD]))
    assert lines and not any("!" in x for x in lines), lines


def test_runs_on_the_scripted_guest():
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, {"models": ["qwen3:8b"]})], hub_modules(),
                      {}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]


def test_the_network_only_on_request():
    unit = step(MOD, "Service").p("content")
    assert "OLLAMA_HOST=127.0.0.1:11434\n" in unit and "OLLAMA_NO_CLOUD=1" in unit and "User=ollama" in unit
    assert "OLLAMA_CONTEXT_LENGTH=64000 " in unit
    assert "OLLAMA_HOST=0.0.0.0:11500\n" in step(MOD, "Service", {"network": True, "port": 11500}).p("content")


@pytest.mark.parametrize("given", [{"models": ["qwen3; reboot"]}, {"models": ["-v"]}, {"port": 80}, {"version": "v1"},
                                   {"keep_alive": "long"}, {"sha256": "abc"}])
def test_bad_values_are_refused(given):
    assert check_inputs(hub_modules()[MOD], given)


@pytest.mark.parametrize("model", ["qwen3:8b", "smollm2:135m", "hf.co/bartowski/Llama-3.2-1B-Instruct-GGUF:Q4_K_M"])
def test_names_of_models(model):
    assert check_inputs(hub_modules()[MOD], {"models": [model]}) == []


def test_version_of_the_module_and_a_newer_one():
    own = step(MOD, INSTALL).p("cmd").split()
    text = (ROOT / "modules/ollama/module.yaml").read_text()
    pinned = own[2]
    assert set(re.findall(r"\] else '([0-9.]+)'", text)) == {pinned} and f"Empty = {pinned}," in text
    assert set(re.findall(r"> (\[[0-9, ]+\])", text)) == {str([int(x) for x in pinned.split(".")])}
    assert own[3] == "amd64" and len(own[4]) == 64
    newer = step(MOD, INSTALL, {"version": "1.0.0", "sha256": "A" * 64}).p("cmd").split()
    assert newer[2:] == ["1.0.0", "amd64", "a" * 64]
    assert step(MOD, INSTALL, {"version": "0.40.9", "sha256": "a" * 64}).p("cmd").split() == own


def test_arm64_gets_its_own_program():
    mod, c = ctx(MOD)
    raw = next(s for s in mod.steps if s.get("name") == INSTALL)
    c = {**c, "facts": {**c["facts"], "arch": "arm64"}}
    arm = build_step(raw, make_env(Path(mod.path)), c, Path(mod.path)).p("cmd").split()
    assert arm[3] == "arm64" and len(arm[4]) == 64 and arm[4] != step(MOD, INSTALL).p("cmd").split()[4]


def test_removal_keeps_the_models():
    steps = [{k: v for k, v in s.items() if k != "name"} for s in hub_modules()[MOD].remove]
    assert "/var/lib/ollama" not in str(steps)


# --- helper ------------------------------------------------------------------------------------------
@needs_zstd
def test_install_and_update(box):
    assert box("installed", "1.0.0").returncode
    done = box("install", "1.0.0", "amd64", box.release("1.0.0"))
    assert done.returncode == 0, done.stderr
    assert box("installed", "1.0.0").returncode == 0 and box("installed", "1.0.1").returncode
    assert box("install", "1.0.1", "amd64", box.release("1.0.1")).returncode == 0
    assert sorted(p.name for p in box.base.iterdir()) == ["1.0.1", "current"]


@needs_zstd
def test_a_wrong_download_changes_nothing(box):
    box("install", "1.0.0", "amd64", box.release("1.0.0"))
    box.release("1.0.1")
    bad = box("install", "1.0.1", "amd64", "0" * 64)
    assert bad.returncode == 1 and "checksum" in bad.stderr
    assert box("installed", "1.0.0").returncode == 0
    assert sorted(p.name for p in box.base.iterdir()) == ["1.0.0", "current"]


def test_too_little_space_and_odd_versions(box):
    full = box("install", "1.0.0", "amd64", "0" * 64, FREE="2097152")
    assert full.returncode == 1 and "2 GB are free" in full.stderr
    assert "is no version" in box("install", "../x", "amd64", "0" * 64).stderr


@needs_zstd
def test_models(box):
    box("install", "1.0.0", "amd64", box.release("1.0.0"))
    assert box("has", 11434, "a", "b:1").returncode
    assert box("pull", 11434, "a", "b:1").returncode == 0 and box("has", 11434, "a", "b:1").returncode == 0
    # only what is missing is asked for, and the reason is said
    bad = box("pull", 11434, "a", "bad:7")
    assert bad.returncode == 1 and "Not downloaded: bad:7. bad:7: Error: file does not exist" in bad.stderr
    assert (box.state / "started").read_text().splitlines()[-1].endswith("fetch bad:7")


@needs_zstd
def test_a_long_download_goes_on_in_the_background(box):
    box("install", "1.0.0", "amd64", box.release("1.0.0"))
    (box.state / "busy").touch()
    slow = box("pull", 11434, "big:70b", PROXER_OLLAMA_WAIT="4")
    assert slow.returncode == 1 and "Still downloading: big:70b" in slow.stderr
    assert not (box.state / "started").exists()  # one download at a time


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="shellcheck is missing")
def test_shellcheck():
    done = subprocess.run(["shellcheck", str(HELPER)], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
