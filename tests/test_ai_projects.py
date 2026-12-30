"""The module ai-projects (sandbox and Hermes agent per project) and the set and image around it."""
import importlib.util
import json
import re
import shutil
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from proxer.engine.modules import build_step, check_inputs, make_env, order_modules

from helpers import ROOT, hub_app, hub_modules
from test_base_modules import ctx, step

SCRIPT = ROOT / "modules/ai-projects/files/proxer-ai-projects"


class Host:
    """sbx and hermes as far as the script uses them."""

    def __init__(self, home, m):
        self.home, self.m = home, m
        self.boxes, self.rules, self.calls, self.codex = {}, [], [], set()
        self.signed_in = True
        self.secrets, self.kits, self.inside, self.keys = {}, {}, {}, {}

    def run(self, *argv, check=True, timeout=0, stdin=None):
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
            case ["sbx", "run", "-d", "--name", name, "--cpus", cpus, "--memory", mem, *kits, "claude", folder]:
                self.kits[name], self.inside[name] = kits[1::2], {}
                self.boxes[name] = {"name": name, "status": "running", "cpus": int(cpus),
                                    "memory_mib": int(mem[:-1]) * 1024, "workspaces": [folder]}
            case ["sbx", "daemon", "status"]:
                pass
            case ["sbx", "stop", name]:
                self.boxes[name]["status"] = "stopped"
            case ["sbx", "rm", "--force", name]:
                del self.boxes[name]
                self.codex.discard(name)
            case ["sbx", "secret", "ls", *_]:
                out = json.dumps({"secrets": [
                    {"scope": "global", "type": "service", "name": n,
                     "secret": "(oauth)" if v == "oauth" else "(stored)"}
                    for n, v in self.secrets.items()]})
            case ["sbx", "secret", "set", name, "--force"]:
                self.secrets[name] = stdin
            case ["sbx", "secret", "rm", name, "--force"]:
                del self.secrets[name]
            case ["sbx", "inspect", name, "--json"]:
                out = json.dumps({"kits": ["docker.io/sbx/claude", *self.kits[name]]})
            case ["sh", "-c", script, "sh", path]:
                assert "umask 077" in script
                self.m.Path(path).write_text(stdin)
            case ["sbx", "exec", name, "--", "bash", "-lc", self.m.KEYS_INSIDE]:
                has = self.inside[name]
                out = (f"claude {has['claude']}\n" if "claude" in has else "") + (
                    f"codex {'ours' if has['codex'] == self.m.PLACEHOLDER else 'other'}\n" if "codex" in has else "")
            case ["sbx", "exec", name, "--", "bash", "-lc", script] if "tee" in script:
                self.inside[name]["claude"] = re.search(r"echo '(.*)' \|", script).group(1)
            case ["sbx", "exec", name, "--", "bash", "-lc", script] if script.startswith("sudo rm"):
                del self.inside[name]["claude"]
            case ["sbx", "exec", name, "--", "bash", "-lc", script] if "codex login" in script:
                self.inside[name]["codex"] = script.split()[1]
            case ["sbx", "exec", name, "--", "bash", "-lc", "rm -f ~/.codex/auth.json"]:
                del self.inside[name]["codex"]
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
            case ["mkdir", "-p", *_, path]:
                self.m.Path(path).mkdir(parents=True, exist_ok=True)
            case ["touch", path]:
                self.m.Path(path).touch()
            case ["rm", "-rf", path]:
                shutil.rmtree(path)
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
        data.setdefault(a, {})[b] = yaml.safe_load(value) if value else ""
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
    monkeypatch.setattr(m, "BINDINGS", tmp_path / "sbx/credentials.yaml")
    h = Host(tmp_path, m)
    monkeypatch.setattr(m, "run", h.run)
    # The keys come on stdin, anew for every call
    monkeypatch.setattr(m.sys, "stdin", SimpleNamespace(isatty=lambda: False, read=lambda: json.dumps(h.keys)))
    return h


