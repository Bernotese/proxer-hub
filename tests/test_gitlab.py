"""The modules gitlab-ce and gitlab-runner, and the app set that puts them on one machine."""
import json
import re
import shutil
import subprocess
import tomllib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs

import pytest
from proxer.engine.modules import make_env, order_modules, render_checks, render_value, vm_context
from proxer.models import VM
from test_ai_agents import bash, runs

from helpers import ROOT, hub_app, hub_modules
from test_base_modules import ctx, render, step

PIN = ROOT / "modules/gitlab-ce/files/proxer-gitlab-pin"


# --- the app set ------------------------------------------------------------------------------------
PROXY = {"name": "git.example.com", "proxy": "npm"}


def test_the_app_puts_gitlab_before_the_runner():
    found, errors = hub_app("gitlab")
    assert errors == [] and [p.module.id for p in found.shared] == ["docker"]
    keys = [m.key for m in found.modules]
    assert keys == ["gitlab-ce", "gitlab-runner"]  # their own ids, no copies: neither can be there twice
    assert order_modules([*keys[::-1], "docker"], hub_modules()) == (["docker", "gitlab-ce", "gitlab-runner"], [])
    assert all(hub_modules()[k].remove for k in keys)


@pytest.mark.parametrize("address, url", [
    (None, ""), ({"name": "git.example.com"}, "http://git.example.com"), (PROXY, "http://git.example.com"),
    ({**PROXY, "certificate": "certs/wildcard"}, "https://git.example.com"),
])
def test_gitlab_listens_where_the_app_says(address, url):
    """Port 80 of the machine is what the set publishes: to it the proxy sends, there GitLab listens and is asked."""
    found, errors = hub_app("gitlab", address=address)
    inputs = found.on("web01")[0].inputs
    assert errors == [] and inputs["external_url"] == url
    rb = render("gitlab-ce", "proxer.rb.j2", inputs)
    assert f"external_url '{url or 'http://10.0.0.5'}'" in rb
    assert ("['listen_port'] = 80\n" in rb and "['listen_https'] = false" in rb) == url.startswith("https://")
    assert step("gitlab-ce", "Address for programs on this machine", inputs).p("content") in (
        "http://10.0.0.5", "http://10.0.0.5:80")
    check = render_checks(hub_modules()["gitlab-ce"], inputs, ctx("gitlab-ce", inputs)[1]["vm"], {})[0][0]
    assert check["target"] == (
        "http://127.0.0.1:80/users/sign_in" if url.startswith("https://") else f"{url or 'http://10.0.0.5'}/users/sign_in")


def test_the_answers_reach_the_modules():
    found, errors = hub_app("gitlab", root_email="jane@example.org", sign_up=True, trusted_proxies=["10.0.0.2"],
                            ci_jobs=4, ci_privileged=True, ssh_host="ssh.example.org")
    gitlab, runner = (m.inputs for m in found.modules)
    assert errors == [] and gitlab["sign_up"] is True and gitlab["trusted_proxies"] == ["10.0.0.2"]
    assert gitlab["root_email"] == "jane@example.org" and gitlab["ssh_host"] == "ssh.example.org"
    assert runner == {"concurrent": 4, "privileged": True}
    assert hub_app("gitlab", root_email="jane")[1] and hub_app("gitlab", trusted_proxies=["proxy.lab"])[1]


def test_the_generated_password_is_one_gitlab_accepts():
    ref = hub_app("gitlab")[0].modules[0].inputs["root_password"]
    assert ref == "${secret:inputs/_app.gitlab/root_password|generate,length=64,charset=hex}"
    letters = set("0123456789abcdef")
    assert not any(set(w) <= letters for w in ("gitlab", "devops", "root", "administrator", "admin", "example"))
    guard = step("gitlab-ce", "Password of root is long enough", {"root_email": "feed@example.org"},
                 secrets={"root_password": "feed" * 16}).p("unless")  # a part of the mail address can be hex
    assert bash(guard).returncode == 0


# A proxy does not forward SSH, so the name of the address is of no use there
@pytest.mark.parametrize("given, host", [({}, None), ({"ssh_host": "machine"}, "10.0.0.5"),
                                         ({"ssh_host": "ssh.lab"}, "ssh.lab")])
