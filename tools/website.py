"""The hub's website: static pages next to index.json, one for the catalogue and one per module.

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
CATEGORIES = {"backup": ("disc", "green"), "containers": ("box", "teal"), "databases": ("database", "purple"),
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


def value(v: object) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def write(site: Path, index: dict, modules: dict) -> None:
    """Writes the pages into `site`. `index` is index.json, `modules` the loaded modules by id."""
    from proxer.engine.modules import describe_step, step_kind

    assets = site / "assets"
    shutil.rmtree(assets, ignore_errors=True)
    shutil.copytree(WEB / "assets", assets)
    digest = hashlib.sha256(b"".join((WEB / "assets" / f).read_bytes() for f in ("site.css", "site.js")))

    env = Environment(loader=FileSystemLoader(WEB / "templates"), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.filters.update(inline_code=inline_code, value=value)
    env.globals.update(icons=json.loads((WEB / "icons.json").read_text()), repo=REPO, proxer=PROXER,
                       site_url=SITE_URL, assets=digest.hexdigest()[:10])
    names = {mid: m.name for mid, m in modules.items()}

    def page(target: str, template: str, **context: object) -> None:
        text = env.get_template(template).render(**context)
        (site / target).write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n")

    def links(ids: list[str]) -> Markup:
        return Markup(", ").join(Markup('<a href="../{}/">{}</a>').format(i, names[i]) for i in ids)

    by_category: dict[str, list] = {}
    for m in sorted(modules.values(), key=lambda m: m.name.lower()):
        by_category.setdefault(m.category, []).append(m)
    categories = [{"name": c, "icon": look(c)[0], "color": look(c)[1], "modules": ms}
                  for c, ms in sorted(by_category.items())]
    page("index.html", "index.html", root="./", path="", title="Proxer Hub",
         description="Modules, sets and OS images for Proxer, the web interface for the machines of a Proxmox homelab.",
         categories=categories, sets=index["sets"], images=index["images"], names=names)
    # GitHub Pages shows it at any depth, so its links are absolute
    page("404.html", "404.html", root=SITE_URL, path=None, title="Not found - Proxer Hub", description="Not found")

    for old in (site / "modules").glob("*/index.html"):
        if old.parent.name not in modules:
            old.unlink()
    for mid, m in modules.items():
        page(f"modules/{mid}/index.html", "module.html", root="../../", path=f"modules/{mid}/",
             title=f"{m.name} - Proxer Hub", description=m.description, m=m, look=look(m.category),
             notes=notes_html(m.notes), links=links, versions=index["modules"][mid]["versions"],
             in_sets=[(sid, s["name"]) for sid, s in index["sets"].items() if mid in s["modules"]],
             steps=[{"title": describe_step(s), "kind": step_kind(s), "source": step_source(s)} for s in m.steps])
