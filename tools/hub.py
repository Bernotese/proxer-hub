#!/usr/bin/env python3
"""Checks the hub and builds what Proxer downloads from it.

    python tools/hub.py validate               every module, image, set and app set is well formed
    python tools/hub.py check --site SITE      no published version was changed, no version went down
    python tools/hub.py build --site SITE      archives of new versions, index.json and the website into SITE
    python tools/hub.py readme [ID ...]        (re)write the README.md of modules and app sets from their YAML
    python tools/hub.py new ID                 a new module to start from: module.yaml, README.md and a test
                                               (--app-set: an app set instead; --name, --category, --description)

SITE is a checkout of the branch the hub is published from (gh-pages). Versions already in it are never
rebuilt or removed, so an archive keeps its URL and checksum for good.

Needs Proxer installed (pip install "proxer @ git+https://github.com/Bernotese/proxer@main"): everything
is validated with the code that later runs it.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

import website
import yaml

ROOT = Path(__file__).resolve().parent.parent
INDEX_FORMAT = 1
ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
ALLOWED_TOP = {"module.yaml", "README.md", "templates", "files"}
MAX_FILE = 1024 * 1024  # one file of a module
APP_SET_META = ("name", "description", "category", "icon", "homepage", "min_proxer")
MODULE_META = ("name", "description", "category", "icon", "homepage", "os", "requires", "conflicts", "min_proxer")


def vt(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def module_dirs() -> list[Path]:
    return sorted(d for d in (ROOT / "modules").iterdir() if d.is_dir())


def app_set_dirs() -> list[Path]:
    root = ROOT / "app-sets"
    return sorted(d for d in root.iterdir() if d.is_dir()) if root.is_dir() else []


def module_files(folder: Path) -> list[Path]:
    """Every file of a module, sorted, without editor leftovers."""
    files = [p for p in folder.rglob("*") if p.is_file() and not any(
        part.startswith(".") or part == "__pycache__" for part in p.relative_to(folder).parts)]
    return sorted(files, key=lambda p: p.relative_to(folder).as_posix())


def tree_hash(folder: Path) -> str:
    """One checksum over names and contents of a module's files (the tree hash of Proxer's hub.lock.yaml)."""
    h = hashlib.sha256()
    for p in module_files(folder):
        h.update(f"{p.relative_to(folder).as_posix()}\0".encode())
        h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def build_archive(folder: Path) -> bytes:
    """<id>/... as tar.gz. The same files give the same bytes: sorted, no times, no owners."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for p in module_files(folder):
            info = tarfile.TarInfo(f"{folder.name}/{p.relative_to(folder).as_posix()}")
            data = p.read_bytes()
            info.size = len(data)
            info.mode = 0o755 if p.stat().st_mode & 0o111 else 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as gz:
        gz.write(raw.getvalue())
    return out.getvalue()


# --- validate ---------------------------------------------------------------------------------------
def load(folder: Path):
    from proxer.engine.modules import load_module

    return load_module(folder, "workspace")


def validate_module(folder: Path) -> list[str]:
    errors: list[str] = []
    mid = folder.name
    if not ID_RE.match(mid):
        errors.append("the folder name must be lowercase letters, digits and dashes")
    if not (folder / "module.yaml").is_file():
        return [*errors, "module.yaml is missing"]
    for p in folder.iterdir():
        if p.name not in ALLOWED_TOP and not p.name.startswith("."):
            errors.append(f"{p.name}: only {', '.join(sorted(ALLOWED_TOP))} belong in a module")
    for p in module_files(folder):
        if p.is_symlink():
            errors.append(f"{p.relative_to(folder)}: links are not allowed")
        elif p.stat().st_size > MAX_FILE:
            errors.append(f"{p.relative_to(folder)}: larger than {MAX_FILE // 1024} KiB")
    if not (folder / "README.md").is_file():
        errors.append(f"README.md is missing (python tools/hub.py readme {mid})")
    mod = load(folder)
    errors.extend(mod.errors)
    if mod.errors:
        return errors
    if not isinstance(mod.version, str) or not SEMVER_RE.match(mod.version):
        errors.append("version must be MAJOR.MINOR.PATCH, for example 1.0.0")
    if not mod.min_proxer:
        errors.append("min_proxer is missing: the oldest Proxer version the module was tested with")
    if not mod.description:
        errors.append("description is missing")
    if mod.category == "Other" and "category" not in (yaml.safe_load((folder / "module.yaml").read_text()) or {}):
        errors.append("category is missing")
    for key, spec in mod.inputs.items():
        if not spec.label:
            errors.append(f"input '{key}' has no label")
    return errors


