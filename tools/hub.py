#!/usr/bin/env python3
"""Checks the hub and builds what Proxer downloads from it.

    python tools/hub.py validate               every module, image and set is well formed
    python tools/hub.py check --site SITE      no published version was changed, no version went down
    python tools/hub.py build --site SITE      archives of new module versions, index.json and the website into SITE
    python tools/hub.py readme [ID ...]        (re)write modules/<id>/README.md from module.yaml

SITE is a checkout of the branch the hub is published from (gh-pages). Versions already in it are never
rebuilt or removed, so an archive keeps its URL and checksum for good.

Needs Proxer installed (pip install "proxer @ git+https://github.com/Bernotese/proxer@main"): modules and
images are validated with the code that later runs them.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import website
import yaml

ROOT = Path(__file__).resolve().parent.parent
INDEX_FORMAT = 1
ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
ALLOWED_TOP = {"module.yaml", "README.md", "templates", "files"}
MAX_FILE = 1024 * 1024  # one file of a module
MODULE_META = ("name", "description", "category", "icon", "homepage", "os", "requires", "conflicts", "min_proxer")


def vt(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def module_dirs() -> list[Path]:
    return sorted(d for d in (ROOT / "modules").iterdir() if d.is_dir())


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
    return problems


# --- published versions -----------------------------------------------------------------------------
def published(site: Path, mid: str) -> dict[str, dict]:
    """version -> what was published for it (site/modules/<id>/<version>.json)."""
    out = {}
    for p in sorted((site / "modules" / mid).glob("*.json")):
        meta = json.loads(p.read_text())
        out[meta["version"]] = meta
    return out


def check(site: Path) -> list[str]:
    """A module that changed needs a higher version; the version never goes down."""
    errors = []
    for d in module_dirs():
        mod = load(d)
        if mod.errors or not isinstance(mod.version, str):
            continue  # validate reports these
        have = published(site, d.name)
        if not have:
            continue
        newest = max(have, key=vt)
        if mod.version in have:
            if have[mod.version]["tree"] != tree_hash(d):
                errors.append(f"modules/{d.name}: changed, but version {mod.version} is already published. "
                              f"Raise the version in module.yaml (newest published: {newest})")
        elif vt(mod.version) < vt(newest):
            errors.append(f"modules/{d.name}: version {mod.version} is lower than the published {newest}")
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


def build(site: Path) -> list[str]:
    """Writes archives and metadata of versions that are not published yet, then index.json and the website."""
    new = []
    modules: dict[str, dict] = {}
    loaded = {}
    for d in module_dirs():
        mod = loaded[d.name] = load(d)
        target = site / "modules" / d.name
        target.mkdir(parents=True, exist_ok=True)
        meta_file = target / f"{mod.version}.json"
        if not meta_file.exists():
            data = build_archive(d)
            archive = target / f"{d.name}-{mod.version}.tar.gz"
            archive.write_bytes(data)
            meta = {"version": mod.version, **{k: getattr(mod, k) for k in MODULE_META},
                    "archive": archive.relative_to(site).as_posix(), "sha256": hashlib.sha256(data).hexdigest(),
                    "size": len(data), "tree": tree_hash(d)}
            meta_file.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
            new.append(f"{d.name} {mod.version}")
        versions = sorted(published(site, d.name).values(), key=lambda m: vt(m["version"]), reverse=True)
        modules[d.name] = {"latest": versions[0]["version"],
                           "versions": [{k: v for k, v in m.items() if k != "tree"} for m in versions]}
    image_files = sorted((ROOT / "images").glob("*.yaml"))
    images = {p.stem: load_image(p)[0] for p in image_files}
    sets = {p.stem: load_set(p, set(modules), set(images))[0] for p in sorted((ROOT / "sets").glob("*.yaml"))}
    index = {"format": INDEX_FORMAT, "name": "Proxer Hub", "homepage": "https://github.com/Bernotese/proxer-hub",
             "modules": modules, "images": images, "sets": sets}
    (site / "index.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    (site / ".nojekyll").touch()
    website.write(site, index, loaded)
    return new


# --- README of a module -----------------------------------------------------------------------------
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
        for key, spec in mod.inputs.items():
            default = "" if spec.default in (None, "", []) else f"`{json.dumps(spec.default)}`".replace("|", "\\|")
            kind = spec.type + (f": {', '.join(spec.options)}" if spec.options else "")
            notes = " ".join(x for x in (spec.help.replace("|", "\\|").replace("\n", " "),
                                         "Required." if spec.required else "") if x)
            out.append(f"| {spec.label or key} | `{key}` | {kind} | {default} | {notes} |")
        out.append("")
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    for name in ("check", "build"):
        sub.add_parser(name).add_argument("--site", type=Path, required=True)
    sub.add_parser("readme").add_argument("ids", nargs="*")
    args = ap.parse_args()
    if args.cmd == "validate":
        problems = validate()
        for where, errors in problems.items():
            for e in errors:
                print(f"{where}: {e}")
        print(f"{len(module_dirs())} modules, {len(list((ROOT / 'images').glob('*.yaml')))} images, "
              f"{len(list((ROOT / 'sets').glob('*.yaml')))} sets: "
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
        print("published: " + (", ".join(new) if new else "no new module versions"))
        return 0
    for d in module_dirs():
        if not args.ids or d.name in args.ids:
            (d / "README.md").write_text(readme(d))
            print(f"modules/{d.name}/README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
