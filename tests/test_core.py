"""Every module of the hub loads and validates; database, compose, firewall, docker and container modules."""
import shlex
from pathlib import Path

import yaml
from proxer.engine.appsets import AppSet, Question
from proxer.engine.modules import Input, Module, Port, build_step, check_inputs, make_env, order_modules, resolve_inputs

from helpers import ROOT, hub_modules


def test_order_modules():
    mods = hub_modules()
    order, warn = order_modules(["compose-app", "nginx", "docker", "apt", "timezone"], mods)
    assert order == ["timezone", "apt", "docker", "compose-app", "nginx"] and warn == []
    order, warn = order_modules(["compose-app", "nope"], mods)
    assert order == ["compose-app"]
    assert any("expects 'docker'" in w for w in warn) and any("'nope' does not exist" in w for w in warn)


def test_every_module_loads_and_validates_its_defaults():
    mods = hub_modules()
    assert {"timezone", "apt", "docker", "nginx", "postgresql", "node-exporter", "apache", "mariadb",
            "compose-app"} <= set(mods)
    for mod in mods.values():
        assert mod.errors == [], (mod.id, mod.errors)
        given = {k: v.default for k, v in mod.inputs.items() if v.type != "secret"}
        assert [e for e in check_inputs(mod, given) if "required" not in e] == [], mod.id


def test_no_key_is_one_that_proxer_does_not_know():
    """`{label: Modern crypto (ciphers, MACs)}` without quotes is a label cut at the comma and a key `MACs)`."""
    unknown = []
    for path in [*ROOT.glob("modules/*/module.yaml"), *ROOT.glob("app-sets/*/set.yaml")]:
        data = yaml.safe_load(path.read_text())
        is_set = path.name == "set.yaml"
        parts = [(data, AppSet if is_set else Module), *((p, Port) for p in data.get("ports") or [])]
        parts += [(i, Question if is_set else Input) for i in (data.get("ask" if is_set else "inputs") or {}).values()]
        unknown += [f"{path.parent.name}: {key}" for given, model in parts for key in given.keys() - model.model_fields]
    assert unknown == []


def _cmd(module_id, step_name, inputs):
    mods = hub_modules()
    mod = mods[module_id]
    raw = next(s for s in mod.steps if s.get("name") == step_name)
    env = make_env(Path(mod.path))
    ctx = {"inputs": resolve_inputs(mod, inputs, {}), "vm": {"name": "a"}, "facts": {"os_id": "ubuntu"},
           "registered": {}, "item": None}
    return build_step(raw, env, ctx, Path(mod.path))


def test_database_commands_are_quoted():
    evil = "x'; DROP TABLE users; --"
    step = _cmd("postgresql", "Database user", {"db_user": "app", "db_password": evil})
    argv = shlex.split(step.params["cmd"])
    assert argv[:4] == ["runuser", "-u", "postgres", "--"]
    assert argv[-1] == "CREATE ROLE \"app\" LOGIN PASSWORD 'x''; DROP TABLE users; --'"
    unless = shlex.split(step.params["unless"].split("|")[0])
    assert unless[-1] == "SELECT 1 FROM pg_roles WHERE rolname='app'"

    step = _cmd("mariadb", "Database user", {"db_user": "o'neil", "db_password": "p'w", "db_name": "shop"})
    sql = shlex.split(step.params["cmd"])[-1]
    assert "'o''neil'@'%' IDENTIFIED BY 'p''w'" in sql and "GRANT ALL ON `shop`.*" in sql


def test_compose_app_renders_files():
    mods = hub_modules()
    mod = mods["compose-app"]
    env = make_env(Path(mod.path))
    ctx = {"inputs": resolve_inputs(mod, {"name": "web", "compose": "services: {}\n"}, {}), "vm": {}, "facts": {},
           "registered": {}, "item": None}
    raw = next(s for s in mod.steps if s.get("name") == "compose.yaml")
    step = build_step(raw, env, ctx, Path(mod.path))
    assert step.params["dest"] == "/opt/stacks/web/compose.yaml" and step.content() == b"services: {}\n"


def test_firewall_rules_render():
    mods = hub_modules()
    mod = mods["firewall"]
    env = make_env(Path(mod.path))
    inputs = resolve_inputs(mod, {"allow": "80/tcp, 9100", "allow_from": "192.168.1.0/24"}, {})
    ctx = {"inputs": inputs, "vm": {}, "facts": {}, "registered": {}, "item": "80/tcp"}
    raw = next(s for s in mod.steps if s.get("name") == "Allowed ports from the network")
    step = build_step(raw, env, ctx, Path(mod.path))
    assert step.params["cmd"] == "ufw allow from 192.168.1.0/24 to any port 80 proto tcp"
    assert "'ufw allow from 192.168.1.0/24 to any port 80 proto tcp'" in step.params["unless"]


def test_docker_users_default_to_the_vm_user():
    mods = hub_modules()
    mod = mods["docker"]
    env = make_env(Path(mod.path))
    raw = next(s for s in mod.steps if s.get("name") == "Users in the docker group")
    from proxer.engine.modules import render_value
    ctx = {"inputs": resolve_inputs(mod, {}, {}), "vm": {"user": "ops"}, "facts": {}, "registered": {}}
    assert render_value(env, raw["loop"], ctx) == ["ops"]


def test_container_module_renders_docker_run():
    mods = hub_modules()
    mod = mods["container"]
    assert not mod.errors and mod.requires == ["docker"]
    inputs = resolve_inputs(mod, {"name": "web", "ports": ["8080:80", "53:53/udp"], "volumes": ["data:/srv:ro"]}, {})
    assert not check_inputs(mod, inputs, resolved=True)
    assert check_inputs(mod, {**inputs, "ports": ["80:80; rm -rf /"]}, resolved=True)
    env = make_env(Path(mod.path))
    ctx = {"inputs": inputs, "vm": {"name": "x"}, "facts": {}, "registered": {}, "item": None}
    spec = build_step(mod.steps[1], env, ctx, Path(mod.path))
    assert '"ports": ["8080:80", "53:53/udp"]' in spec.content().decode()
    run = build_step(mod.steps[3], env, ctx, Path(mod.path))
    cmd = run.p("cmd")
    assert "-p 8080:80 -p 53:53/udp -v data:/srv:ro nginx:stable" in cmd
    assert "--restart unless-stopped" in cmd
    assert "'{{.State.Running}} {{index .Config.Labels \"proxer.spec\"}}'" in run.p("unless")


def test_copies_and_removal():
    mods = hub_modules()
    for mid, main in (("compose-app", "docker compose down --remove-orphans"), ("container", "docker rm -f shop")):
        mod = mods[f"{mid}@shop"]
        assert not mod.errors and mod.instances == "name"
        ctx = {"inputs": resolve_inputs(mod, {}, {}), "vm": {}, "facts": {}, "registered": {}, "item": None}
        steps = [build_step(raw, make_env(Path(mod.path)), ctx, Path(mod.path)) for raw in mod.remove]
        assert steps[0].p("cmd") == main and "shop" in steps[0].p("onlyif")
        # volumes hold the data: no step may delete them
        assert not any(x in str(mod.remove) for x in (" -v", "--volumes", "volume rm", "rm -r"))