def test_host_for_git_over_ssh(given, host):
    rb = render("gitlab-ce", "proxer.rb.j2", {"external_url": "https://git.example.com", **given})
    assert (f"gitlab_rails['gitlab_ssh_host'] = '{host}'\n" in rb) if host else "gitlab_ssh_host" not in rb
    assert hub_app("gitlab", address=PROXY)[0].modules[0].inputs["ssh_host"] == "machine"


# --- gitlab-ce --------------------------------------------------------------------------------------
def test_settings_without_any_answer():
    rb = render("gitlab-ce", "proxer.rb.j2")
    assert "external_url 'http://10.0.0.5'" in rb and "letsencrypt['enable'] = false" in rb
    assert "ssh_port'] = 22" in rb and "puma['worker_processes'] = 0" in rb  # 2 GB in the test facts
    assert "listen_https" not in rb and "registry" not in rb and "kernel" not in rb


def test_settings_behind_a_reverse_proxy():
    rb = render("gitlab-ce", "proxer.rb.j2", {
        "external_url": "https://git.example.com", "http_port": 8080, "trusted_proxies": ["10.0.0.2", "10.1.0.0/24"],
        "registry_url": "https://reg.example.com", "memory": "full",
        "extra_config": "gitlab_rails['time_zone'] = 'UTC'"})
    assert "gitlab_rails['nginx']['listen_port'] = 8080" in rb and "gitlab_rails['nginx']['listen_https'] = false" in rb
    assert "['10.0.0.2', '10.1.0.0/24']" in rb and "registry['nginx']['listen_port'] = 5050" in rb
    assert "puma" not in rb and rb.rstrip().endswith("gitlab_rails['time_zone'] = 'UTC'")


def test_settings_with_own_certificate():
    rb = render("gitlab-ce", "proxer.rb.j2", {"external_url": "https://git.example.com", "certificate": "/c.pem",
                                              "certificate_key": "/k.pem"})
    assert "['ssl_certificate'] = '/c.pem'" in rb and "['ssl_certificate_key'] = '/k.pem'" in rb
    assert "listen_https" not in rb


def test_the_password_is_not_in_the_settings():
    assert "s3cret-pass" not in render("gitlab-ce", "proxer.rb.j2", secrets={"root_password": "s3cret-pass"})


def test_a_container_keeps_the_kernel_settings():
    vm = VM(name="web01", type="container")
    assert "modify_kernel_parameters'] = false" in render("gitlab-ce", "proxer.rb.j2", vm=vm)


@pytest.mark.skipif(not shutil.which("ruby"), reason="needs ruby")
def test_settings_are_ruby():
    rb = render("gitlab-ce", "proxer.rb.j2", {"external_url": "https://git.lab", "trusted_proxies": ["10.0.0.2"]})
    assert subprocess.run(["ruby", "-c"], input=rb, text=True, capture_output=True).returncode == 0


@pytest.mark.parametrize("given, internal", [
    ({}, "http://10.0.0.5"),
    ({"external_url": "http://git.lab:8929"}, "http://10.0.0.5:8929"),
    ({"external_url": "https://git.lab"}, "http://10.0.0.5:80"),
    ({"external_url": "https://git.lab", "certificate": "/c.pem", "certificate_key": "/k.pem"}, "https://git.lab"),
])
def test_address_for_the_runner(given, internal):
    assert step("gitlab-ce", "Address for programs on this machine", given).p("content") == internal


@pytest.mark.parametrize("password, good", [
    ("correct-horse-9", True), ("it's $fine` 42", True), ("short12", False), ("MyGitLab2026", False),
    ("xxRoot1234", False), ("jane-doe-77", False), ("gitlab" * 11, True),
])
def test_password_of_root(password, good):
    s = step("gitlab-ce", "Password of root is long enough", {"root_email": "jane@example.org"},
             secrets={"root_password": password})
    assert (bash(s.p("unless")).returncode == 0) is good


