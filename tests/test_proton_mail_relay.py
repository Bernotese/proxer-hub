"""proton-mail-relay: what Postfix is told for each choice, and how the sender of a mail is rewritten. Sending was
tried in containers against a mail server that wants what Proton wants: the login, encryption and one sender."""
import re
import shutil
import subprocess

import pytest
from proxer.engine import NullReporter
from proxer.engine.modules import check_inputs, make_env, plan_lines, resolve_inputs, run_modules, vm_context
from proxer.engine.steps import Command
from proxer.models import VM

from helpers import Guest, ctx, hub_modules, render, step

MOD = "proton-mail-relay"
OWN = "home.lab+x@example.org"
SECRETS = {"token": "to'ken; 1", "login_password": "pass wo:rd'1"}


def conf(**given) -> dict[str, str]:
    lines = render(MOD, "main.cf.j2", {"address": OWN, **given}).splitlines()
    return dict(re.split(r"\s*=\s*", x, maxsplit=1) for x in lines if x and not x.startswith("#"))


def networks(tpl: str, **given) -> list[str]:
    lines = render(MOD, tpl, {"address": OWN, **given}).splitlines()
    return [x.removesuffix(" OK") for x in lines if x and not x.startswith("#")][2:]


def rewrite(tpl: str, text: str) -> str | None:
    """What Postfix makes of a text with one of the module's regexp tables; None = left as it is."""
    for line in render(MOD, tpl, {"address": OWN}).splitlines():
        if not line.startswith("/"):
            continue
        pattern, action = line[1:].rsplit("/ ", 1)
        pattern = pattern.replace("[^][:space:]", r"[^\]\[\s").replace("[:space:]", r"\s")
        if m := re.search(pattern, text, re.I | re.S):
            return re.sub(r"\$(\d)", lambda n: m[int(n[1])], action)
    return None


def test_lints_and_previews():
    mod = hub_modules()[MOD]
    assert mod.errors == [] and mod.notes and mod.checks
    assert check_inputs(mod, {"address": OWN}) == []
    lines = plan_lines(mod, resolve_inputs(mod, {"address": OWN}, {"token": "abcdef"}),
                       vm_context(VM(name="web01"), None, {}, [MOD]))
    assert lines and not any("!" in x for x in lines), lines


@pytest.mark.parametrize("login", [False, True])
def test_runs_on_the_scripted_guest(login):
    conn = Guest()
    res = run_modules(conn, vm_context(VM(name="web01"), "10.0.0.5"), [(MOD, {"address": OWN, "login": login})],
                      hub_modules(), {MOD: SECRETS}, NullReporter())
    assert not res.failed, [r.to_dict() for r in res.results if r.status == "failed"]
    assert f"[smtp.protonmail.ch]:587 {OWN}:to'ken; 1\n" in conn.files()
    assert ("homelab\npass wo:rd'1\n" in conn.files()) is login


@pytest.mark.parametrize("given", [
    {"address": "homelab"}, {"address": "a@b.org\nx = y"}, {"address": "a/b@example.org"}, {"networks": ["0.0.0.0/0"]},
    {"networks": ["::/0"]}, {"login_exempt": ["0.0.0.0/1"]}, {"networks": []}, {"server": "a b"},
    {"login_user": "a:b"}, {"local_domains": ["lab/"]}, {"cert_file": "x.pem"}])
def test_bad_values_are_refused(given):
    assert check_inputs(hub_modules()[MOD], {"address": OWN, **given})


def test_the_token_is_only_sent_encrypted_to_the_right_server():
    c = conf()
    assert c["relayhost"] == "[smtp.protonmail.ch]:587" and c["smtp_tls_security_level"] == "secure"
    assert "example.org" == c["smtp_helo_name"] and OWN not in str(c)


def test_nobody_else_can_send():
    c = conf()
    assert c["smtpd_client_restrictions"].endswith("reject") and c["smtpd_relay_restrictions"].endswith("reject")
    assert c["smtpd_sasl_auth_enable"] == "no"
    assert networks("no-login.j2", networks=["192.168.1.5/24", "fd00::/8"]) == ["192.168.1.0/24", "fd00::/8"]


def test_with_the_login_only_the_exceptions_go_without():
    given = {"login": True, "networks": ["192.168.1.0/24"], "login_exempt": ["192.168.1.20"]}
    assert networks("no-login.j2", **given) == ["192.168.1.20/32"]
    assert networks("networks.j2", **given) == ["192.168.1.0/24"]
    c = conf(**given)
    assert c["smtpd_sasl_auth_enable"] == "yes" and c["smtpd_tls_auth_only"] == "yes"
    assert conf(**given, login_unencrypted=True)["smtpd_tls_auth_only"] == "no"


