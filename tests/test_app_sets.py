"""The app sets: what every choice gives, what the hub refuses, and what the index says about them."""
import json
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml
from proxer.engine.appsets import compose_services, example
from proxer.engine.appsets import load_set as load_from_workspace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import hub  # noqa: E402

SETS = [d.name for d in hub.app_set_dirs()]


def compose_of(sid: str, tmp_path: Path, use: str | None = None, **changes) -> dict:
    """The compose file of a set with its default answers, with ``changes`` to these."""
    found = hub.load_app_set(ROOT / "app-sets" / sid, tmp_path)
    for key, value in changes.items():
        found.spec.ask[key].default = value
    app = next(m for m in example(found.spec, Path(found.path), use).modules if m.id == "compose-app")
    return yaml.safe_load(app.inputs["compose"]) | {"env": app.inputs["env"]}


@pytest.mark.parametrize("sid", SETS)
def test_readme_is_up_to_date(sid):
    folder = ROOT / "app-sets" / sid
    assert (folder / "README.md").read_text() == hub.app_set_readme(folder), f"python tools/hub.py readme {sid}"


@pytest.mark.parametrize("sid", SETS)
def test_containers_name_what_they_use(sid, tmp_path):
    """Every volume is declared, every ${NAME} is in .env, no container has more rights than usual."""
    found = hub.load_app_set(ROOT / "app-sets" / sid, tmp_path)
    for use in hub.database_choices(found.spec):
        c = compose_of(sid, tmp_path, use)
        named = {str(v).split(":")[0] for s in c["services"].values() for v in s.get("volumes", [])}
        assert {v for v in named if v[0] not in "./"} == set(c.get("volumes") or {})
        env = {line.split("=")[0] for line in c["env"].splitlines()}
        used = {str(v)[2:-1] for s in c["services"].values() for v in s.get("environment", {}).values()
                if str(v).startswith("${")}
        assert used == env
        assert all(d in c["services"] for s in c["services"].values() for d in s.get("depends_on", {}))
        assert [s["risks"] for s in compose_services(example(found.spec, Path(found.path), use).modules)
                if s["risks"]] == []


def test_paperless_database_and_inbox(tmp_path):
    own = compose_of("paperless-ngx", tmp_path)
    assert set(own["services"]) == {"paperless", "broker", "database"}
    env = own["services"]["paperless"]["environment"]
    assert env["PAPERLESS_DBHOST"] == "database" and env["PAPERLESS_CONSUMER_POLLING_INTERVAL"] == "0"
    assert "PAPERLESS_URL" not in env
    other = compose_of("paperless-ngx", tmp_path, "existing", inbox="nas:truenas:/mnt/tank/scans")
    assert set(other["services"]) == {"paperless", "broker"}
    env = other["services"]["paperless"]["environment"]
    assert env["PAPERLESS_DBHOST"] == "192.0.2.20" and env["PAPERLESS_CONSUMER_POLLING_INTERVAL"] == "60"
    assert "/mnt/paperless-ngx/inbox:/usr/src/paperless/consume" in other["services"]["paperless"]["volumes"]


def test_immich_without_machine_learning(tmp_path):
    full, small = compose_of("immich", tmp_path), compose_of("immich", tmp_path, machine_learning=False)
    assert set(full["services"]) - set(small["services"]) == {"immich-machine-learning"}
    assert small["services"]["server"]["environment"]["IMMICH_CONFIG_MACHINE_LEARNING_ENABLED"] == "false"


def test_nginx_proxy_manager_has_no_open_setup(tmp_path):
    """The first administrator comes from Proxer, with a generated password that is in no file but .env."""
    c = compose_of("nginx-proxy-manager", tmp_path)
    npm = c["services"]["npm"]
    env = npm["environment"]
    assert env["INITIAL_ADMIN_EMAIL"] and env["INITIAL_ADMIN_PASSWORD"] == "${ADMIN_PASSWORD}"
    assert "ADMIN_PASSWORD=${secret:" in c["env"]
    assert npm["ports"] == ["80:80", "443:443", "81:81"]
    # both stay in the folder of the app when it is removed
    assert npm["volumes"] == ["./data:/data", "./letsencrypt:/etc/letsencrypt"]


