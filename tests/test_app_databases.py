"""The modules Proxer adds for an app that uses a database server: the helper scripts they write, and the server
modules without a database of their own."""
import subprocess

import pytest
from proxer.engine.modules import plan_lines, resolve_inputs, vm_context
from proxer.models import VM

from helpers import hub_modules
from test_base_modules import step


@pytest.mark.parametrize("mid, given, words", [
    ("postgresql-database", {"name": "my-app", "client": "local"}, ["NAME=my_app\n", "CLIENT=samenet\n", "app my-app"]),
    ("postgresql-database", {"name": "a", "client": "10.0.0.5", "container": "pg", "extensions": ["pg_trgm", "vector"]},
     ["CLIENT=10.0.0.5/32\n", "CONTAINER=pg\n", "EXTENSIONS='pg_trgm vector'\n"]),
    ("mysql-database", {"name": "my-app", "client": "10.0.0.5"}, ["NAME=my_app\n", "FROM=10.0.0.5\n"]),
    ("mysql-database", {"name": "a", "client": "10.0.0.5", "container": "db"}, ["FROM=%\n", "CONTAINER=db\n"]),
])
def test_helper_script(mid, given, words):
    text = step(mid, "Helper script", given).p("content")
    for w in words:
        assert w in text, text[:900]
    subprocess.run(["bash", "-n"], input=text, text=True, check=True)


def test_the_password_goes_through_stdin():
    cmd = step("postgresql-database", "User of the app", {"name": "a"}, secrets={"password": "p'w"}).p("cmd")
    assert cmd.startswith("printf '%s' 'p'\"'\"'w' | /usr/local/lib/proxer/pgdb-a role")


@pytest.mark.parametrize("mid", ["postgresql", "mariadb", "mysql"])
def test_a_server_alone(mid):
    """An app brings the server without a database: its own one comes from the database module."""
    mod = hub_modules()[mid]
    ctx = vm_context(VM(name="a"), None, {}, [mid])
    lines = "\n".join(plan_lines(mod, resolve_inputs(mod, {"db_name": ""}, {}), ctx))
    assert "Install" in lines and "Database user  (skipped" in lines
    assert "Database user  (skipped" not in "\n".join(plan_lines(mod, resolve_inputs(mod, {}, {}), ctx))
    database = {"postgresql": "postgresql-database"}.get(mid, "mysql-database")
    assert mod.order < hub_modules()[database].order < hub_modules()["compose-app"].order
