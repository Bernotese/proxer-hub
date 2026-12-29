"""The script of the module ai-projects that runs the "company": projects at run time, git push and the issue webhook."""

import io
import json
import subprocess
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "modules/ai-projects/files/proxer-ai-company"


@pytest.fixture
def company(tmp_path, monkeypatch):
    monkeypatch.setenv("PROXER_COMPANY_ROOT", str(tmp_path))
    (tmp_path / "etc").mkdir()
    (tmp_path / "home/hermes/.config").mkdir(parents=True)
    (tmp_path / "home/hermes/projects/shop").mkdir(parents=True)
    shop = {"name": "shop", "cpus": 2, "memory_gb": 4}
    (tmp_path / "etc/proxer-ai-projects.base.json").write_text(json.dumps({"max_projects": 1, "projects": [shop]}))
    m = SourceFileLoader("company", str(SCRIPT)).load_module()
    m.merge()
    subprocess.run(["git", "init", "--bare", "-q", str(tmp_path / "remote/team/shop.git")], check=True)
    m.GITLAB.write_text(json.dumps({"url": (tmp_path / "remote").as_uri(), "group": "team", "token": "t"}))
    return m


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=a", "-c", "user.email=a@example.com", *args],
                   check=True, capture_output=True)


def test_limit(company):
    with pytest.raises(company.Problem, match="limit of 1"):
        company.project_create("two")


def test_keyholder_only_reaches_its_project(company):
    tools = company.handle({"method": "tools/list"}, "shop")["tools"]
    assert [t["name"] for t in tools] == ["repo_push", "merge_request_create"]
    call = {"method": "tools/call", "params": {"name": "repo_push", "arguments": {"name": "other", "branch": "a"}}}
    assert company.handle(call, "shop")["isError"]


def test_push_main_once_and_runs_nothing_of_the_folder(company, tmp_path):
    work = company.FOLDERS / "shop"
    git(work, "init", "-q", "-b", "main")
    (work / "f").write_text("1")
    git(work, "add", "f")
    git(work, "commit", "-qm", "1")
    marker = tmp_path / "ran"
    git(work, "config", "core.fsmonitor", f"touch {marker}")
    company.repo_push("shop", "main")
    assert not marker.exists()
    with pytest.raises(company.Problem, match="main exists"):
        company.repo_push("shop", "main")
    (work / ".git/objects/info").mkdir(exist_ok=True)
    (work / ".git/objects/info/alternates").write_text("/tmp\n")
    with pytest.raises(company.Problem, match="not allowed"):
        company.repo_push("shop", "main")


@pytest.mark.parametrize("labels, path, passes", [(["agent"], "team/shop", True), ([], "team/shop", False),
                                                  (["agent"], "evil/shop", False)])
def test_intake(company, monkeypatch, capsys, labels, path, passes):
    payload = {"object_kind": "issue", "project": {"path_with_namespace": path},
               "labels": [{"title": x} for x in labels], "object_attributes": {"action": "open", "iid": 1}}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    company.intake()
    assert bool(capsys.readouterr().out) == passes
