"""The modules for coding agents: Claude Code, Codex, Docker Sandboxes and Hermes Agent."""
import subprocess
from pathlib import Path

import pytest
import yaml
from proxer.engine.modules import make_env

from helpers import ROOT, hub_modules
from test_base_modules import ctx, step

AGENTS = ["claude-code", "codex", "docker-sandboxes", "hermes-agent"]


def runs(mid, name, given=None, secrets=None, **facts):
    """Does the step's ``when`` let it run?"""
    mod, c = ctx(mid, given, secrets=secrets)
    when = next(s for s in mod.steps if s.get("name") == name)["when"]
    return bool(make_env(Path(mod.path)).compile_expression(when)(**{**c, "facts": {**c["facts"], **facts}}))


def bash(script, stdin=""):
    return subprocess.run(["bash", "-c", script], input=stdin, text=True, capture_output=True)


@pytest.mark.parametrize("mid", AGENTS)
def test_loads_and_can_be_removed(mid):
    mod = hub_modules()[mid]
    assert not mod.errors and mod.category == "AI"
    raw = yaml.safe_load((ROOT / "modules" / mid / "module.yaml").read_text())
    assert raw["remove"] and raw["checks"]


@pytest.mark.parametrize("channel", ["stable", "latest"])
def test_claude_code_channel_is_url_and_suite(channel):
    s = step("claude-code", "Claude Code repository", {"channel": channel})
    assert s.p("uri").endswith(f"/apt/{channel}") and s.p("suites") == channel


@pytest.mark.parametrize("mid, name, key, good, bad", [
    ("claude-code", "Managed settings are a JSON object", "settings", '{"a": "it\'s"}', "[1]"),
    ("claude-code", "Managed settings are a JSON object", "settings", "{}", "{"),
    ("codex", "Settings are valid TOML", "config", 'a = "it\'s"', "a = = 1"),
])
def test_settings_are_checked_before_they_are_written(mid, name, key, good, bad):
    pytest.importorskip("tomllib")
    assert bash(step(mid, name, {key: good}).p("unless")).returncode == 0
    assert bash(step(mid, name, {key: bad}).p("unless")).returncode != 0


def test_codex_script_keeps_the_files_with_root():
    text = step("codex", "Install script").p("content")
    assert "TAR_OPTIONS=--no-same-owner" in text
    assert bash("bash -n", text).returncode == 0


@pytest.mark.parametrize("given, on", [({}, True), ({"version": "0.180.0"}, False), ({"auto_update": False}, False)])
def test_codex_updates_only_without_a_fixed_version(given, on):
    s = step("codex", "Update every day", given)
    assert s.p("enabled") is on and s.p("state") == ("started" if on else "stopped")


def test_sandboxes_sign_in_only_with_a_token():
    name, given, token = "Signed in to Docker", {"docker_id": "me", "user": "dev"}, {"docker_token": "p'w1234"}
    assert not runs("docker-sandboxes", name, given) and runs("docker-sandboxes", name, given, token)
    s = step("docker-sandboxes", name, given, secrets=token)
    assert "runuser -l dev" in s.p("cmd") and "p'\"'\"'w1234" in s.p("cmd")
    assert "dev" in step("docker-sandboxes", "Background service", {"user": "dev"}).p("content")


def test_sandboxes_share_the_repository_of_the_docker_module():
    mine, theirs = (step(m, "Docker repository") for m in ("docker-sandboxes", "docker"))
    assert all(mine.p(k) == theirs.p(k) for k in ("name", "uri", "key_url", "suites", "components"))


@pytest.mark.parametrize("given, secrets, stops", [
    ({}, {}, False),
    ({"webapp": "network"}, {}, True),
    ({"public_url": "https://hermes.example.com"}, {}, True),
    ({"webapp": "off", "public_url": "https://hermes.example.com"}, {}, False),
    ({"webapp": "network"}, {"webapp_password": "secret123"}, False),
])
def test_hermes_wants_a_password_when_reachable(given, secrets, stops):
    assert runs("hermes-agent", "Password for the web app is set", given, secrets) is stops


@pytest.mark.parametrize("given, memory, stops", [
    ({}, 2000, True), ({}, 3900, False), ({"webapp": "off"}, 2000, False),
])
def test_hermes_needs_memory_for_the_web_app(given, memory, stops):
    assert runs("hermes-agent", "Memory for building the web app", given, memory_mb=memory) is stops


def test_hermes_password_check(tmp_path):
    """The check compares with the scrypt hash Hermes keeps."""
    import base64
    import hashlib
    import json
    salt = b"0123456789abcdef"
    key = hashlib.scrypt(b"se'cret1", salt=salt, n=16384, r=8, p=1, dklen=32)
    stored = "scrypt$16384$8$1$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(key).decode()
    (tmp_path / "c.json").write_text(json.dumps({"username": "admin", "password_hash": stored}))
    for password, user, code in (("se'cret1", "admin", 0), ("other123", "admin", 1), ("se'cret1", "me", 1)):
        s = step("hermes-agent", "Web app password", {"webapp_user": user}, secrets={"webapp_password": password})
        text = s.p("unless").replace("/usr/local/bin/hermes config get dashboard.basic_auth --json --raw",
                                     f"cat {tmp_path / 'c.json'}")
        assert bash(text).returncode == code


@pytest.mark.parametrize("route, says", [
    ("default via 192.0.2.15 dev eth0 proto static", "192.0.2.15, is its own address"),
    ("default via 192.0.2.1 dev eth0 proto static", "Check gateway (192.0.2.1)"),
    ("", "has no IPv4 gateway"),
])
def test_hermes_says_why_github_is_out_of_reach(tmp_path, route, says):
    """The installer itself only says that it could not look up the latest release."""
    programs = {"curl": 'echo "curl: (7) Failed to connect to github.com" >&2; exit 7',
                "ip": f'case "$*" in *route*) echo "{route}" ;; *) echo "2: eth0 inet 192.0.2.15/24 scope" ;; esac'}
    for name, text in programs.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{text}\n")
        (tmp_path / name).chmod(0o755)
    r = bash(f"PATH={tmp_path}:$PATH\n" + step("hermes-agent", "Install Hermes").p("cmd"))
    assert r.returncode == 1 and "cannot reach github.com" in r.stderr and says in r.stderr
    assert "(7) Failed to connect" in r.stderr


def test_hermes_runs_nothing_of_its_own_as_root():
    """Its files belong to the user hermes: root would run whatever the agent wrote there."""
    unit = step("hermes-agent", "Update service").p("content")
    assert "User=hermes" in unit and "+/usr/bin/systemctl" in unit
    assert "User=hermes" in step("hermes-agent", "Gateway service").p("content")
    assert "exec sudo -u hermes" in step("hermes-agent", "Command hermes").p("content")
