"""The module ai-projects (sandbox and Hermes agent per project) and the set and image around it."""
import importlib.util
import json
import re
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from proxer.engine.modules import build_step, check_inputs, make_env

from helpers import ROOT, hub_modules, hub_set
from test_base_modules import ctx, step

SCRIPT = ROOT / "modules/ai-projects/files/proxer-ai-projects"


class Host:
    """sbx and hermes as far as the script uses them."""

    def __init__(self, home, m):
        self.home, self.m = home, m
        self.boxes, self.rules, self.calls, self.codex = {}, [], [], set()
        self.signed_in = True

    def run(self, *argv, check=True, timeout=0):
        argv = [str(a) for a in argv]
        self.calls.append(argv)
        out, code = "", 0
        match argv:
            case ["sbx", "diagnose", *_]:
                out = json.dumps({"checks": [{"id": "authentication", "status": "pass" if self.signed_in else "fail"}]})
            case ["sbx", "ls", *_]:
                out = json.dumps(list(self.boxes.values()))
            case ["sbx", "policy", "ls", *_]:
                out = json.dumps({"rules": self.rules})
            case ["sbx", "policy", "deny", "network", what]:
                self.rules += [{"applies_to": "all", "status": "active", "resources": [r]} for r in what.split(",")]
            case ["sbx", "run", "-d", "--name", name]:
                self.boxes[name]["status"] = "running"
            case ["sbx", "run", "-d", "--name", name, "--cpus", cpus, "--memory", mem, "claude", folder]:
                self.boxes[name] = {"name": name, "status": "running", "cpus": int(cpus),
                                    "memory_mib": int(mem[:-1]) * 1024, "workspaces": [folder]}
            case ["sbx", "daemon", "status"]:
                pass
            case ["sbx", "stop", name]:
                self.boxes[name]["status"] = "stopped"
            case ["sbx", "rm", "--force", name]:
                del self.boxes[name]
                self.codex.discard(name)
            case ["sbx", "exec", name, "--", "bash", "-lc", script]:
                if "install.sh" in script:
                    self.codex.add(name)
                code = 0 if name in self.codex else 1
            case ["hermes", "profile", "create", name, *_]:
                (self.m.PROFILES / name).mkdir(parents=True)
                (self.m.PROFILES / name / ".env").write_text("")
            case ["hermes", "profile", "delete", "-y", name]:
                for f in (self.m.PROFILES / name).iterdir():
                    f.unlink()
                (self.m.PROFILES / name).rmdir()
            case ["hermes", "-p", name, "config", "set", key, value]:
                self.set(name, key, value)
            case ["mkdir", "-p", path]:
                self.m.Path(path).mkdir(parents=True, exist_ok=True)
            case ["touch", path]:
                self.m.Path(path).touch()
            case ["rm", "-f", path]:
                self.m.Path(path).unlink(missing_ok=True)
            case _:
                raise AssertionError(argv)
        if check and code:
            raise self.m.Problem("failed")
        return SimpleNamespace(returncode=code, stdout=out, stderr="")

    def set(self, name, key, value):
        path = self.m.PROFILES / name / "config.yaml"
        data = yaml.safe_load(path.read_text()) if path.is_file() else {}
        a, b = key.split(".")
        data.setdefault(a, {})[b] = yaml.safe_load(value)
        path.write_text(yaml.safe_dump(data))
        if key in ("terminal.ssh_host", "terminal.ssh_user"):
            with (self.m.PROFILES / name / ".env").open("a") as f:
                f.write(f"TERMINAL_{b.upper()}={value}\n")


@pytest.fixture
def host(tmp_path, monkeypatch):
    loader = SourceFileLoader("proxer_ai_projects", str(SCRIPT))
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("proxer_ai_projects", loader))
    loader.exec_module(m)
    monkeypatch.setattr(m, "CONF", tmp_path / "conf.json")
    monkeypatch.setattr(m, "FOLDERS", tmp_path / "projects")
    monkeypatch.setattr(m, "MARKS", tmp_path / "marks")
    monkeypatch.setattr(m, "PROFILES", tmp_path / "profiles")
    h = Host(tmp_path, m)
    monkeypatch.setattr(m, "run", h.run)
    return h


def listed(host, projects, **given):
    host.m.CONF.write_text(step("ai-projects", "List of projects", {"projects": projects, **given}).p("content"))


def apply(host):
    """The parts in the order of the module, without the one that needs systemd: those that changed something."""
    changed = []
    for part in ("login", "network", "sandbox", "running", "codex", "agent", "others", "size"):
        try:
            host.m.main(["check", part])
        except host.m.Problem:
            changed.append(part)
            host.m.main(["set", part])
            host.m.main(["check", part])
    return changed