def load_image(path: Path) -> tuple[dict, list[str]]:
    from proxer.models import Image

    errors: list[str] = []
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as e:
        return {}, [str(e)]
    if not isinstance(data, dict):
        return {}, ["must be a mapping"]
    version, min_proxer = str(data.pop("version", "")), str(data.pop("min_proxer", ""))
    if not SEMVER_RE.match(version):
        errors.append("version must be MAJOR.MINOR.PATCH, for example 1.0.0")
    if min_proxer and not SEMVER_RE.match(min_proxer):
        errors.append("min_proxer must be a Proxer version like 0.13.0")
    if data.get("id") != path.stem:
        errors.append(f"id must match the file name '{path.stem}'")
    try:
        image = Image(**data)
    except (ValueError, TypeError) as e:  # pydantic's message names the field
        return {}, [*errors, str(e)]
    if not image.url.startswith("https://"):
        errors.append("url must be https")
    if not (image.checksum_url or image.checksum):
        errors.append("set checksum_url or checksum")
    for key in ("node", "storage", "schedule"):
        if data.get(key):
            errors.append(f"{key} belongs to an installation, not to the hub")
    entry = {"version": version, "min_proxer": min_proxer, "name": image.name, "description": image.description,
             "os": image.os, "image": {k: v for k, v in data.items()}}
    return entry, errors


def load_set(path: Path, modules: set[str], images: set[str]) -> tuple[dict, list[str]]:
    errors: list[str] = []
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as e:
        return {}, [str(e)]
    if not isinstance(data, dict):
        return {}, ["must be a mapping"]
    if data.get("id") != path.stem:
        errors.append(f"id must match the file name '{path.stem}'")
    unknown = sorted(set(data) - {"id", "name", "description", "modules", "images"})
    if unknown:
        errors.append(f"unknown keys {', '.join(unknown)}")
    if not data.get("name") or not data.get("description"):
        errors.append("name and description are needed")
    mods, imgs = data.get("modules") or [], data.get("images") or []
    if not isinstance(mods, list) or not isinstance(imgs, list) or not (mods or imgs):
        errors.append("modules and images are lists; one of them must not be empty")
        mods, imgs = [], []
    errors.extend(f"module '{m}' is not in the hub" for m in mods if m not in modules)
    errors.extend(f"image '{i}' is not in the hub" for i in imgs if i not in images)
    return ({"name": data.get("name", ""), "description": data.get("description", ""), "modules": mods,
             "images": imgs}, errors)


def load_app_set(folder: Path, dest: Path):
    """The app set as it loads in a workspace, where it is in app-sets/<id>/<version>/."""
    from proxer.engine.appsets import load_set as load_from_workspace

    data = yaml.safe_load((folder / "set.yaml").read_text())
    version = str(data.get("version")) if isinstance(data, dict) else ""
    target = dest / folder.name / (version if SEMVER_RE.match(version) else "0.0.0")
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(folder, target)
    return load_from_workspace(target)


def database_choices(spec) -> list[str | None]:
    return list(spec.needs.database.options) if spec.needs.database else [None]