def listed(host, projects, **given):
    host.m.CONF.write_text(step("ai-projects", "List of projects", {"projects": projects, **given}).p("content"))


def apply(host):
    """The parts in the order of the module, without the one that needs systemd: those that changed something."""
    changed = []
    for part in (p for p in host.m.PARTS if p != "ssh"):
        try:
            host.m.main(["check", part])
        except host.m.Problem:
            changed.append(part)
            host.m.main(["set", part])
            host.m.main(["check", part])
    return changed


def test_the_steps_use_every_part_of_the_script_in_a_safe_order():
    mod, _ = ctx("ai-projects")
    parts = [re.search(r"set ([\w-]+)$", s["command"]["cmd"]).group(1) for s in mod.steps
             if "proxer-ai-projects set" in str(s.get("command"))]
    assert parts.index("login") == 0 and parts.index("network") < parts.index("sandbox") < parts.index("agent")
    assert parts[-1] == "size"  # what fails there keeps nothing else from being done
    # A sandbox is made with the kits for the keys there are, and what it gets inside needs Codex
    assert parts.index("model-keys") < parts.index("sandbox") < parts.index("codex") < parts.index("sandbox-keys")
    assert parts.index("agent") < parts.index("agent-keys") and parts.index("sandbox-keys") < parts.index("kits")
    source = SCRIPT.read_text()
    assert parts == re.findall(r'"([\w-]+)"', source[source.index("PARTS = ("):source.index("def main")])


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
    assert host.m.projects() == {} and apply(host) == ["network", "model-keys"]


def test_second_run_changes_nothing(host):
    listed(host, "shop\nblog 1 2", provider="openai-codex", model="some-model")
    assert apply(host) == ["network", "model-keys", "sandbox", "codex", "agent"]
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


TOKEN, API, OPENAI = "sk-ant-oat01-made-up", "sk-ant-api03-made-up", "sk-proj-made-up"


def env(host, name):
    return [x for x in (host.m.PROFILES / name / ".env").read_text().splitlines() if "_API_KEY" in x]


def test_keys_go_to_sbx_and_only_placeholders_into_the_sandbox(host):
    listed(host, "shop", provider="openai-api")
    host.keys = {"claude_token": TOKEN, "claude_api_key": API, "openai_api_key": OPENAI}
    assert apply(host) == ["network", "model-keys", "sandbox", "codex", "sandbox-keys", "agent", "agent-keys"]
    assert host.secrets == {"proxer-claude-token": TOKEN, "proxer-openai-key": OPENAI}
    assert [Path(k).name for k in host.kits["shop"]] == ["openai-key", "claude-token"]
    assert json.loads(host.inside["shop"]["claude"])["env"] == {"CLAUDE_CODE_OAUTH_TOKEN": host.m.PLACEHOLDER}
    assert host.inside["shop"]["codex"] == host.m.PLACEHOLDER
    assert env(host, "shop") == [f"OPENAI_API_KEY={OPENAI}"]
    # No command line and no mark has a key
    marks = "".join(p.read_text() for p in (host.m.MARKS / "keys").iterdir())
    assert not [k for k in (TOKEN, API, OPENAI) if k in str(host.calls) + marks + str(host.inside)]
    assert apply(host) == []


def test_a_changed_key_is_used_and_an_emptied_one_taken_away(host):
    listed(host, "shop", provider="openai-api")
    host.keys = {"claude_token": TOKEN, "openai_api_key": OPENAI}
    apply(host)
    host.keys = {"claude_token": TOKEN + "2", "openai_api_key": OPENAI + "2"}
    assert apply(host) == ["model-keys", "agent-keys"] and apply(host) == []
    assert host.secrets == {"proxer-claude-token": TOKEN + "2", "proxer-openai-key": OPENAI + "2"}
    assert env(host, "shop") == [f"OPENAI_API_KEY={OPENAI}2"]
    host.keys = {}
    assert apply(host) == ["model-keys", "sandbox-keys", "agent-keys"] and apply(host) == []
    assert host.secrets == {} and host.inside["shop"] == {} and env(host, "shop") == []
    assert host.m.made("keys") == []


