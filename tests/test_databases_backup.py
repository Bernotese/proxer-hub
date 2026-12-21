"""mariadb and mysql (one of them per machine), database-dumps and restic-backup: what they write, and the scripts
run against stand-ins for the database clients, docker and restic."""
import gzip
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, order_modules, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.models import VM

from helpers import hub_modules
from test_base_modules import Guest, step

NEW = ["mysql", "mariadb", "database-dumps", "restic-backup"]
SECRETS = {"mysql": {"db_password": "secret123"}, "mariadb": {"db_password": "secret123"},
           "restic-backup": {"password": "repo'pass", "secret_key": "s3 secret"}}


def script(mid: str, name: str) -> Path:
    return Path(hub_modules()[mid].path) / "files" / name


@pytest.mark.parametrize("mid", NEW)
def test_modules_lint_and_preview(mid):
    mod = hub_modules()[mid]
    assert mod.errors == [] and mod.notes and mod.category and mod.icon
    given = {"repository": "/mnt/nas/restic"} if mid == "restic-backup" else {}
    lines = plan_lines(mod, resolve_inputs(mod, given, SECRETS.get(mid, {})), vm_context(VM(name="a"), None, {}, [mid]))
    assert lines and not any("!" in x for x in lines), lines


def test_mysql_and_mariadb_exclude_each_other():
    mods = hub_modules()
    assert mods["mariadb"].name == "MariaDB" and mods["mysql"].name == "MySQL"
    assert mods["mysql"].conflicts == ["mariadb"] and mods["mariadb"].conflicts == ["mysql"]
    _, warn = order_modules(["mysql", "mariadb"], mods)
    assert warn


@pytest.mark.parametrize("mid", ["mysql", "mariadb"])
def test_database_password_with_quotes_and_backslashes(mid):
    cmd = step(mid, "Database user", {"db_name": "shop"}, secrets={"db_password": r"p'w\x"}).p("cmd")
    sql = next(a for a in shlex.split(cmd) if a.startswith("CREATE USER"))
    assert r"'app'@'%' IDENTIFIED BY 'p''w\\x'" in sql and "GRANT ALL ON `shop`.* TO 'app'@'%'" in sql


def test_mysql_repository_and_bind_address():
    repo = step("mysql", "MySQL repository", {"release": "9.7-lts"})
    assert repo.p("uri") == "https://repo.mysql.com/apt/debian" and repo.p("suites") == "trixie"
    assert repo.p("components") == ["mysql-9.7-lts"]
    assert "\nbind-address = 127.0.0.1" in step("mysql", "Bind address").p("content")
    assert "\nbind-address = 0.0.0.0" in step("mysql", "Bind address", {"listen_all": True}).p("content")


def test_dumps_run_after_databases_and_restic_after_dumps():
    ids = ["restic-backup", "database-dumps", "mysql", "postgresql", "docker"]
    order, warn = order_modules(ids, hub_modules())
    assert order[-2:] == ["database-dumps", "restic-backup"] and warn == []
    assert "proxer-db-dump.service" in step("restic-backup", "Service", {"repository": "/mnt/nas/r"}).p("content")


@pytest.mark.parametrize("mid", ["database-dumps", "restic-backup"])
def test_backup_modules_run_end_to_end_on_a_fake_guest(mid):
    given = {"repository": "/mnt/nas/restic"} if mid == "restic-backup" else {}
    res = run_modules(Guest(), vm_context(VM(name="web01"), "10.0.0.5"), [(mid, given)], hub_modules(), SECRETS,
                      NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]


def test_backup_inputs_are_checked():
    mods = hub_modules()
    dumps, restic = mods["database-dumps"], mods["restic-backup"]
    assert check_inputs(dumps, {}) == []
    for bad in ({"time": "25:00"}, {"directory": "/etc"}, {"directory": "/var/../etc"}, {"exclude": ["a b"]}):
        assert check_inputs(dumps, bad), bad
    for good in ("/mnt/nas/restic", "s3:https://s3.lab/b", "sftp:u@nas:/r", "rest:https://nas:8000/r"):
        assert check_inputs(restic, {"repository": good}) == [], good
    for bad in ("", "mnt/nas", "ftp://x", "/mnt/a b"):
        assert check_inputs(restic, {"repository": bad}), bad


def config(tmp_path, given, name="config"):
    p = tmp_path / name
    p.write_text(step("restic-backup", "Settings", given, secrets=SECRETS["restic-backup"]).p("content"))
    return p