def test_nginx_proxy_manager_ports(tmp_path):
    c = compose_of("nginx-proxy-manager", tmp_path, http_port=8080, https_port=8443, admin_port=8081,
                   stream_ports=["25565", "51820/udp", "5000-5010/tcp"])
    assert c["services"]["npm"]["ports"] == ["8080:80", "8443:443", "8081:81", "25565:25565", "51820:51820/udp",
                                             "5000-5010:5000-5010/tcp"]
    question = hub.load_app_set(ROOT / "app-sets/nginx-proxy-manager", tmp_path).spec.ask["stream_ports"]
    assert all(re.fullmatch(question.pattern, p) for p in ("1", "25565", "51820/udp", "5000-5010/tcp", "65535",
                                                             "60000-65535/udp"))
    assert not any(re.fullmatch(question.pattern, p) for p in ("127.0.0.1:22", "80:81", "53/sctp", '1"', "0", "65536", "99999/udp",
                                                                 "65536-65537", "5000-65536/tcp"))


# --- the tools ---------------------------------------------------------------------------------------
@pytest.fixture
def copy(tmp_path):
    folder = tmp_path / "app-sets" / "paperless-ngx"
    shutil.copytree(ROOT / "app-sets" / "paperless-ngx", folder)
    return folder


@pytest.mark.parametrize("file, old, new, error", [
    ("set.yaml", "version: 1.0.0", "version: one", "version"),
    ("set.yaml", "category: Documents\n", "", "category is missing"),
    ("set.yaml", "label: Port", "help: Port", "question 'port' has no label"),
    ("set.yaml", "id: docker,", "id: dokker,", "module 'dokker' is not in the hub"),
    ("set.yaml", "check_url:", "chek_url:", "has no input 'chek_url'"),
    ("set.yaml", "values.port }}/", "values.prt }}/", "there is no values.prt"),
    ("compose.yaml", "valkey:9.1-alpine", "valkey", "no fixed image version"),
    ("compose.yaml", ':8000"]', ':8000"', "not valid YAML"),
])
def test_what_is_refused(copy, tmp_path, file, old, new, error):
    text = (copy / file).read_text()
    assert old in text
    (copy / file).write_text(text.replace(old, new, 1))
    errors = hub.validate_app_set(copy, tmp_path / "ws", {d.name: hub.load(d) for d in hub.module_dirs()})
    assert any(error in e for e in errors), errors


def test_a_folder_does_not_belong_in_a_set(copy, tmp_path):
    (copy / "sub").mkdir()
    assert any("plain files" in e for e in hub.validate_app_set(copy, tmp_path / "ws", {}))


def test_published_like_modules(copy, tmp_path, monkeypatch):
    site = tmp_path / "site"
    hub.build(site)
    index = json.loads((site / "index.json").read_text())
    entry = index["app_sets"]["paperless-ngx"]["versions"][0]
    assert entry["modules"] == ["docker", "compose-app"] and entry["database"]["options"][0] == "bundled"
    assert len(entry["images"]) == 3 and (site / entry["archive"]).stat().st_size == entry["size"]

    from proxer.hub import check_index, unpack_app_set  # what Proxer makes of it

    assert set(check_index(index)["app_sets"]) == set(SETS)
    got = unpack_app_set((site / entry["archive"]).read_bytes(), tmp_path, "paperless-ngx")
    assert load_from_workspace(Path(got.path)).errors == []

    monkeypatch.setattr(hub, "app_set_dirs", lambda: [copy])
    assert hub.check(site) == []
    (copy / "compose.yaml").write_text((copy / "compose.yaml").read_text() + "# changed\n")
    assert "app-sets/paperless-ngx: changed, but version 1.0.0" in hub.check(site)[0]