@pytest.mark.parametrize("given, ports", [
    ({}, [80]), ({"external_url": "http://git.lab:8080"}, [8080]), ({"external_url": "http://git.lab"}, [80]),
    ({"external_url": "https://git.lab:8443", "http_port": 8929, "registry_url": "https://r.lab"}, [8929, 5050]),
    ({"external_url": "https://git.lab:8080", "certificate": "/c", "certificate_key": "/k", "http_port": 8060,
      "registry_url": "https://r.lab"}, [8080, 80]),
    ({"registry_url": "http://r.lab:5000", "registry_port": 1}, [80, 5000]),
])
def test_ports_that_are_looked_at(given, ports):
    mod, c = ctx("gitlab-ce", given)
    raw = next(s for s in mod.steps if s["name"] == "Ports are not taken by GitLab itself")
    assert render_value(make_env(Path(mod.path)), raw["loop"], c) == ports


def pins(tmp_path, version, unfinished="0", newest="19.4.0-ce.0"):
    """The versions apt may install, as the script writes them down."""
    (tmp_path / "bin").mkdir(exist_ok=True)
    for name, text in {"dpkg-query": f"echo 'installed {version}'" if version else "exit 1",
                       "apt-cache": f"echo ' gitlab-ce | {newest} | https://packages.gitlab.com'",
                       "gitlab-psql": f"echo {unfinished}" if unfinished else "exit 1"}.items():
        (tmp_path / "bin" / name).write_text(f"#!/bin/sh\n{text}\n")
        (tmp_path / "bin" / name).chmod(0o755)
    prefs = tmp_path / "prefs"
    r = bash(f"PATH={tmp_path}/bin:$PATH PREFS={prefs} DATA_VERSION={tmp_path}/VERSION bash {PIN}")
    assert r.returncode == 0, r.stderr
    if not prefs.exists():
        return None
    text = prefs.read_text()
    assert text.endswith("Pin: version *\nPin-Priority: -1\n")
    return re.findall(r"version (\S+)\.\*\nPin-Priority: 500", text)


@pytest.mark.parametrize("version, unfinished, allowed", [
    ("19.7.0-ce.0", "0", ["19.7", "19.8"]),
    ("19.8.3-ce.0", "0", ["19.8", "19.9", "19.10", "19.11"]),
    ("19.0.1-ce.0", "0", ["19.0", "19.1", "19.2"]),
    ("19.11.2-ce.0", "0", ["19.11", "19.12", "20.0", "20.1", "20.2"]),
    ("19.7.0-ce.0", "2", ["19.7"]),
    ("19.7.0-ce.0", "", ["19.7"]),
    ("", "0", None),
])
def test_upgrade_path(tmp_path, version, unfinished, allowed):
    assert pins(tmp_path, version, unfinished) == allowed


def test_a_stop_means_its_latest_patch(tmp_path):
    assert pins(tmp_path, "19.8.1-ce.0", newest="19.8.10-ce.0") == ["19.8"]
    assert pins(tmp_path, "19.8.10-ce.0", newest="19.8.10-ce.0") == ["19.8", "19.9", "19.10", "19.11"]
    assert pins(tmp_path, "19.8.10-ce.0", newest="19.9.0-ce.0") == ["19.8", "19.9", "19.10", "19.11"]


def test_upgrade_path_follows_the_data_when_the_package_is_gone(tmp_path):
    (tmp_path / "VERSION").write_text("19.7.0\n")
    assert pins(tmp_path, "", "") == ["19.7"]


# --- gitlab-runner ----------------------------------------------------------------------------------
def test_config_is_toml():
    given = {"name": 'my "runner"', "volumes": ["/srv/a:/b:ro"], "extra_hosts": ["git.lab:10.0.0.9"], "concurrent": 3,
             "ca_file": "/ca.pem"}
    conf = tomllib.loads(render("gitlab-runner", "config.toml.j2", given))
    runner = conf["runners"][0]
    assert conf["concurrent"] == 3 and runner["name"] == 'my "runner"' and runner["tls-ca-file"] == "/ca.pem"
    assert runner["docker"] == {"image": "debian:13-slim", "privileged": False, "volumes": ["/cache", "/srv/a:/b:ro"],
                                "extra_hosts": ["git.lab:10.0.0.9"]}
    assert "docker" not in tomllib.loads(render("gitlab-runner", "config.toml.j2", {"executor": "shell"}))["runners"][0]


