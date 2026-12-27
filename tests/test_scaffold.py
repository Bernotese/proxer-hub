"""`hub.py new`: what it writes validates and its test passes, what it refuses, and that no scaffold text is left."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import hub  # noqa: E402


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A small hub of its own: the modules an app set needs and what a module test imports."""
    for mid in ("docker", "compose-app"):
        shutil.copytree(ROOT / "modules" / mid, tmp_path / "modules" / mid)
    (tmp_path / "tests").mkdir()
    for name in ("helpers.py", "conftest.py"):
        shutil.copy(ROOT / "tests" / name, tmp_path / "tests" / name)
    monkeypatch.setattr(hub, "ROOT", tmp_path)
    return tmp_path


def test_a_new_module_validates_and_its_test_passes(root):
    from proxer import __version__

    written = hub.scaffold("uptime-kuma", category="Containers")
    assert [p.relative_to(root).as_posix() for p in written] == [
        "modules/uptime-kuma/module.yaml", "modules/uptime-kuma/README.md", "tests/test_uptime_kuma.py"]
    assert hub.validate() == {}
    mod = hub.load(root / "modules" / "uptime-kuma")
    assert (mod.name, mod.category, mod.version, mod.min_proxer) == ("Uptime kuma", "Containers", "1.0.0", __version__)
    assert mod.checks and mod.remove and mod.notes and all(spec.label for spec in mod.inputs.values())
    assert (root / "modules/uptime-kuma/README.md").read_text() == hub.readme(root / "modules" / "uptime-kuma")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_uptime_kuma.py"],
                       cwd=root, capture_output=True, text=True)
    assert r.returncode == 0 and "5 passed" in r.stdout, r.stdout + r.stderr


def test_name_and_description_are_taken_as_text(root):
    hub.scaffold("x.y", name="X: the 'y'", category="Containers", description="Does this:\n  and # that")
    mod = hub.load(root / "modules" / "x.y")
    assert mod.errors == [] and (mod.name, mod.description) == ("X: the 'y'", "Does this: and # that")
    assert (root / "tests" / "test_x_y.py").is_file()


def test_a_new_app_set_validates(root):
    written = hub.scaffold("notes", name="Notes", category="Containers", app_set=True)
    assert [p.name for p in written] == ["set.yaml", "compose.yaml", "README.md"]
    assert hub.validate() == {}
    assert not (root / "tests" / "test_notes.py").exists()  # tests/test_app_sets.py covers every app set
    assert "docker.io/traefik/whoami:v" in (root / "app-sets/notes/README.md").read_text()


@pytest.mark.parametrize("mid, kw, why", [
    ("Uptime", {}, "is no id"), ("-x", {}, "is no id"), ("x-", {}, "is no id"), ("a/b", {}, "is no id"),
    ("../x", {}, "is no id"), ("x" * 43, {}, "is no id"),
    ("docker", {}, "modules/docker exists already"),
    ("compose-app", {"app_set": False}, "modules/compose-app exists already"),
    ("fresh", {"category": "Nope"}, "--category must be one of: Containers"),
    ("fresh", {"category": ""}, "--category must be one of"),  # this small hub has no System to default to
    ("fresh", {"category": "", "app_set": True}, "--category must be one of"),
])
def test_what_is_refused(root, mid, kw, why):
    before = sorted(root.rglob("*"))
    with pytest.raises(SystemExit) as e:
        hub.scaffold(mid, **{"category": "Containers", **kw})
    assert why in str(e.value)
    assert sorted(root.rglob("*")) == before


def test_a_test_file_of_that_name_is_not_overwritten(root):
    (root / "tests" / "test_my_app.py").write_text("# mine\n")
    with pytest.raises(SystemExit, match="tests/test_my_app.py exists already"):
        hub.scaffold("my-app", category="Containers")
    assert not (root / "modules" / "my-app").exists()


def test_no_scaffold_text_is_left_in_the_hub():
    """A scaffold validates at once, so this is what keeps an unfinished one out."""
    files = [p for area in ("modules", "app-sets", "sets", "images") for p in (ROOT / area).rglob("*") if p.is_file()]
    files += [p for p in (ROOT / "tests").glob("test_*.py") if p.name != "test_scaffold.py"]
    left = [p.relative_to(ROOT).as_posix() for p in files if hub.MARK.encode() in p.read_bytes()]
    assert left == [], f"replace every {hub.MARK} in: {', '.join(left)}"
