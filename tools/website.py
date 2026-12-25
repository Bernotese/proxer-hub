"""The hub's website: static pages next to index.json: a start page, the lists of modules, app sets,
images and sets, and one page per module, app set and image.

`hub.py build` calls write(); GitHub Pages serves the result. Templates, styles and icons are in web/.
Proxer never reads these pages: index.json and the archives do not depend on them.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
REPO = "https://github.com/Bernotese/proxer-hub"
PROXER = "https://github.com/Bernotese/proxer"
SITE_URL = "https://bernotese.github.io/proxer-hub/"
# icon and colour per category, as in Proxer's UI (components/icons.tsx)
CATEGORIES = {"ai": ("terminal", "purple"), "backup": ("disc", "green"), "containers": ("box", "teal"),
              "databases": ("database", "purple"), "development": ("code", "amber"), "documents": ("file", "blue"),
              "media": ("photo", "purple"),
              "monitoring": ("activity", "green"),
              "network": ("network", "teal"), "security": ("shield", "red"), "system": ("server", "blue"),
              "web": ("globe", "amber")}


class _Yaml(yaml.SafeDumper):
    pass


_Yaml.add_representer(str, lambda dumper, s: dumper.represent_scalar(
    "tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))


def look(category: str) -> tuple[str, str]:
    return CATEGORIES.get(category.lower(), ("puzzle", "gray"))


def inline_code(text: str) -> Markup:
    """Escaped text, with `code` as <code>."""
    return Markup(re.sub(r"`([^`]+)`", r"<code>\1</code>", str(escape(text))))


def notes_html(text: str) -> Markup:
    """The notes of a module: paragraphs, lists with "- " and `code`; anything else stays plain text."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        para: list[str] = []
        items: list[str] = []
        for line in block.splitlines():
            if line.startswith("- "):
                items.append(line[2:].strip())
            elif items:
                items[-1] += " " + line.strip()
            elif line.strip():
                para.append(line.strip())
        if para:
            out.append(Markup("<p>{}</p>").format(inline_code(" ".join(para))))
        if items:
            out.append(Markup("<ul>{}</ul>").format(
                Markup("").join(Markup("<li>{}</li>").format(inline_code(i)) for i in items)))
    return Markup("\n").join(out)


def step_source(step: dict) -> str:
    body = {k: v for k, v in step.items() if k != "name"}
    return yaml.dump(body, Dumper=_Yaml, sort_keys=False, allow_unicode=True, width=100).rstrip()


def check_title(raw: dict) -> str:
    """A service check for people: its name, or without the template around it when the name has one."""
    from proxer.engine.servicechecks import check_label

    name = re.sub(r"\s*{{.*?}}", "", check_label(raw)).strip()
    return f"{name} (each)" if raw.get("loop") is not None else name


DATABASE_USES = {"bundled": "In a container of its own", "existing": "On a server you have already",
                 "new": "On a new server that other apps can use too"}


def database_engines(db: dict | None) -> str:
    """The engines an app set works with, from its entry in the index: "PostgreSQL 14 or newer"."""
    names = {"postgresql": "PostgreSQL", "mariadb": "MariaDB", "mysql": "MySQL"}
    return " or ".join(names[e] + (f" {v} or newer" if (v := (db.get("min_version") or {}).get(e)) else "")
                       for e in db["engine"]) if db else ""