@pytest.mark.parametrize("given, secrets, with_gitlab, stops", [
    ({}, {}, True, False),
    ({}, {}, False, True),
    ({"url": "https://git.lab"}, {}, True, True),
    ({}, {"token": "glrt-abc123"}, True, True),
    ({"url": "https://git.lab"}, {"token": "glrt-abc123"}, False, False),
])
def test_address_and_token_go_together(given, secrets, with_gitlab, stops, monkeypatch):
    ids = ["gitlab-ce", "gitlab-runner"] if with_gitlab else ["gitlab-runner"]
    monkeypatch.setattr("helpers.vm_context", lambda vm, ip, macs, _: vm_context(vm, ip, macs, ids))
    assert runs("gitlab-runner", "GitLab and token", given, secrets) is stops


@pytest.mark.parametrize("token, good", [("glrt-t1_aB3.01-x", True), ("GR1348941abcdef", False), ("glrt-a b", False)])
def test_only_authentication_tokens(token, good):
    s = step("gitlab-runner", "Token is a runner authentication token", secrets={"token": token})
    assert (bash(s.p("unless")).returncode == 0) is good


class GitLab:
    """The runner API of a GitLab, and the command gitlab-rails that creates runners in it."""

    def __init__(self, folder):
        self.tokens, self.deleted, self.folder, self.up = {"glrt-given"}, [], folder, True
        gitlab = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self):
                form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode())
                token = form.get("token", [""])[0]
                known = token in gitlab.known()
                if not gitlab.up:
                    code = 502
                elif self.command == "GET":
                    code = 200
                elif self.command == "DELETE":
                    gitlab.deleted.append((self.path, token))
                    code = 204 if known else 403
                else:
                    code = 200 if known else 403
                self.send_response(code)
                self.end_headers()

            do_GET = do_POST = do_DELETE = answer

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        (folder / "bin").mkdir()
        rails = folder / "bin" / "gitlab-rails"
        rails.write_text(f"""#!/bin/bash
script=$(cat); printf '%s\\n' "$script" >> {folder}/rails.log
old=$(printf '%s\\n' "$script" | sed -n "s/^token = '\\(.*\\)'$/\\1/p")
[ -n "$old" ] || {{ old=glrt-made$RANDOM; echo $old >> {folder}/made; }}
echo "proxer-token=$old"
""")
        rails.chmod(0o755)

    def made(self):
        f = self.folder / "made"
        return f.read_text().split() if f.exists() else []

    def known(self):
        return self.tokens | set(self.made())


@pytest.fixture
def gitlab(tmp_path):
    g = GitLab(tmp_path)
    yield g
    g.server.shutdown()


@pytest.fixture
def runner(tmp_path, gitlab):
    """runner(what, inputs, token) writes the files of the module and calls its script."""
    folder = tmp_path / "etc"
    (folder / "proxer").mkdir(parents=True)
    (tmp_path / "url").write_text(gitlab.url + "\n")

    def call(what, given=None, token=""):
        given, secrets = dict(given or {}), {"token": token} if token else {}
        if token:
            given["url"] = gitlab.url
        own = folder / "proxer"
        own.mkdir(exist_ok=True)
        (own / "config.toml.in").write_text(render("gitlab-runner", "config.toml.j2", given, secrets=secrets))
        (own / "runner.json").write_text(step("gitlab-runner", "Runner in GitLab", given).p("content"))
        script = tmp_path / "helper"
        script.write_text(render("gitlab-runner", "helper.sh.j2", given, secrets=secrets))
        r = bash(f"export PATH={tmp_path}/bin:$PATH PROXER_RUNNER_DIR={folder} PROXER_GITLAB_URL={tmp_path}/url\n"
                 f"export PROXER_TRIES=1\n"
                 f"sleep() {{ :; }}; export -f sleep\nprintf %s '{token}' | bash {script} {what}")
        assert "glrt-" not in r.stdout + r.stderr
        return r

    call.config = folder / "config.toml"
    call.token = lambda: tomllib.loads(call.config.read_text())["runners"][0]["token"]
    return call