def test_a_key_removed_by_hand_comes_back(host):
    listed(host, "")
    host.keys = {"openai_api_key": OPENAI}
    apply(host)
    host.secrets.clear()
    assert apply(host) == ["model-keys"] and host.secrets == {"proxer-openai-key": OPENAI}


def test_what_a_person_set_stays(host):
    listed(host, "shop", provider="anthropic")
    apply(host)
    host.secrets["anthropic"], host.inside["shop"]["codex"] = "oauth", "chatgpt"
    host.kits["shop"].append(str(host.m.KITS / "claude-key"))
    with (host.m.PROFILES / "shop/.env").open("a") as f:
        f.write("ANTHROPIC_API_KEY=by-hand\n")
    for keys in ({"claude_api_key": API, "openai_api_key": OPENAI}, {}):
        host.keys = keys
        apply(host)
        assert host.secrets["anthropic"] == "oauth" and host.inside["shop"]["codex"] == "chatgpt"
        assert env(host, "shop") == ["ANTHROPIC_API_KEY=by-hand"]


def test_an_api_key_leaves_the_login_of_sbx_alone(host):
    listed(host, "shop")
    host.secrets["anthropic"] = "by-hand"
    host.keys = {"claude_api_key": API}
    apply(host)
    assert host.secrets == {"anthropic": "by-hand", "proxer-claude-key": API}
    assert json.loads(host.inside["shop"]["claude"]) == {"apiKeyHelper": f"echo {host.m.PLACEHOLDER}"}
    host.keys = {}
    apply(host)
    assert host.secrets == {"anthropic": "by-hand"} and host.inside["shop"] == {}


def test_an_agent_only_gets_the_key_of_its_provider(host):
    listed(host, "shop\nblog")
    host.keys = {"claude_token": TOKEN, "claude_api_key": API, "openai_api_key": OPENAI}
    apply(host)
    assert env(host, "shop") == []
    host.set("shop", "model.provider", "anthropic")
    assert apply(host) == ["agent-keys"]
    assert env(host, "shop") == [f"ANTHROPIC_API_KEY={API}"] and env(host, "blog") == []
    listed(host, "blog")
    assert apply(host) == ["agent-keys", "others"] and env(host, "shop") == []


SERVER = "http://192.0.2.10:11434/v1"


def model_of(host, name):
    return yaml.safe_load((host.m.PROFILES / name / "config.yaml").read_text())["model"]


def test_the_agents_use_a_model_server_of_ones_own(host):
    listed(host, "shop", provider="anthropic", model="qwen3:8b", model_url=SERVER)
    host.keys = {"claude_api_key": API, "model_key": "server-key"}
    apply(host)
    assert model_of(host, "shop") == {"provider": "custom", "default": "qwen3:8b", "base_url": SERVER,
                                      "key_env": "PROXER_MODEL_KEY"}
    text = (host.m.PROFILES / "shop/.env").read_text()
    assert "PROXER_MODEL_KEY=server-key" in text and API not in text
    assert "server-key" not in str(host.calls) and apply(host) == []
    # Off again: nothing of it is left, and the key goes along
    listed(host, "shop", model="qwen3:8b")
    host.keys = {}
    apply(host)
    assert model_of(host, "shop") == {"provider": "auto", "default": "qwen3:8b", "base_url": "", "key_env": ""}
    assert "PROXER_MODEL_KEY" not in (host.m.PROFILES / "shop/.env").read_text() and apply(host) == []


def test_a_server_that_asks_for_no_key(host):
    """Hermes sends nothing while the variable it is told to read is empty."""
    listed(host, "shop\nblog", model="qwen3:8b", model_url=SERVER)
    apply(host)
    assert "PROXER_MODEL_KEY=none" in (host.m.PROFILES / "shop/.env").read_text() and apply(host) == []
    listed(host, "blog", model="qwen3:8b", model_url=SERVER)
    apply(host)
    assert "PROXER_MODEL_KEY" not in (host.m.PROFILES / "shop/.env").read_text()
    host.m.main(["forget-keys"])
    assert "PROXER_MODEL_KEY" not in (host.m.PROFILES / "blog/.env").read_text() and host.m.made("keys") == []