def validate_app_set(folder: Path, dest: Path, modules: dict) -> list[str]:
    """It loads, gives modules with every choice of its database, and the hub has these modules and inputs."""
    from proxer.engine.appsets import AppSetError, compose_services, example
    from proxer.engine.modules import check_inputs

    errors: list[str] = []
    for p in folder.iterdir():
        if not p.is_file() or p.is_symlink():
            errors.append(f"{p.name}: an app set holds plain files side by side")
    for name in ("set.yaml", "README.md"):
        if not (folder / name).is_file():
            errors.append(f"{name} is missing" + ("" if name == "set.yaml" else
                                                  f" (python tools/hub.py readme {folder.name})"))
    if not (folder / "set.yaml").is_file():
        return errors
    try:
        found = load_app_set(folder, dest)
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as e:
        return [*errors, f"set.yaml: {e}"]
    errors += found.errors
    if found.spec is None or found.errors:
        return errors
    spec = found.spec
    data = yaml.safe_load((folder / "set.yaml").read_text())
    errors += [f"{key} is missing" for key in ("description", "category", "min_proxer") if not data.get(key)]
    errors += [f"question '{key}' has no label" for key, q in spec.ask.items() if not q.label]
    for m in spec.modules:  # `when` is new: a Proxer before it does not load the app
        if getattr(m, "when", True) is not True and not m.shared and m.id in modules and not modules[m.id].remove:
            errors.append(f"module '{m.id}' can be switched off (`when`), so it needs `remove` steps")
    for use in database_choices(spec):
        where = f" (database: {use})" if use else ""
        try:
            derived = example(spec, Path(found.path), use)
        except AppSetError as e:
            errors.append(f"{e}{where}")
            continue
        for placed in [*derived.shared, *derived.own]:
            mod = modules.get(placed.module.id)
            if mod is None:
                errors.append(f"module '{placed.module.id}' is not in the hub{where}")
                continue
            errors += [f"module '{mod.id}' has no input '{k}'{where}" for k in placed.module.inputs
                       if k not in mod.inputs]
            errors += [f"{e}{where}" for e in check_inputs(mod, placed.module.inputs)]
        for value in (v for m in derived.modules for v in m.inputs.values()):
            if isinstance(value, str) and "services:" in value:
                try:
                    yaml.safe_load(value)
                except yaml.YAMLError as e:
                    errors.append(f"the compose file is not valid YAML{where}: {' '.join(str(e).split())}")
        errors += [f"service '{s['service']}': no fixed image version ({s['image']}){where}"
                   for s in compose_services(derived.modules) if "no fixed image version" in s["risks"]]
    return list(dict.fromkeys(errors))


def app_set_meta(found) -> dict:
    """What the index says about a version, so the hub can be browsed without the archives."""
    from proxer.engine.appsets import compose_services, example

    spec = found.spec
    derived = example(spec, Path(found.path))
    db = spec.needs.database
    return {**{k: getattr(spec, k) for k in APP_SET_META},
            "modules": list(dict.fromkeys(p.module.id for p in [*derived.shared, *derived.own])),
            "images": list(dict.fromkeys(s["image"] for s in compose_services(derived.modules))),
            "machine": spec.machine.model_dump() if spec.machine else None,
            "database": db.model_dump(mode="json", exclude_defaults=True) if db else None}


def validate() -> dict[str, list[str]]:
    problems: dict[str, list[str]] = {}
    ids = {d.name for d in module_dirs()}
    for d in module_dirs():
        errors = validate_module(d)
        if not errors:
            mod = load(d)
            errors.extend(f"requires '{r}', which is not in the hub" for r in mod.requires if r not in ids)
            errors.extend(f"conflicts with '{r}', which is not in the hub" for r in mod.conflicts if r not in ids)
        if errors:
            problems[f"modules/{d.name}"] = errors
    images = sorted((ROOT / "images").glob("*.yaml"))
    for p in images:
        _, errors = load_image(p)
        if errors:
            problems[f"images/{p.name}"] = errors
    for p in sorted((ROOT / "sets").glob("*.yaml")):
        _, errors = load_set(p, ids, {i.stem for i in images})
        if errors:
            problems[f"sets/{p.name}"] = errors
    loaded = {d.name: load(d) for d in module_dirs()}
    with tempfile.TemporaryDirectory() as tmp:
        for d in app_set_dirs():
            if errors := validate_app_set(d, Path(tmp), loaded):
                problems[f"app-sets/{d.name}"] = errors
    return problems


# --- published versions -----------------------------------------------------------------------------
def published(site: Path, mid: str, area: str = "modules") -> dict[str, dict]:
    """version -> what was published for it (site/<area>/<id>/<version>.json)."""
    out = {}
    for p in sorted((site / area / mid).glob("*.json")):
        meta = json.loads(p.read_text())
        out[meta["version"]] = meta
    return out