@pytest.mark.parametrize("given,want,absent", [
    ({"repository": "s3:https://s3.lab/b", "access_key": "me"},
     "s3:https://s3.lab/b|repo'pass|me|s3 secret||", None),
    ({"repository": "rest:https://nas/r", "access_key": "me"},
     "rest:https://nas/r|repo'pass|||me|s3 secret", "AWS_"),
    ({"repository": "/mnt/nas/r", "access_key": "me"}, "/mnt/nas/r|repo'pass||||", "s3 secret")])
def test_restic_config_is_read_back_as_given(tmp_path, given, want, absent):
    conf = config(tmp_path, {**given, "paths": ["/etc", "/srv/my files"], "exclude": ["*.tmp", "$x"]})
    settings = step("restic-backup", "Settings", given, secrets=SECRETS["restic-backup"])
    assert settings.p("mode") == "0600" and settings.p("sensitive") is True
    out = subprocess.run(["bash", "-c", f". {conf}; "
                          "echo \"$RESTIC_REPOSITORY|$RESTIC_PASSWORD|${AWS_ACCESS_KEY_ID:-}|"
                          "${AWS_SECRET_ACCESS_KEY:-}|${REST_USER:-}|${REST_PASSWORD:-}\"; "
                          "printf '%s\\n' \"${PATHS[@]}\" \"${EXCLUDE[@]}\""],
                         capture_output=True, text=True, env={"PATH": os.environ["PATH"]}).stdout.splitlines()
    assert out == [want, "/etc", "/srv/my files", "*.tmp", "$x"]
    assert absent is None or absent not in conf.read_text()


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="no shellcheck")
@pytest.mark.parametrize("path", [("database-dumps", "proxer-db-dump.sh"), ("restic-backup", "proxer-restic.sh")])
def test_scripts_shellcheck(path):
    r = subprocess.run(["shellcheck", str(script(*path))], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


# --- the scripts with stand-ins ------------------------------------------------------------------------
def sandbox(tmp_path: Path, source: Path, replace: dict[str, str], tools: dict[str, str]) -> Path:
    """The script with its fixed paths below tmp_path, and a PATH that starts with the given stand-ins."""
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, body in tools.items():
        (fakes / name).write_text("#!/bin/bash\n" + body)
        (fakes / name).chmod(0o755)
    text = source.read_text()
    for old, new in {**replace, " PATH=/usr/local/sbin:/usr/local/bin:": f" PATH={fakes}:"}.items():
        assert old in text, old
        text = text.replace(old, new)
    out = tmp_path / "script.sh"
    out.write_text(text)
    return out


PG_TOOLS = {
    "pg_lsclusters": 'echo "17 main 5432 ${PG_STATUS:-online} postgres /d /l"\n',
    "runuser": 'shift 3; exec "$@"\n',
    "psql": 'printf "%s\\n" shop "odd/name" test_1\n',
    "pg_dumpall": "echo roles\n",
    "pg_dump": '[[ "$*" != *"$PG_BROKEN" || -z "$PG_BROKEN" ]] || { echo half; exit 1; }; echo "dump $*"\n',
    # hide the servers of the machine that runs the tests
    "docker": "exit 1\n", "systemctl": "exit 1\n",
}


def dump(tmp_path, **env):
    s = tmp_path / "script.sh"
    if not s.exists():
        conf = tmp_path / "conf"
        conf.write_text(f"DIR={tmp_path}/dumps\nKEEP_DAYS=7\nCONTAINERS=1\nEXCLUDE=('test_*')\n")
        sandbox(tmp_path, script("database-dumps", "proxer-db-dump.sh"),
                {"/etc/default/proxer-db-dump": str(conf), "command -v mariadbd": "false", "command -v mysqld": "false",
                 "/etc/postgresql/": f"{tmp_path}/pg/"}, PG_TOOLS)
    return subprocess.run(["bash", str(s)], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "PG_BROKEN": "", **env})


def test_dump_script_dumps_and_deletes_old_files(tmp_path):
    folder = tmp_path / "dumps" / "postgresql-17-main"
    folder.mkdir(parents=True)
    for name, days in (("shop-old.sql.gz", 8), ("shop-new.sql.gz", 6), ("notes.txt", 90)):
        (folder / name).touch()
        t = (folder / name).stat().st_mtime - days * 86400
        os.utime(folder / name, (t, t))
    r = dump(tmp_path)
    assert r.returncode == 0, r.stderr
    names = sorted(re.sub(r"-\d{8}-\d{6}", "", p.name) for p in folder.iterdir())
    assert len(names) == 5 and names[0] == "_roles.sql.gz" and names[1] == "notes.txt"
    assert names[2].startswith("odd_name-") and names[3:] == ["shop-new.sql.gz", "shop.sql.gz"]  # test_1 is left out
    new = next(p for p in folder.glob("shop-2*.sql.gz"))
    assert gzip.decompress(new.read_bytes()) == b"dump --cluster 17/main --create -d shop\n"
    assert new.stat().st_mode & 0o777 == 0o600


