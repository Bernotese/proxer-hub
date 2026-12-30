"""The GitLab MCP server of the module ai-projects: scope, git push and merging."""

import json
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "modules/ai-projects/files/proxer-ai-gitlab"


@pytest.fixture
def gitlab(tmp_path, monkeypatch):
    monkeypatch.setenv("PROXER_AI_ROOT", str(tmp_path))
    (tmp_path / "etc").mkdir()
    (tmp_path / "home/hermes/.config").mkdir(parents=True)
    (tmp_path / "home/hermes/projects/shop").mkdir(parents=True)
    (tmp_path / "etc/proxer-ai-projects.json").write_text(json.dumps({"projects": [{"name": "shop"}]}))
    m = SourceFileLoader("ai_gitlab", str(SCRIPT)).load_module()
    subprocess.run(["git", "init", "--bare", "-q", str(tmp_path / "remote/team/shop.git")], check=True)
    m.CONF.write_text(json.dumps({"url": (tmp_path / "remote").as_uri(), "group": "team", "token": "t"}))
    return m


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=a", "-c", "user.email=a@example.com", *args],
                   check=True, capture_output=True)


def test_an_agent_cannot_name_another_project(gitlab):
    call = {"method": "tools/call", "params": {"name": "repo_push", "arguments": {"project": "x", "branch": "a"}}}
    assert gitlab.handle(call, "shop")["isError"]


def test_push_main_once_and_runs_nothing_of_the_folder(gitlab, tmp_path):
    work = gitlab.FOLDERS / "shop"
    git(work, "init", "-q", "-b", "main")
    (work / "f").write_text("1")
    git(work, "add", "f")
    git(work, "commit", "-qm", "1")
    marker = tmp_path / "ran"
    git(work, "config", "core.fsmonitor", f"touch {marker}")
    gitlab.repo_push("shop", "main")
    assert not marker.exists()
    with pytest.raises(gitlab.Problem, match="main exists"):
        gitlab.repo_push("shop", "main")
    (work / ".git/objects/info").mkdir(exist_ok=True)
    (work / ".git/objects/info/alternates").write_text("/tmp\n")
    with pytest.raises(gitlab.Problem, match="not allowed"):
        gitlab.repo_push("shop", "main")


def test_merge_only_what_was_seen(gitlab, monkeypatch):
    mr = {"state": "opened", "target_branch": "main", "sha": "a", "web_url": "u", "head_pipeline": None}
    sent, big = [], [True]

    def api(method, path, body=None):
        if method == "PUT":
            sent.append(body["sha"])
        return [{"old_path": "f", "new_path": "f", "diff": "+1", "too_large": big[0]}] if "diffs" in path else mr

    monkeypatch.setattr(gitlab, "api", api)
    with pytest.raises(gitlab.Problem, match="changed"):
        gitlab.merge_request_merge("shop", 1, "old")
    with pytest.raises(gitlab.Problem, match="too big"):
        gitlab.merge_request_merge("shop", 1, "a")
    big[0] = False
    gitlab.merge_request_merge("shop", 1, "a")
    assert sent == ["a"]


@pytest.fixture
def hermes(gitlab, monkeypatch):
    """The settings of the Hermes agents: {(profile, key): value}."""
    (gitlab.HOME / ".hermes/profiles/shop").mkdir(parents=True)
    have = {}
    monkeypatch.setattr(gitlab, "config_has", lambda p, k, v: have.get((p, k)) == v)
    monkeypatch.setattr(gitlab, "config_set", lambda p, k, v: have.__setitem__((p, k), v))
    return have


def test_tools_go_when_the_access_is_taken_away(gitlab, hermes):
    gitlab.setup()
    gitlab.check()
    assert hermes["shop", "mcp_servers.gitlab.args"] == ["mcp", "shop"]
    gitlab.CONF.write_text(json.dumps({"url": "", "group": "", "token": ""}))
    with pytest.raises(gitlab.Problem, match="differs"):
        gitlab.check()
    gitlab.setup()
    gitlab.check()
    assert hermes["shop", "mcp_servers.gitlab.enabled"] is False


def test_the_company_of_version_1_is_switched_off_once(gitlab, hermes):
    skills = [gitlab.HOME / ".hermes/skills/company-ceo", gitlab.HOME / ".hermes/profiles/shop/skills/keyholder"]
    own = gitlab.HOME / ".hermes/skills/mine"
    for folder in (*skills, own, gitlab.OLD.parent):
        folder.mkdir(parents=True)
    gitlab.OLD.touch()
    hermes["default", "mcp_servers.company.enabled"] = hermes["shop", "mcp_servers.company.enabled"] = True
    with pytest.raises(gitlab.Problem, match="version 1"):
        gitlab.check()
    gitlab.setup()
    assert not any(f.exists() for f in skills) and own.is_dir()
    assert hermes["default", "mcp_servers.company.enabled"] is hermes["shop", "mcp_servers.company.enabled"] is False
    gitlab.OLD.unlink()  # the module's next step
    gitlab.check()
