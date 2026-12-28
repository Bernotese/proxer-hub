"""What the tests share: the hub's modules and sets, loaded with Proxer's own loader, a rendered step or
template of a module, and a scripted guest."""
import base64
import re
from functools import cache
from pathlib import Path

import yaml
from proxer.engine.appsets import AppSet, Derived, check_answers, derive
from proxer.engine.modules import (
    Module,
    ModuleMap,
    build_step,
    check_inputs,
    load_module,
    make_env,
    resolve_inputs,
    vm_context,
)
from proxer.engine.ssh import Result
from proxer.models import VM, App

ROOT = Path(__file__).resolve().parent.parent


@cache
def _modules() -> dict[str, Module]:
    return {d.name: load_module(d, "workspace") for d in sorted((ROOT / "modules").iterdir())
            if (d / "module.yaml").is_file()}


def hub_modules() -> dict[str, Module]:
    return ModuleMap(_modules())


def hub_set(set_id: str) -> dict:
    return yaml.safe_load((ROOT / "sets" / f"{set_id}.yaml").read_text())


def hub_app(set_id: str, stored: tuple[str, ...] = (), address: dict | None = None,
            **values) -> tuple[Derived, list[str]]:
    """What an app of an app set comes down to, and what is wrong with its answers and with the inputs its modules get.
    ``stored``: the questions of type secret that have a value. Its machine has the address 10.0.0.5."""
    folder, mods = ROOT / "app-sets" / set_id, hub_modules()
    spec = AppSet(**yaml.safe_load((folder / "set.yaml").read_text()))
    app = App(id=set_id, set=set_id, version=spec.version, machine="web01", values=values, address=address or {})
    found = derive(spec, folder, app, set(stored), Site())
    errors = check_answers(spec, app, set(stored))
    for m in [p.module for p in found.shared] + found.modules:
        mod = mods[m.key]
        errors += mod.errors + check_inputs(mod, m.inputs) + [k for k in m.inputs if k not in mod.inputs]
    return found, errors


class Site:
    """The workspace around an app of a test."""

    def address_of(self, machine):
        return "10.0.0.5"

    def nas_address(self, connection):
        return "10.0.0.9"


FACTS = {"os_id": "debian", "os_version": "13", "codename": "trixie", "arch": "amd64", "hostname": "web01",
         "cpus": 2, "memory_mb": 2048, "interfaces": []}


def ctx(mid, given=None, vm=None, secrets=None):
    mod = hub_modules()[mid]
    return mod, {"inputs": resolve_inputs(mod, given or {}, secrets or {}),
                 "vm": vm_context(vm or VM(name="web01"), "10.0.0.5", {}, [mid]), "facts": FACTS,
                 "registered": {}, "item": None}


def render(mid, tpl, given=None, **kw):
    mod, c = ctx(mid, given, **kw)
    return make_env(Path(mod.path)).get_template(tpl).render(**c)


def step(mid, name, given=None, **kw):
    mod, c = ctx(mid, given, **kw)
    raw = next(s for s in mod.steps if s.get("name") == name)
    return build_step(raw, make_env(Path(mod.path)), c, Path(mod.path))


class Guest:
    """Answers the facts script; everything else succeeds with no output. Keeps what was written."""
    host = "web01"

    def __init__(self):
        self.scripts: list[str] = []

    def run(self, script, timeout=900):
        self.scripts.append(script)
        if "/etc/os-release" in script:
            return Result(0, "debian\n13\ntrixie\namd64\nweb01\n2\n2048\n[]\n", "")
        if "id -nG" in script:
            return Result(0, "proxer sudo\n/bin/bash\n", "")
        return Result(0, "", "")

    def files(self) -> str:
        blobs = re.findall(r"printf '%s' '?([A-Za-z0-9+/=]{20,})'? \| base64 -d", "\n".join(self.scripts))
        return "\n".join(base64.b64decode(b).decode() for b in blobs)