def test_dump_script_keeps_everything_when_a_dump_fails(tmp_path):
    folder = tmp_path / "dumps" / "postgresql-17-main"
    folder.mkdir(parents=True)
    old = folder / "shop-old.sql.gz"
    old.touch()
    os.utime(old, (1, 1))
    r = dump(tmp_path, PG_BROKEN="shop")
    assert r.returncode == 1 and "FAILED postgresql-17-main/shop" in r.stderr
    assert old.exists() and not list(folder.glob("shop-2*")) and not list(folder.glob("*.part"))
    assert list(folder.glob("odd_name-*"))  # the other database is dumped all the same


def test_dump_script_reports_a_stopped_server_unless_it_is_off_on_purpose(tmp_path):
    r = dump(tmp_path, PG_STATUS="down")
    assert r.returncode == 1 and "is not running" in r.stderr
    start = tmp_path / "pg" / "17" / "main" / "start.conf"
    start.parent.mkdir(parents=True)
    start.write_text("# comment\nmanual\n")
    r = dump(tmp_path, PG_STATUS="down")
    assert r.returncode == 0 and "0 dumps of 0 database servers" in r.stdout


RESTIC = '''echo "$*" >> "$LOG"
case "$1" in
  cat) [[ -f "$REPO_FILE" ]] ;;
  init) touch "$REPO_FILE" ;;
  backup) exit "${BACKUP_CODE:-0}" ;;
esac
'''


def restic(tmp_path, *args, given=None, **env):
    s = tmp_path / "script.sh"
    if not s.exists():
        conf = config(tmp_path, {"repository": "rest:http://nas/r", "access_key": "me", "paths": ["/etc"],
                                 "exclude": ["*.tmp"], **(given or {})})
        sandbox(tmp_path, script("restic-backup", "proxer-restic.sh"),
                {"/etc/proxer-restic/config": str(conf), "/var/lib/proxer-restic": str(tmp_path / "state"),
                 "[[ $EUID -eq 0 ]]": "true"}, {"restic": RESTIC, "hostname": "echo web01\n"})
    log = tmp_path / "log"
    log.write_text("")
    r = subprocess.run(["bash", str(s), *args], capture_output=True, text=True,
                       env={"PATH": os.environ["PATH"], "LOG": str(log), "REPO_FILE": str(tmp_path / "repo"), **env})
    return r, log.read_text().splitlines()


def test_restic_creates_the_repository_only_once(tmp_path):
    assert restic(tmp_path, "ready")[0].returncode != 0
    assert "not prepared" in restic(tmp_path, "run")[0].stderr
    r, calls = restic(tmp_path, "prepare")
    assert r.returncode == 0 and "init" in calls
    assert restic(tmp_path, "ready")[0].returncode == 0
    (tmp_path / "repo").unlink()  # gone, or not reachable
    r, calls = restic(tmp_path, "prepare")
    assert r.returncode == 1 and "init" not in calls and "not created again" in r.stderr


def test_restic_run_backs_up_thins_out_and_checks_weekly(tmp_path):
    restic(tmp_path, "prepare")
    r, calls = restic(tmp_path, "run")
    assert r.returncode == 0, r.stderr
    assert "backup --tag proxer --host web01 --exclude-caches --exclude *.tmp -- /etc" in calls
    forget = next(c for c in calls if c.startswith("forget"))
    assert "--host web01" in forget and "--keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune" in forget
    assert "check" in calls and "check" not in restic(tmp_path, "run")[1]  # not again within the week
    r, calls = restic(tmp_path, "run", BACKUP_CODE="3")  # files that could not be read: thin out, but say so
    assert r.returncode == 1 and "could not be read" in r.stderr and any(c.startswith("forget") for c in calls)
    r, calls = restic(tmp_path, "run", BACKUP_CODE="1")
    assert r.returncode == 1 and not any(c.startswith("forget") for c in calls)


def test_restic_refuses_the_system_disk(tmp_path):
    given = {"repository": "/proxer-test-not-there/restic"}
    r, calls = restic(tmp_path, "prepare", given=given)
    assert r.returncode == 1 and "Is the NAS mounted?" in r.stderr and calls == []


def test_restic_reports_a_missing_folder_and_backs_up_the_rest(tmp_path):
    given = {"paths": ["/etc", "/proxer-test-not-there"]}
    restic(tmp_path, "prepare", given=given)
    r, calls = restic(tmp_path, "run")
    assert r.returncode == 1 and "/proxer-test-not-there does not exist" in r.stderr
    assert any(c.endswith("-- /etc") for c in calls)