def value(v: object) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def write(site: Path, index: dict, modules: dict, app_sets: dict) -> None:
    """Writes the pages into `site`. `index` is index.json, `modules` and `app_sets` the loaded ones by id."""
    from proxer.engine.appsets import DB_MODULES
    from proxer.engine.modules import describe_step, step_kind
    from proxer.engine.servicechecks import check_type

    assets = site / "assets"
    shutil.rmtree(assets, ignore_errors=True)
    shutil.copytree(WEB / "assets", assets)
    digest = hashlib.sha256(b"".join((WEB / "assets" / f).read_bytes() for f in ("site.css", "site.js")))

    brand = json.loads((WEB / "logos.json").read_text())
    logos = brand["logos"]

    env = Environment(loader=FileSystemLoader(WEB / "templates"), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(inline_code=inline_code, value=value)
    env.globals.update(icons=json.loads((WEB / "icons.json").read_text()), repo=REPO, proxer=PROXER,
                       site_url=SITE_URL, assets=digest.hexdigest()[:10])
    names = {mid: m.name for mid, m in modules.items()}
    images, sets = index["images"], index["sets"]
    # after the names of the areas in index.json and in the addresses
    areas = {"modules": index["modules"], "images": images, "app-sets": index["app_sets"]}

    def page(path: str, template: str, **context: object) -> None:
        """`path` is the page's address below the site, "" or "modules/docker/"."""
        folder = site / path
        folder.mkdir(parents=True, exist_ok=True)
        context = {"root": "../" * path.count("/") or "./", "path": path, "area": path.partition("/")[0], "base": "",
                   **context}
        _save(folder / "index.html", env.get_template(template).render(**context))

    def links(ids: list[str]) -> Markup:
        return Markup(", ").join(Markup('<a href="../../modules/{}/">{}</a>').format(i, names[i]) for i in ids)

    # pages of what is gone; the archives next to them stay
    for area, there in areas.items():
        for old in (site / area).glob("*/index.html"):
            if old.parent.name not in there:
                old.unlink()

    # Proxer adds these to a database server for an app: nobody picks one, so the lists leave them out
    helpers = set(DB_MODULES.values())
    by_category: dict[str, list] = {}
    for m in sorted(modules.values(), key=lambda m: m.name.lower()):
        if m.id in helpers:
            continue
        by_category.setdefault(m.category, []).append(
            {"id": m.id, "href": f"{m.id}/", "name": m.name, "description": m.description, "version": m.version,
             "group": m.category, "color": look(m.category)[1], "icon": m.icon or look(m.category)[0],
             "logo": logos.get(brand["modules"].get(m.id))})
    module_groups = [{"name": c, "icon": look(c)[0], "color": look(c)[1], "rows": rows}
                     for c, rows in sorted(by_category.items())]
    by_category = {}
    for sid, found in sorted(app_sets.items(), key=lambda x: x[1].spec.name.lower()):
        a = found.spec
        by_category.setdefault(a.category, []).append(
            {"id": sid, "href": f"{sid}/", "name": a.name, "description": a.description, "version": a.version,
             "group": a.category, "color": look(a.category)[1], "icon": a.icon or look(a.category)[0], "logo": None})
    app_groups = [{"name": c, "icon": look(c)[0], "color": look(c)[1], "rows": rows}
                  for c, rows in sorted(by_category.items())]
    by_os: dict[str, list] = {}
    for iid, i in images.items():
        by_os.setdefault(i["os"].capitalize(), []).append(
            {"id": iid, "href": f"{iid}/", "name": i["name"], "description": i["description"], "version": i["version"],
             "group": i["os"], "color": "gray", "icon": "disc", "logo": logos.get(brand["os"].get(i["os"]))})
    image_groups = [{"name": o, "icon": "disc", "color": "gray", "rows": rows} for o, rows in sorted(by_os.items())]

    page("", "index.html", title="Proxer Hub", sets=sets, images=images, module_count=len(set(modules) - helpers),
         module_groups=module_groups, app_groups=app_groups, app_count=len(app_sets),
         description="Apps, modules and OS images for Proxer, the web interface for the machines of a Proxmox homelab.")
    intro = "Each one installs and configures software on a machine. It checks first and changes only what differs."
    page("modules/", "list.html", title="Modules - Proxer Hub", description=intro, intro=intro, heading="Modules",
         things="modules", placeholder="Search modules", filter_label="Filter by category", groups=module_groups)
    intro = "Cloud images of operating systems. Proxer turns them into Proxmox templates for new machines."
    page("images/", "list.html", title="Images - Proxer Hub", description=intro, intro=intro, heading="Images",
         things="images", placeholder="Search images", filter_label="Filter by system", groups=image_groups)
    intro = ("Finished applications: Proxer asks a few questions and sets up everything they need. "
             "It can use a database server, a NAS or a proxy you already have.")
    page("app-sets/", "list.html", title="App sets - Proxer Hub", description=intro, intro=intro, heading="App sets",
         things="app sets", placeholder="Search app sets", filter_label="Filter by category", groups=app_groups)
    # the search over everything, where the side bar's search field leads
    everything = [{"name": name, "icon": icon, "color": "gray", "rows": [
        {**r, "href": f"{area}/{r['href']}"} for g in groups for r in g["rows"]]} for name, area, icon, groups in (
            ("App sets", "app-sets", "grid", app_groups), ("Modules", "modules", "modules", module_groups),
            ("Images", "images", "disc", image_groups))]
    everything.append({"name": "Module sets", "icon": "layers", "color": "gray", "rows": [
        {"id": sid, "href": f"sets/#{sid}", "name": s["name"], "description": s["description"], "version": "",
         "group": " ".join(s["modules"]), "color": "blue", "icon": "layers", "logo": None} for sid, s in sets.items()]})
    intro = "App sets, modules, images and module sets in one list."
    page("search/", "list.html", title="Search - Proxer Hub", description=intro, intro=intro, heading="Search",
         things="entries", placeholder="Search the hub", filter_label="Filter by kind", groups=everything, base="../")
    page("sets/", "sets.html", title="Sets - Proxer Hub", sets=sets, images=images, names=names,
         description="Modules that belong together, installed in one go.")
    page("logos/", "logos.html", title="About the logos - Proxer Hub", logos=list(logos.values()),
         description="Where the logos on this site come from and who owns them.")
    # GitHub Pages shows it at any depth, so its links are absolute
    _save(site / "404.html", env.get_template("404.html").render(
        root=SITE_URL, path=None, area="", title="Not found - Proxer Hub", description="Not found"))

    for mid, m in modules.items():
        page(f"modules/{mid}/", "module.html", title=f"{m.name} - Proxer Hub", description=m.description, m=m,
             look=look(m.category), logo=logos.get(brand["modules"].get(mid)), notes=notes_html(m.notes), links=links,
             versions=index["modules"][mid]["versions"], helper=DB_MODULES.get(mid),
             helper_for=[server for server, h in DB_MODULES.items() if h == mid and server in modules],
             in_apps=[(sid, found.spec.name) for sid, found in app_sets.items()
                      if mid in index["app_sets"][sid]["versions"][0]["modules"]],
             in_sets=[(sid, s["name"]) for sid, s in sets.items() if mid in s["modules"]],
             steps=[{"title": describe_step(s), "kind": step_kind(s), "source": step_source(s)} for s in m.steps],
             checks=[{"title": check_title(c), "kind": check_type(c), "source": step_source(c)} for c in m.checks],
             remove=[{"title": describe_step(s), "kind": step_kind(s), "source": step_source(s)} for s in m.remove])
    for sid, found in app_sets.items():
        a, meta = found.spec, index["app_sets"][sid]["versions"][0]
        folder = Path(found.path)
        files = sorted((p for p in folder.iterdir() if p.name not in ("README.md", "set.yaml")), key=lambda p: p.name)
        page(f"app-sets/{sid}/", "app-set.html", title=f"{a.name} - Proxer Hub", description=a.description, a=a,
             meta=meta, look=look(a.category), notes=notes_html(a.notes), links=links, uses=DATABASE_USES,
             engines=database_engines(meta["database"]), versions=index["app_sets"][sid]["versions"],
             files=[{"name": p.name, "text": p.read_text().rstrip()} for p in [folder / "set.yaml", *files]])
    for iid, i in images.items():
        page(f"images/{iid}/", "image.html", title=f"{i['name']} - Proxer Hub", description=i["description"], id=iid,
             i=i, group=i["os"].capitalize(), logo=logos.get(brand["os"].get(i["os"])))


def _save(path: Path, text: str) -> None:
    path.write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n")