@pytest.mark.parametrize("before, after", [
    (f"From: {OWN}", OWN),
    ("From: root@web01.lab", f'"root at web01.lab" <{OWN}>'),
    ("From: <root@web01.lab>", f'"root at web01.lab" <{OWN}>'),
    ("From: root (Cron Daemon)", f'"Cron Daemon" <{OWN}>'),
    ("From: Paperless <app@web01.lab>", f"Paperless <{OWN}>"),
    ('From: "NAS, cellar"\n <nas@nas.lab>', f'"NAS, cellar"\n <{OWN}>'),
    ("From: =?utf-8?q?M=C3=BCll?= <a@b.lab>", f"=?utf-8?q?M=C3=BCll?= <{OWN}>"),
    ("From: a@b.lab, c@d.lab", OWN),
    ("From: root", OWN),
])
def test_every_mail_comes_from_the_address_of_the_token(before, after):
    assert rewrite("headers.j2", before) == f"REPLACE From: {after}"


def test_other_headers():
    assert rewrite("headers.j2", "Received: from web01.lab (10.0.0.7)") == "IGNORE"
    assert rewrite("headers.j2", "Reply-To: a@b.org") is None and rewrite("headers.j2", "Subject: From: x") is None


def test_sender_of_the_envelope():
    assert rewrite("sender.j2", "root@web01.lab") == OWN
    # what Postfix asks for a message about failed mail; with a sender such messages could go round in a circle
    assert rewrite("sender.j2", '""') is None


@pytest.mark.parametrize("address, local", [
    ("root@web01", True), ("root@web01.lab", True), ("root@relay.localdomain", True), ("x@home.arpa", True),
    ("you@example.org", False), ("you@collab", True), ("you@collab.org", False), ("you@lab.example.org", False)])
def test_mail_for_local_accounts(address, local):
    assert rewrite("local.j2", address) == (OWN if local else None)


@pytest.mark.parametrize("address, stops", [("me@Proton.me", True), ("me@pm.me", True), ("me@example.org", False)])
def test_an_address_without_a_domain_of_its_own_is_refused(address, stops):
    mod, c = ctx(MOD, {"address": address})
    raw = next(s for s in mod.steps if s["name"] == "The address has a domain of its own")
    assert make_env(None).compile_expression(raw["when"])(**c) is stops
    assert raw["command"]["unless"] == "false" and "exit 1" in raw["command"]["cmd"]


def test_shell_lines_are_valid():
    given = {"address": OWN, "login": True, "cert_file": "/etc/x.pem", "key_file": "/etc/x.key"}
    mod, _ = ctx(MOD, given, secrets=SECRETS)
    for raw in mod.steps:
        s = step(MOD, raw["name"], given, secrets=SECRETS) if "loop" not in raw else None
        for line in (s.p("cmd"), s.p("unless")) if isinstance(s, Command) else ():
            r = subprocess.run(["bash", "-n"], input=line, capture_output=True, text=True)
            assert r.returncode == 0 and not r.stderr, r.stderr


def test_a_message_about_a_message_ends(tmp_path):
    """The helper for real, with a stand-in for sendmail."""
    (tmp_path / "sendmail").write_text(f'#!/bin/sh\necho "$@" > {tmp_path}/args\ncat > {tmp_path}/mail\n')
    (tmp_path / "sendmail").chmod(0o755)
    text = render(MOD, "notice.sh.j2", {"address": OWN}).replace("/usr/sbin/sendmail", str(tmp_path / "sendmail"))

    def notice(mail):
        subprocess.run(["sh", "-c", text, "x", "to@example.org"], input=mail, text=True, check=True)

    notice("Subject: Undelivered\n\nbody\n")
    sent = (tmp_path / "mail").read_text()
    assert sent == "X-Proxer-Notice: yes\nSubject: Undelivered\n\nbody\n"
    assert (tmp_path / "args").read_text() == f"-i -f {OWN} -- to@example.org\n"
    (tmp_path / "mail").unlink()
    notice(f"Subject: Undelivered\n\n--part\n{sent}")
    assert not (tmp_path / "mail").exists()


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="shellcheck is missing")
def test_shellcheck():
    text = render(MOD, "notice.sh.j2", {"address": OWN})
    done = subprocess.run(["shellcheck", "-"], input=text, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout


def test_removal_deletes_the_secrets_and_keeps_waiting_mail():
    text = str(hub_modules()[MOD].remove)
    assert "upstream" in text and "logins.db" in text and "/var/spool" not in text and "package" not in text