def test_the_steps_use_every_part_of_the_script_in_a_safe_order():
    mod, _ = ctx("ai-projects")
    parts = [re.search(r"set (\w+)$", s["command"]["cmd"]).group(1) for s in mod.steps
             if "proxer-ai-projects set" in str(s.get("command"))]
    assert parts.index("login") == 0 and parts.index("network") < parts.index("sandbox") < parts.index("agent")
    assert parts[-1] == "size"  # what fails there keeps nothing else from being done
    assert f'PARTS = ({", ".join(json.dumps(p) for p in ("login", "ssh"))}' in SCRIPT.read_text()
    assert set(parts) == {"login", "ssh", "network", "sandbox", "running", "codex", "agent", "others", "size"}


@pytest.mark.parametrize("line, ok", [
    ("webshop", True), ("webshop 4", True), ("web-shop 4 8", True), ("# a comment", True), ("Webshop", False),
    ("default", False), ("hermes 2", False), ("testing", True), ("web shop", False),
    ("web; rm", False), ("web 0 1", False),
])
def test_what_may_stand_on_the_list(line, ok):
    assert (not check_inputs(hub_modules()["ai-projects"], {"projects": line})) is ok


def test_list_with_sizes(host):
    listed(host, "# mine\nshop\nblog 4\n\nnotes 1 2", cpus=2, memory_gb=6)
    assert [(p["name"], p["cpus"], p["memory_gb"]) for p in host.m.projects().values()] == [
        ("shop", 2, 6), ("blog", 4, 6), ("notes", 1, 2)]
    listed(host, "")
    assert host.m.projects() == {} and apply(host) == ["network"]


def test_second_run_changes_nothing(host):
    listed(host, "shop\nblog 1 2", provider="openai-codex", model="some-model")
    assert apply(host) == ["network", "sandbox", "codex", "agent"]
    assert apply(host) == []
    assert "192.168.0.0/16" in {r for rule in host.rules for r in rule["resources"]}
    conf = yaml.safe_load((host.m.PROFILES / "shop/config.yaml").read_text())
    assert conf["terminal"] == {"backend": "ssh", "cwd": str(host.m.FOLDERS / "shop"), "ssh_host": "shop.sbx",
                                "ssh_user": "agent", "ssh_sync_files": False, "ssh_passthrough_env": False}
    assert conf["agent"] == {"bot_mode_protocol": False, "disabled_toolsets": ["browser", "computer_use"]}
    assert conf["model"] == {"provider": "openai-codex", "default": "some-model"}


def test_tools_switched_off_by_hand_stay_off(host):
    listed(host, "shop")
    apply(host)
    host.set("shop", "agent.disabled_toolsets", '["web", "browser"]')
    assert apply(host) == ["agent"]
    conf = yaml.safe_load((host.m.PROFILES / "shop/config.yaml").read_text())
    assert conf["agent"]["disabled_toolsets"] == ["web", "browser", "computer_use"]


def test_without_a_login_the_message_says_what_to_do(host):
    host.signed_in = False
    listed(host, "shop")
    with pytest.raises(host.m.Problem, match="sbx login") as e:
        apply(host)
    assert "\n" not in str(e.value) and not host.boxes


def test_a_project_off_the_list_is_only_stopped(host):
    listed(host, "shop\nblog")
    apply(host)
    listed(host, "blog")
    assert apply(host) == ["others"]
    assert host.boxes["shop"]["status"] == "stopped" and (host.m.PROFILES / "shop").is_dir()
    assert not [c for c in host.calls if "rm" in c or "delete" in c]
    listed(host, "shop\nblog")
    assert apply(host) == ["running"]


def test_nothing_of_others_is_touched(host):
    listed(host, "blog")
    host.boxes["mine"] = {"name": "mine", "status": "running", "workspaces": ["/elsewhere"]}
    apply(host)
    assert host.boxes["mine"]["status"] == "running"
    listed(host, "mine")
    with pytest.raises(host.m.Problem, match="other folders"):
        apply(host)
    (host.m.PROFILES / "own").mkdir()
    listed(host, "own")
    with pytest.raises(host.m.Problem, match="did not make"):
        host.m.set_agent()


def test_a_sandbox_made_again_by_hand_is_not_ours(host, monkeypatch):
    listed(host, "shop")
    apply(host)
    host.boxes["shop"]["workspaces"] = ["/elsewhere"]
    for part in ("check_running", "set_running", "set_codex", "set_sandbox"):
        with pytest.raises(host.m.Problem, match="other folders"):
            getattr(host.m, part)()
    listed(host, "")
    assert apply(host) == [] and host.boxes["shop"]["status"] == "running"
    monkeypatch.setattr("builtins.input", lambda _: "shop")
    with pytest.raises(host.m.Problem, match="not made by this module"):
        host.m.main(["delete", "shop"])
    assert "shop" in host.boxes and (host.m.PROFILES / "shop").is_dir()