def check(site: Path) -> list[str]:
    """What changed needs a higher version; the version never goes down."""
    errors = []
    for area, meta, d in [*(("modules", "module.yaml", d) for d in module_dirs()),
                          *(("app-sets", "set.yaml", d) for d in app_set_dirs())]:
        try:
            version = (yaml.safe_load((d / meta).read_text()) or {}).get("version")
        except (yaml.YAMLError, OSError, UnicodeDecodeError, AttributeError):
            continue  # validate reports these
        if not isinstance(version, str) or not SEMVER_RE.match(version):
            continue
        have = published(site, d.name, area)
        if not have:
            continue
        newest = max(have, key=vt)
        if version in have:
            if have[version]["tree"] != tree_hash(d):
                errors.append(f"{area}/{d.name}: changed, but version {version} is already published. "
                              f"Raise the version in {meta} (newest published: {newest})")
        elif vt(version) < vt(newest):
            errors.append(f"{area}/{d.name}: version {version} is lower than the published {newest}")
    index = site / "index.json"
    old_images = json.loads(index.read_text()).get("images", {}) if index.is_file() else {}
    for p in sorted((ROOT / "images").glob("*.yaml")):
        entry, errs = load_image(p)
        old = old_images.get(p.stem)
        if errs or not old:
            continue
        if entry["version"] == old["version"] and entry != old:
            errors.append(f"images/{p.name}: changed, but version {entry['version']} is already published. "
                          "Raise the version")
        elif vt(entry["version"]) < vt(old["version"]):
            errors.append(f"images/{p.name}: version {entry['version']} is lower than the published {old['version']}")
    return errors


def publish(site: Path, area: str, folder: Path, version: str, meta: dict) -> tuple[dict, bool]:
    """Writes the archive of a version that is not published yet. (what the index says about it, is it new)"""
    target = site / area / folder.name
    target.mkdir(parents=True, exist_ok=True)
    meta_file = target / f"{version}.json"
    new = not meta_file.exists()
    if new:
        data = build_archive(folder)
        archive = target / f"{folder.name}-{version}.tar.gz"
        archive.write_bytes(data)
        meta_file.write_text(json.dumps({
            "version": version, **meta, "archive": archive.relative_to(site).as_posix(),
            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "tree": tree_hash(folder),
        }, indent=2, sort_keys=True) + "\n")
    versions = sorted(published(site, folder.name, area).values(), key=lambda m: vt(m["version"]), reverse=True)
    return {"latest": versions[0]["version"],
            "versions": [{k: v for k, v in m.items() if k != "tree"} for m in versions]}, new