def test_local_runner_is_created_once(runner, gitlab):
    assert runner("ready").returncode != 0
    r = runner("apply")
    assert r.returncode == 0, r.stderr
    assert runner("ready").returncode == 0 and gitlab.made() == [runner.token()]
    entry = tomllib.loads(runner.config.read_text())["runners"][0]
    assert entry["url"] == entry["clone_url"] == gitlab.url
    # other settings: the same runner goes on
    assert runner("ready", {"concurrent": 5}).returncode != 0
    assert runner("apply", {"concurrent": 5}).returncode == 0 and len(gitlab.made()) == 1
    # other tags: changed in GitLab
    assert runner("ready", {"concurrent": 5, "tags": ["it's"]}).returncode != 0
    assert runner("apply", {"concurrent": 5, "tags": ["it's"]}).returncode == 0 and len(gitlab.made()) == 1
    assert runner("ready", {"concurrent": 5, "tags": ["it's"]}).returncode == 0


def test_local_runner_deleted_in_gitlab_comes_back(runner, gitlab):
    runner("apply")
    old = runner.token()
    (gitlab.folder / "made").write_text("")
    assert runner("ready").returncode != 0 and runner("apply").returncode == 0
    assert runner.token() != old and runner("ready").returncode == 0


def test_no_second_runner_while_gitlab_is_down(runner, gitlab):
    runner("apply")
    gitlab.up = False
    r = runner("apply")
    assert r.returncode != 0 and "does not answer" in r.stderr and len(gitlab.made()) == 1


def test_runner_with_a_token(runner, gitlab):
    assert runner("apply", token="glrt-given").returncode == 0 and runner.token() == "glrt-given"
    assert runner("ready", token="glrt-given").returncode == 0 and not gitlab.made()
    r = runner("apply", token="glrt-unknown")
    assert r.returncode != 0 and "does not know this token" in r.stderr and runner.token() == "glrt-given"
    # a token GitLab replaced because it ran out: the runner wrote the new one into config.toml
    gitlab.tokens = {"glrt-rotated"}
    runner.config.write_text(runner.config.read_text().replace("glrt-given", "glrt-rotated"))
    assert runner("ready", token="glrt-given").returncode == 0


def test_a_runner_of_somebody_else_stays(runner, gitlab):
    text = '[[runners]]\n  name = "mine"\n  token = "glrt-given"\n'
    runner.config.write_text(text)
    assert runner("ready").returncode != 0
    r = runner("apply")
    assert r.returncode != 0 and "did not set up" in r.stderr
    assert runner("forget").returncode == 0
    assert runner.config.read_text() == text and not gitlab.deleted and not gitlab.made()


def test_a_runner_added_by_hand_stays(runner, gitlab):
    runner("apply")
    token = runner.token()
    with runner.config.open("a") as f:
        f.write('[[runners]]\n  name = "mine"\n  token = "other"\n')
    text = runner.config.read_text()
    assert runner("ready").returncode != 0 and "did not set up" in runner("apply").stderr
    assert runner("forget").returncode == 0
    assert runner.config.read_text() == text and gitlab.deleted == [("/api/v4/runners", token)]


def test_from_the_local_gitlab_to_another_one(runner, gitlab):
    runner("apply")
    token = runner.token()
    assert runner("apply", token="glrt-given").returncode == 0 and runner.token() == "glrt-given"
    assert gitlab.deleted == [("/api/v4/runners", token)]
    # and only the entry of this machine goes from there
    runner("forget", token="glrt-given")
    assert gitlab.deleted[1:] == [("/api/v4/runners/managers", "glrt-given")]


def test_signing_off(runner, gitlab):
    runner("apply")
    token = runner.token()
    assert runner("forget").returncode == 0
    assert gitlab.deleted == [("/api/v4/runners", token)] and not runner.config.exists()
    runner("apply", token="glrt-given")
    assert runner("forget").returncode == 0
    assert gitlab.deleted[1:] == [("/api/v4/runners/managers", "glrt-given")]


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="needs shellcheck")
def test_scripts_pass_shellcheck(tmp_path):
    helper = tmp_path / "helper.sh"
    helper.write_text(render("gitlab-runner", "helper.sh.j2"))
    r = subprocess.run(["shellcheck", "-e", "SC2157,SC2078,SC2194", str(PIN), str(helper)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_runner_settings_are_json():
    s = step("gitlab-runner", "Runner in GitLab", {"tags": ["a", "b"], "run_untagged": False})
    assert json.loads(s.p("content")) == {"description": "web01", "tag_list": ["a", "b"], "run_untagged": False}