def test_an_agent_of_ones_own_with_the_name_of_a_project_stays_as_it_is(host):
    (host.m.PROFILES / "shop").mkdir(parents=True)
    listed(host, "shop")
    with pytest.raises(host.m.Problem, match="did not make"):
        apply(host)
    assert not list((host.m.PROFILES / "shop").iterdir())


def test_a_missing_sandbox_is_no_successful_start(host):
    listed(host, "shop")
    with pytest.raises(host.m.Problem, match="shop has no sandbox"):
        host.m.main(["start"])


def test_only_the_right_active_include_is_ssh_access(host, monkeypatch, tmp_path):
    monkeypatch.setattr(host.m, "SSH_CONFIG", tmp_path / "ssh")
    path = host.m.SSH_INCLUDE
    for text, ready in ((f'Include "{path}"', True), (f"  include other {path}", True), (f"# Include {path}", False),
                        (f"Include {path}.old", False), (f"Include other # {path}", False), ("", False)):
        (tmp_path / "ssh").write_text(text)
        assert host.m.ssh_ready() is ready, text


def test_a_failure_that_made_nothing_owns_nothing(host, monkeypatch):
    listed(host, "shop")
    run = host.run

    def broken(*argv, **kw):
        if argv[:2] in (("sbx", "run"), ("hermes", "profile")):
            raise host.m.Problem("no network")
        return run(*argv, **kw)
    monkeypatch.setattr(host.m, "run", broken)
    for part, kind in ((host.m.set_sandbox, "sandboxes"), (host.m.set_agent, "agents")):
        with pytest.raises(host.m.Problem, match="no network"):
            part()
        assert host.m.made(kind) == []


def test_another_size_is_said_not_ignored(host):
    listed(host, "shop 1 2")
    apply(host)
    listed(host, "shop 2 2")
    with pytest.raises(host.m.Problem, match="shop has 1 CPUs and 2 GB, the list says 2 and 2.*rebuild"):
        apply(host)
    assert host.boxes["shop"]["cpus"] == 1


def test_deleting_asks_for_the_name(host, monkeypatch, capsys):
    listed(host, "shop\nblog")
    apply(host)
    with pytest.raises(host.m.Problem, match="still on the list"):
        host.m.main(["delete", "shop"])
    listed(host, "blog")
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    with pytest.raises(host.m.Problem, match="Nothing deleted"):
        host.m.main(["delete", "shop"])
    assert "shop" in host.boxes
    monkeypatch.setattr("builtins.input", lambda _: "shop")
    host.m.main(["delete", "shop"])
    assert "shop" not in host.boxes and not (host.m.PROFILES / "shop").exists() \
        and host.m.made("sandboxes") == host.m.made("agents") == ["blog"]
    monkeypatch.setattr("builtins.input", lambda _: "blog")
    host.m.main(["rebuild", "blog"])
    assert (host.m.PROFILES / "blog").is_dir() and apply(host) == ["sandbox", "codex"]


def test_sandboxes_start_with_the_daemon_and_before_hermes():
    unit = step("ai-projects", "Service that starts the sandboxes").p("content")
    assert "PartOf=proxer-sbx.service" in unit and "Before=hermes-gateway.service" in unit and "User=hermes" in unit


@pytest.mark.parametrize("machine, given, user", [
    (["docker-sandboxes"], {}, "proxer"), (["docker-sandboxes", "ai-projects"], {}, "hermes"),
    (["docker-sandboxes", "ai-projects"], {"user": "dev"}, "dev"),
])
def test_docker_sandboxes_runs_as_the_user_of_hermes(machine, given, user):
    mod, c = ctx("docker-sandboxes", given)
    c["vm"] = {**c["vm"], "machine_modules": machine}
    raw = next(s for s in mod.steps if s.get("name") == "Background service")
    unit = build_step(raw, make_env(Path(mod.path)), c, Path(mod.path)).p("content")
    assert f"User={user}\n" in unit


def test_the_set_brings_a_machine_that_can_run_vms():
    s = hub_set("ai-host")
    image = yaml.safe_load((ROOT / "images" / f"{s['images'][0]}.yaml").read_text())
    assert image["cpu"] == "host" and image["vm_defaults"]["modules"] == s["modules"]
    assert image["url"] == yaml.safe_load((ROOT / "images/ubuntu-24.04.yaml").read_text())["url"]