def build(site: Path) -> list[str]:
    """Writes archives and metadata of versions that are not published yet, then index.json and the website."""
    new = []
    modules: dict[str, dict] = {}
    loaded = {}
    for d in module_dirs():
        mod = loaded[d.name] = load(d)
        modules[d.name], fresh = publish(site, "modules", d, mod.version, {k: getattr(mod, k) for k in MODULE_META})
        if fresh:
            new.append(f"{d.name} {mod.version}")
    image_files = sorted((ROOT / "images").glob("*.yaml"))
    images = {p.stem: load_image(p)[0] for p in image_files}
    sets = {p.stem: load_set(p, set(modules), set(images))[0] for p in sorted((ROOT / "sets").glob("*.yaml"))}
    with tempfile.TemporaryDirectory() as tmp:
        found = {d.name: load_app_set(d, Path(tmp)) for d in app_set_dirs()}
        app_sets = {}
        for d in app_set_dirs():
            app_sets[d.name], fresh = publish(site, "app-sets", d, found[d.name].version, app_set_meta(found[d.name]))
            if fresh:
                new.append(f"app set {d.name} {found[d.name].version}")
        index = {"format": INDEX_FORMAT, "name": "Proxer Hub", "homepage": "https://github.com/Bernotese/proxer-hub",
                 "modules": modules, "images": images, "sets": sets, "app_sets": app_sets}
        (site / "index.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        (site / ".nojekyll").touch()
        website.write(site, index, loaded, found)
    return new


# --- README of a module or app set -----------------------------------------------------------------------------
def readme(folder: Path) -> str:
    from proxer.engine.modules import describe_step

    mod = load(folder)
    if mod.errors:
        raise SystemExit(f"modules/{folder.name}: {'; '.join(mod.errors)}")
    out = [f"# {mod.name}", "", mod.description, ""]
    if mod.notes.strip():
        out += [mod.notes.strip(), ""]
    facts = [("Category", mod.category), ("Runs on", ", ".join(mod.os)),
             ("Needs", ", ".join(f"[{r}](../{r})" for r in mod.requires)),
             ("Not together with", ", ".join(f"[{r}](../{r})" for r in mod.conflicts)),
             ("Several on one machine", f"yes, told apart by `{mod.instances}`" if mod.instances else ""),
             ("Ports", ", ".join(f"{p.port}/{p.proto}" + (f" ({p.label})" if p.label else "") for p in mod.ports)),
             ("More", mod.homepage)]
    out += [f"- **{k}:** {v}" for k, v in facts if v] + [""]
    if mod.inputs:
        out += ["## Inputs", "", "| Input | Key | Type | Default | Notes |", "|---|---|---|---|---|"]
        out += [input_row(key, spec) for key, spec in mod.inputs.items()] + [""]
    out += ["## What it does on the machine", ""]
    out += [f"{i}. {describe_step(s)}" for i, s in enumerate(mod.steps, 1)]
    if mod.checks:
        out += ["", "## What must answer afterwards", "",
                "Proxer checks this on the machine after every run and then every few minutes:", ""]
        out += [f"- {website.check_title(c)}" for c in mod.checks]
    if mod.remove:
        out += ["", "## Removal", "", "What a run does to take it off a machine:", ""]
        out += [f"{i}. {describe_step(s)}" for i, s in enumerate(mod.remove, 1)]
    return "\n".join(out) + "\n"


def app_set_readme(folder: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        found = load_app_set(folder, Path(tmp))
        if found.errors or found.spec is None:
            raise SystemExit(f"app-sets/{folder.name}: {'; '.join(found.errors)}")
        spec, meta = found.spec, app_set_meta(found)
    out = [f"# {spec.name}", "", spec.description, ""]
    if spec.notes.strip():
        out += [spec.notes.strip(), ""]
    m = spec.machine
    facts = [("Category", spec.category), ("Modules", ", ".join(f"[{i}](../../modules/{i})" for i in meta["modules"])),
             ("Containers", ", ".join(f"`{i}`" for i in meta["images"])),
             ("Database", f"{website.database_engines(meta['database'])}: "
              + ", or ".join(website.DATABASE_USES[o].lower() for o in meta["database"]["options"])
              if meta["database"] else ""),
             ("Machine", f"{m.cores} cores, {m.memory_mb // 1024} GB of memory, {m.root_gb} GB disk" if m else ""),
             ("More", spec.homepage)]
    out += [f"- **{k}:** {v}" for k, v in facts if v] + [""]
    if spec.ask:
        out += ["## Questions", "", "| Question | Key | Type | Default | Notes |", "|---|---|---|---|---|"]
        out += [input_row(key, q) for key, q in spec.ask.items()] + [""]
    return "\n".join(out).rstrip() + "\n"


def input_row(key: str, spec) -> str:
    default = "" if spec.default in (None, "", []) else f"`{json.dumps(spec.default)}`".replace("|", "\\|")
    kind = spec.type + (f": {', '.join(spec.options)}" if spec.options else "")
    notes = " ".join(x for x in (spec.help.replace("|", "\\|").replace("\n", " "),
                                 "Required." if spec.required else "") if x)
    return f"| {spec.label or key} | `{key}` | {kind} | {default} | {notes} |"


# --- a new module or app set to start from --------------------------------------------------------------------
MARK = "TODO"  # stands wherever a scaffold still has to be written; tests/test_scaffold.py refuses it in the hub

NEW_MODULE = """\
id: @ID@
name: @NAME@
description: @DESCRIPTION@
notes: |
  TODO: what the module sets up and what a person should know before using it: files it writes, a service a
  change restarts, anything on the network.

  Removing it keeps /var/lib/@ID@. TODO: say what stays on the machine, above all the user's data.
category: @CATEGORY@
icon: box
version: 1.0.0
min_proxer: @PROXER@
inputs:
  greeting: {type: string, default: hello, label: Greeting, help: "TODO: an example, replace it with the real inputs"}
steps:
  # TODO: the real steps. Packages first, then files and templates, then services (docs/modules.md of Proxer).
  - name: Settings
    file: {dest: /etc/@ID@.conf, content: "greeting={{ inputs.greeting }}\\n"}
  # a command needs a guard (creates, unless or onlyif) that only looks, and `| quote` for every value
  - name: Greeting stored
    command:
      cmd: mkdir -p /var/lib/@ID@ && printf '%s\\n' {{ inputs.greeting | quote }} > /var/lib/@ID@/greeting
      unless: test "$(cat /var/lib/@ID@/greeting 2>/dev/null)" = {{ inputs.greeting | quote }}
checks:
  # TODO: what must answer afterwards: prefer http, tcp or service to a command
  - name: Settings are in place
    command: test -s /etc/@ID@.conf || { echo "/etc/@ID@.conf is missing or empty"; exit 1; }
remove:
  - name: Settings removed
    file: {dest: /etc/@ID@.conf, state: absent}
"""

NEW_TEST = '''\
"""@ID@: TODO say what these tests prove."""
import subprocess

from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.engine.ssh import LocalConnection
from proxer.engine.steps import Command
from proxer.models import VM

from helpers import Guest, hub_modules, step

MOD = "@ID@"
EVIL = "it's; touch /tmp/x"


def test_lints_and_previews():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and mod.notes and mod.checks
    assert check_inputs(mod, {}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {}, {}), vm_context(VM(name="web01"), None, {}, [MOD]))
    assert lines and not any("!" in x for x in lines), lines


def test_runs_on_the_scripted_guest():
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, {"greeting": "good morning"})],
                      hub_modules(), {}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    assert "/etc/@ID@.conf" in "\\n".join(conn.scripts) and "greeting=good morning\\n" in conn.files()


def test_shell_lines_are_valid_with_any_value():
    s = step(MOD, "Greeting stored", {"greeting": EVIL})
    for line in (s.p("cmd"), s.p("unless")):
        r = subprocess.run(["bash", "-n"], input=line, capture_output=True, text=True)
        assert r.returncode == 0 and not r.stderr, r.stderr


def test_a_second_run_changes_nothing(tmp_path):
    """The step for real, with its folder in tmp_path: it differs, is fixed, and then matches."""
    s = step(MOD, "Greeting stored", {"greeting": EVIL})
    here = Command({k: v.replace("/var/lib/@ID@", str(tmp_path)) for k, v in s.params.items()})
    assert here.check(LocalConnection())
    here.fix(LocalConnection())
    assert (tmp_path / "greeting").read_text() == EVIL + "\\n"
    assert here.check(LocalConnection()) is None


def test_removal_keeps_the_data():
    mod = hub_modules()[MOD]
    assert mod.remove and "/var/lib/@ID@" not in str(mod.remove)
'''

NEW_APP_SET = """\
id: @ID@
name: @NAME@
version: 1.0.0
min_proxer: @PROXER@
description: @DESCRIPTION@
category: @CATEGORY@
icon: box
notes: |
  TODO: who becomes the administrator and where the password is, what a backup has to contain, and what stays
  after removing the app.
machine: {cores: 1, memory_mb: 1024, root_gb: 16}
ask:
  port: {type: int, default: 8080, min: 1, max: 65535, label: Port}
publish: {port: "{{ values.port }}"}
secrets:
  app_secret: {length: 32}
modules:
  - {id: docker, shared: true}
  - id: compose-app
    inputs:
      compose: {template: compose.yaml}
      env: |
        APP_SECRET={{ secrets.app_secret }}
      check_url: "http://127.0.0.1:{{ values.port }}/"
"""

NEW_COMPOSE = """\
# TODO: the containers of the app, every image with a fixed version (docs/app-sets.md of Proxer)
services:
  app:
    image: docker.io/traefik/whoami:v1.11.0
    restart: unless-stopped
    ports: ["{{ values.port }}:80"]
    volumes:
      - data:/data
    environment:
      # a generated secret reaches a container through .env, never through this file
      WHOAMI_NAME: ${APP_SECRET}

volumes:
  data:
"""


def categories() -> list[str]:
    """The categories the hub has so far."""
    found = set()
    for d, meta in [*((d, "module.yaml") for d in module_dirs()), *((d, "set.yaml") for d in app_set_dirs())]:
        try:
            data = yaml.safe_load((d / meta).read_text())
        except (yaml.YAMLError, OSError, UnicodeDecodeError):
            continue  # validate reports these
        if isinstance(data, dict) and isinstance(data.get("category"), str):
            found.add(data["category"])
    return sorted(found)


def _scalar(text: str) -> str:
    """One line as a YAML value, quoted where YAML needs it."""
    out = yaml.safe_dump(" ".join(text.split()), width=10 ** 6, allow_unicode=True).strip()
    return out.removesuffix("...").strip()


def scaffold(mid: str, name: str = "", category: str = "", description: str = "", app_set: bool = False) -> list[Path]:
    """Writes a module (or an app set) to start from, which validates as it is. The files it wrote."""
    from proxer import __version__
    from proxer.models import ID_RE as PROXER_ID

    what = "app set" if app_set else "module"
    if not ID_RE.match(mid) or not PROXER_ID.match(mid):
        raise SystemExit(f"'{mid}' is no id: lowercase letters, digits, dashes and dots, at most 42 characters, "
                         "a letter or digit at both ends")
    known = categories()
    category = category or ("System" if not app_set and "System" in known else "")
    if category not in known:
        raise SystemExit(f"--category must be one of: {', '.join(known)}. A new category is written into the file "
                         "by hand, with the reason in the pull request")
    folder = ROOT / ("app-sets" if app_set else "modules") / mid
    test = ROOT / "tests" / f"test_{re.sub(r'[^a-z0-9]', '_', mid)}.py"
    for path in (folder, *(() if app_set else (test,))):
        if path.exists():
            raise SystemExit(f"{path.relative_to(ROOT)} exists already")
    values = {"@ID@": mid, "@NAME@": _scalar(name or mid.replace("-", " ").capitalize()),
              "@CATEGORY@": _scalar(category), "@PROXER@": __version__, "@DESCRIPTION@": _scalar(
                  description or f"{MARK}: one sentence that says what this {what} brings to a machine.")}

    def fill(text: str) -> str:
        for key, value in values.items():
            text = text.replace(key, value)
        return text

    folder.mkdir(parents=True)
    if app_set:
        (folder / "set.yaml").write_text(fill(NEW_APP_SET))
        (folder / "compose.yaml").write_text(NEW_COMPOSE)
        (folder / "README.md").write_text(app_set_readme(folder))
        return [folder / "set.yaml", folder / "compose.yaml", folder / "README.md"]
    (folder / "module.yaml").write_text(fill(NEW_MODULE))
    (folder / "README.md").write_text(readme(folder))
    test.write_text(fill(NEW_TEST))
    return [folder / "module.yaml", folder / "README.md", test]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    for name in ("check", "build"):
        sub.add_parser(name).add_argument("--site", type=Path, required=True)
    sub.add_parser("readme").add_argument("ids", nargs="*")
    start = sub.add_parser("new", help="a new module (or app set) to start from")
    start.add_argument("id")
    start.add_argument("--app-set", action="store_true", help="an app set instead of a module")
    start.add_argument("--name", default="", help="what the UI calls it (default: from the id)")
    start.add_argument("--category", default="", help="one of the hub's categories (module default: System)")
    start.add_argument("--description", default="", help="one sentence; left out, a TODO stands there")
    args = ap.parse_args()
    if args.cmd == "new":
        for path in scaffold(args.id, args.name, args.category, args.description, args.app_set):
            print(path.relative_to(ROOT))
        print(f"Replace every {MARK} in these files (the tests refuse one that is left), then: "
              f"python tools/hub.py readme {args.id}")
        return 0
    if args.cmd == "validate":
        problems = validate()
        for where, errors in problems.items():
            for e in errors:
                print(f"{where}: {e}")
        print(f"{len(module_dirs())} modules, {len(list((ROOT / 'images').glob('*.yaml')))} images, "
              f"{len(list((ROOT / 'sets').glob('*.yaml')))} sets, {len(app_set_dirs())} app sets: "
              + ("ok" if not problems else f"{sum(map(len, problems.values()))} problems"))
        return 1 if problems else 0
    if args.cmd == "check":
        errors = check(args.site) if args.site.is_dir() else []
        print("\n".join(errors) if errors else "versions: ok")
        return 1 if errors else 0
    if args.cmd == "build":
        if validate():
            print("the hub does not validate: run `python tools/hub.py validate`")
            return 1
        errors = check(args.site) if args.site.is_dir() else []
        if errors:
            print("\n".join(errors))
            return 1
        args.site.mkdir(parents=True, exist_ok=True)
        new = build(args.site)
        print("published: " + (", ".join(new) if new else "no new versions"))
        return 0
    for d in module_dirs():
        if not args.ids or d.name in args.ids:
            (d / "README.md").write_text(readme(d))
            print(f"modules/{d.name}/README.md")
    for d in app_set_dirs():
        if not args.ids or d.name in args.ids:
            (d / "README.md").write_text(app_set_readme(d))
            print(f"app-sets/{d.name}/README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