def test_a_model_server_somebody_set_in_hermes_stays(host):
    listed(host, "shop")
    apply(host)
    host.set("shop", "model.provider", "custom")
    host.set("shop", "model.base_url", SERVER)
    assert apply(host) == [] and model_of(host, "shop") == {"provider": "custom", "base_url": SERVER}


def test_the_company_asks_for_the_model_of_its_reviewer(host, capsys):
    listed(host, "", model="qwen3:8b", model_url=SERVER)
    host.m.main(["model-settings", "reviewer"])
    assert json.loads(capsys.readouterr().out) == {"model.provider": "custom", "model.default": "qwen3:8b",
                                                   "model.base_url": SERVER, "model.key_env": "PROXER_MODEL_KEY"}


@pytest.mark.parametrize("url, ok", [("http://127.0.0.1:11434/v1", True), ("https://llm.example.org/v1", True),
                                     ("", True), ("192.0.2.10:11434", False), ("http://x/v1; reboot", False)])
def test_address_of_a_model_server(url, ok):
    assert (not check_inputs(hub_modules()["ai-projects"], {"model_url": url})) is ok


def test_a_sandbox_without_the_right_kit_is_said_not_ignored(host, monkeypatch):
    listed(host, "shop")
    apply(host)
    host.keys = {"claude_token": TOKEN}
    with pytest.raises(host.m.Problem, match="shop was made without the Claude token.*rebuild"):
        apply(host)
    monkeypatch.setattr("builtins.input", lambda _: "shop")
    host.m.main(["rebuild", "shop"])
    assert apply(host) == ["sandbox", "codex", "sandbox-keys"]
    host.keys = {"claude_api_key": API}
    with pytest.raises(host.m.Problem, match="shop was made without the Claude API key"):
        apply(host)
    host.kits["shop"] = []  # as version 1.0.0 made it
    host.keys = {"openai_api_key": OPENAI}
    with pytest.raises(host.m.Problem, match="shop was made without the OpenAI API key"):
        apply(host)


def test_bindings_of_a_person_stay(host):
    host.m.BINDINGS.parent.mkdir()
    host.m.BINDINGS.write_text("bindings:\n  github: {apiKey: {domains: [api.github.com]}}\nother: 1\n")
    listed(host, "")
    apply(host)
    data = yaml.safe_load(host.m.BINDINGS.read_text())
    assert data["other"] == 1 and set(data["bindings"]) == {
        "github", "proxer-claude-token", "proxer-claude-key", "proxer-openai-key"}


def test_a_stop_while_a_key_is_replaced_forgets_nothing(host, monkeypatch):
    listed(host, "shop", provider="openai-api")
    host.keys = {"openai_api_key": OPENAI}
    apply(host)
    write = host.m.write

    def stopped(path, text):
        if path.name == ".env":
            raise host.m.Problem("stopped")
        write(path, text)
    monkeypatch.setattr(host.m, "write", stopped)
    host.keys = {"openai_api_key": OPENAI + "2"}
    with pytest.raises(host.m.Problem, match="stopped"):
        apply(host)
    monkeypatch.setattr(host.m, "write", write)
    assert apply(host) == ["agent-keys"] and env(host, "shop") == [f"OPENAI_API_KEY={OPENAI}2"]


def test_a_key_entered_in_hermes_in_between_stays(host, monkeypatch):
    listed(host, "shop", provider="openai-api")
    apply(host)
    todo = [("shop", "OPENAI_API_KEY", OPENAI)]
    (host.m.PROFILES / "shop/.env").write_text("OPENAI_API_KEY=by-hand\n")
    monkeypatch.setattr(host.m, "agent_keys", lambda _: todo)
    host.m.set_agent_keys({"openai_api_key": OPENAI})
    assert env(host, "shop") == ["OPENAI_API_KEY=by-hand"] and host.m.made("keys") == []


