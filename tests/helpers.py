"""Loads the hub's modules and sets with Proxer's own loader."""
from functools import cache
from pathlib import Path

import yaml
from proxer.engine.modules import Module, ModuleMap, load_module

ROOT = Path(__file__).resolve().parent.parent


@cache
def _modules() -> dict[str, Module]:
    return {d.name: load_module(d, "workspace") for d in sorted((ROOT / "modules").iterdir())
            if (d / "module.yaml").is_file()}


def hub_modules() -> dict[str, Module]:
    return ModuleMap(_modules())


def hub_set(set_id: str) -> dict:
    return yaml.safe_load((ROOT / "sets" / f"{set_id}.yaml").read_text())