def test_removing_the_module_takes_its_keys_along(host, monkeypatch):
    monkeypatch.setattr(host.m.shutil, "which", lambda _: "/usr/bin/sbx")
    listed(host, "shop\nblog\nold", provider="openai-api")
    host.keys = {"claude_token": TOKEN, "openai_api_key": OPENAI}
    apply(host)
    listed(host, "shop\nblog", provider="openai-api")
    apply(host)
    host.secrets["github"], host.boxes["blog"]["status"] = "by-hand", "stopped"
    host.m.main(["forget-keys"])
    assert host.secrets == {"github": "by-hand"} and host.inside == {"shop": {}, "blog": {}, "old": {}}
    assert env(host, "shop") == [] and host.m.made("keys") == []
    # A stopped one was only started for it
    assert [c[2] for c in host.calls if c[:2] == ["sbx", "stop"]][-2:] == ["blog", "old"]
    mod, _ = ctx("ai-projects")
    assert "forget-keys" in mod.remove[0]["command"]["cmd"]  # while the script is still there


def test_a_removal_that_was_stopped_goes_on(host, monkeypatch):
    monkeypatch.setattr(host.m.shutil, "which", lambda _: "/usr/bin/sbx")
    listed(host, "shop")
    host.keys = {"claude_token": TOKEN}
    apply(host)
    inside = host.m.sandbox_keys

    def stopped(*_, **__):
        raise host.m.Problem("stopped")
    monkeypatch.setattr(host.m, "sandbox_keys", stopped)
    with pytest.raises(host.m.Problem, match="stopped"):
        host.m.main(["forget-keys"])
    assert host.m.made("keys")  # what the module asks before it runs this
    monkeypatch.setattr(host.m, "sandbox_keys", inside)
    host.m.main(["forget-keys"])
    assert host.secrets == {} and host.inside["shop"] == {} and not host.m.made("keys")


def test_removing_works_without_sbx(host, monkeypatch):
    listed(host, "shop", provider="openai-api")
    host.keys = {"openai_api_key": OPENAI}
    apply(host)
    monkeypatch.setattr(host.m.shutil, "which", lambda _: None)
    host.calls.clear()
    host.m.main(["forget-keys"])
    assert env(host, "shop") == [] and host.m.made("keys") == [] and not [c for c in host.calls if c[0] == "sbx"]


def test_the_keys_reach_the_script_on_stdin_only():
    given = {"claude_token": "sk-ant-oat01-it's; false", "openai_api_key": None}
    for name in ("Keys for the sandboxes", "Keys for the Hermes agents"):
        s = step("ai-projects", name, given)
        for line in (s.p("cmd"), s.p("unless")):
            assert subprocess.run(["bash", "-n"], input=line, text=True).returncode == 0
            left, right = line.split(" | proxer-ai-projects ")
            shown = subprocess.run(["bash", "-c", left], capture_output=True, text=True).stdout
            assert json.loads(shown)["claude_token"] == given["claude_token"] and "sk-" not in right


@pytest.mark.parametrize("key, value, ok", [
    ("claude_token", "sk-ant-oat01-Ab_c-9", True), ("claude_token", "sk-ant-api03-Ab_c-9", False),
    ("claude_api_key", "sk-ant-api03-Ab_c-9", True), ("claude_api_key", "sk-ant-oat01-Ab_c-9", False),
    ("openai_api_key", "sk-proj-Ab_c-9", True), ("openai_api_key", '{"tokens": {}}', False),
])
def test_a_key_in_the_wrong_field_is_refused(key, value, ok):
    assert (not check_inputs(hub_modules()["ai-projects"], {key: value})) is ok


@pytest.mark.parametrize("name, service, domain", [
    ("Kit for the Claude token", "proxer-claude-token", "api.anthropic.com"),
    ("Kit for the Claude API key", "proxer-claude-key", "api.anthropic.com"),
    ("Kit for the OpenAI key", "proxer-openai-key", "api.openai.com")])
def test_a_kit_sends_its_key_to_one_host_only(host, name, service, domain):
    s = step("ai-projects", name)
    network, credential = (c["config"] for c in yaml.safe_load(s.p("content"))["capabilities"])
    assert network["runtime"]["allow"] == [{"hosts": [domain]}]
    assert credential["service"] == service and credential["apiKey"]["proxyManaged"] is True
    assert [i["domain"] for i in credential["apiKey"]["inject"]] == [domain]
    assert host.m.bindings()[0]["bindings"][service] == {"apiKey": {"domains": [domain]}}
    assert Path(s.p("dest")) == host.m.KITS / service.removeprefix("proxer-") / "spec.yaml"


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


# --- the app set and its image ----------------------------------------------------------------------
DOCKER = {"stored": ("docker_token",), "docker_id": "janedoe"}


def test_the_app_is_all_three_modules():
    found, errors = hub_app("ai-host", **DOCKER)
    keys = [m.key for m in found.modules]
    assert errors == [] and keys == ["docker-sandboxes", "hermes-agent", "ai-projects"] and not found.shared
    assert order_modules(keys[::-1], hub_modules())[1] == []
    assert all(hub_modules()[k].remove for k in keys)
    boxes, hermes, projects = (m.inputs for m in found.modules)
    assert boxes["docker_id"] == "janedoe" and boxes["docker_token"] == "${secret:inputs/_app.ai-host/docker_token}"
    assert hermes["webapp"] == "network" and hermes["port"] == 9120 and hermes["public_url"] == ""
    assert hermes["webapp_password"].startswith("${secret:inputs/_app.ai-host/webapp_password|generate,")
    assert projects["claude_token"] == projects["claude_api_key"] == projects["openai_api_key"] == ""


def test_the_app_with_answers_and_an_address():
    found, errors = hub_app(
        "ai-host", ("docker_token", "claude_token"),
        {"name": "ai.example.com", "proxy": "npm", "certificate": "certs/wildcard"}, docker_id="janedoe",
        projects="webshop 4 8\nblog", port=9200, trusted_proxies=["10.0.0.2"], provider="anthropic")
    boxes, hermes, projects = (m.inputs for m in found.modules)
    assert errors == [] and hermes["public_url"] == "https://ai.example.com"
    assert hermes["port"] == 9200 and hermes["trusted_proxies"] == ["10.0.0.2"]
    assert projects["projects"] == "webshop 4 8\nblog" and projects["provider"] == "anthropic"
    assert projects["model_url"] == projects["model_key"] == ""
    assert projects["claude_token"] == "${secret:inputs/_app.ai-host/claude_token}" and projects["openai_api_key"] == ""


def test_the_app_wants_a_docker_account_and_good_answers():
    errors = "\n".join(hub_app("ai-host")[1])
    assert "Docker ID is required" in errors and "Docker access token is required" in errors
    assert hub_app("ai-host", **DOCKER, projects="Web Shop")[1]
    assert hub_app("ai-host", **DOCKER, claude_token="sk-ant-api03-abcdefgh")[1]  # a key is no token


def test_the_image_for_the_app():
    """CPU type host and enough of everything, but no modules: with them in the machine's list the app is refused."""
    image = yaml.safe_load((ROOT / "images/ubuntu-24.04-ai-host.yaml").read_text())
    machine = yaml.safe_load((ROOT / "app-sets/ai-host/set.yaml").read_text())["machine"]
    assert image["cpu"] == "host" and image["vm_defaults"] == {
        "cores": machine["cores"], "memory_mb": machine["memory_mb"], "disk_gb": machine["root_gb"]}
    assert image["url"] == yaml.safe_load((ROOT / "images/ubuntu-24.04.yaml").read_text())["url"]
