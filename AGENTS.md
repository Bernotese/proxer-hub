# AGENTS.md

Guidance for AI agents (and people) who add or change something in this repository. `README.md` is the overview for
readers; this file is the working order.

## What this repository is

The hub of [Proxer](https://github.com/Bernotese/proxer): the modules, images and apps a Proxer
installation can install. Proxer itself ships none. There is no application code here, only the content, the tool that
validates and publishes it, and the tests.

```
modules/<id>/module.yaml     a module: metadata, inputs, steps, checks, remove
modules/<id>/templates/      Jinja2 templates of its `template` steps
modules/<id>/files/          static files of its `file` steps with `src`
modules/<id>/README.md       generated from module.yaml (hub.py readme)
app-sets/<id>/set.yaml       an app: questions, secrets, the modules that set the app up
app-sets/<id>/compose.yaml   its containers (and other plain files, side by side, no folders)
app-sets/<id>/README.md      generated from set.yaml
images/<id>.yaml             an image definition
sets/<id>.yaml               a named list of modules, kept for older Proxer versions and the first setup
tests/                       pytest; helpers.py has what the tests share
tools/hub.py                 new, readme, validate, check, build
tools/website.py, web/       the website generator, its templates, icons and logos
.github/workflows/ci.yml     checks every pull request, publishes on main
```

The formats are documented in the Proxer repository, not here. Read the one you need before you write:

- modules: [docs/modules.md](https://github.com/Bernotese/proxer/blob/main/docs/modules.md) (step types, inputs,
  templates and filters, checks, `instances`, `remove`)
- apps (Proxer's code and files call them app sets): [docs/app-sets.md](https://github.com/Bernotese/proxer/blob/main/docs/app-sets.md)
- what Proxer downloads, the index, versions: [docs/hub.md](https://github.com/Bernotese/proxer/blob/main/docs/hub.md)

The code that validates and runs everything is the Proxer backend, installed from its `main` branch: `tools/hub.py` and
the tests import `proxer` (`proxer.engine.modules`, `proxer.engine.appsets`, `proxer.models`). When the docs and the
code disagree, the code is right; when you need to know what a step really does on a machine, read
`backend/proxer/engine/steps.py` there.

## Commands

```bash
python3 -m venv .venv
.venv/bin/pip install "proxer @ git+https://github.com/Bernotese/proxer@main#subdirectory=backend" pytest ruff

.venv/bin/python tools/hub.py new <id>            # a new module to start from (see below)
.venv/bin/python tools/hub.py readme <id>         # (re)write the README of a module or app from its YAML
.venv/bin/python tools/hub.py validate            # everything is well formed
.venv/bin/pytest -q                               # the tests (pytest -q tests/test_<name>.py -k <word> for some)
.venv/bin/ruff check .                            # lint of tools/ and tests/ (line length 120)

git fetch origin gh-pages && git worktree add site origin/gh-pages   # once: what is published
.venv/bin/python tools/hub.py check --site site   # nothing published was changed, no version went down
.venv/bin/python tools/hub.py build --site site   # only to look at the website; never commit or push site/
```

Some tests are skipped when a program is missing: `shellcheck`, `zsh`, `jq`, `sshd`, `ruby`. CI has shellcheck and
zsh. Install shellcheck when your module has a shell script or long shell lines, so that their test runs for you too.
A proxer checkout next to this one can be installed instead of the git URL: `.venv/bin/pip install -e ../proxer/backend`.

## A new module

1. Look whether it exists already, here and as an open pull request. One module per service or concern.
2. `python tools/hub.py new <id> --name "<Name>" --category <Category> --description "<one sentence>"`.
   The id is lowercase letters, digits, dashes and dots. `--category` is one of the categories the hub has (the command
   lists them when it refuses one); a new category is the exception and needs its reason in the pull request.
   It writes `modules/<id>/module.yaml` (version `1.0.0`, `min_proxer` = the Proxer version installed in your venv, one
   example input, two example steps, a check and a remove step), the README and `tests/test_<id>.py`. All of it
   validates and passes as it is, so you start from something that works.
3. Replace the example with the real module. Every `TODO` in the files has to go: `tests/test_scaffold.py` fails
   while one is left. Take a module that does something similar as the model (`chrony`: package, checked settings,
   handler, checks; `compose-app` and `container`: Docker, `instances`, `remove`; `postgresql-database`: a module that
   needs another one).
4. Change `tests/test_<id>.py` to test the real steps (see "Tests").
5. `python tools/hub.py readme <id>` writes the README from the module again. Do not edit the README by hand: what a
   person should know belongs in `notes`.
6. Run everything under "Before the pull request".

### What a module must do

- **Check, then fix.** A second run changes nothing. Every `command` step has `creates`, `unless` or `onlyif`, and that
  guard only looks: it is also asked in a check run, where nothing may change.
- **Quote** every value that goes into a shell line with `| quote`, also in guards and checks. Give an input that
  becomes a name, a path or part of a file a `pattern`.
- **`checks`** say what must answer afterwards: a page (`http`), a port (`tcp`), a unit (`service`), and a `command`
  only when none of these can tell. No login, no secrets. A check that needs another machine or the internet gets
  `isolated: false`. A module that lists `ports` has a check (a test refuses it otherwise).
- **`remove`** undoes what the module set up, where that makes sense: fine when it is already gone, never the user's
  data (databases, uploads, volumes), never a package or repository other software may use. A module that can be on a
  machine more than once names the input that tells the copies apart in `instances`, and every path, unit and
  container it makes contains that input.
- **`notes`** say what it changes, above all a service it restarts or anything on the network, and what stays after
  removing it.
- **No secrets** in any file. A password is an input of type `secret` (no default) or `secret('name', generate=True)`.
  A file that holds one is written with `sensitive: true` or a mode without rights for group and others.
- **Nothing from a private network**: no addresses, host names, domains, user names or paths of somebody's homelab,
  also not in examples, comments and tests. Use `192.0.2.x`, `10.0.0.x`, `example.org`, `app.lab`.
- Every input has a `label`; `help` where the label is not enough. `description` is one sentence. `category` is one
  of the existing ones. `icon` is a name from `web/icons.json`.
- Downloads are verified: `download` with `sha256`, or a package repository with its key (`apt_repo`). Never `curl | sh`.
- Ubuntu and Debian, unless `os:` says otherwise; `when: facts.os_id == 'ubuntu'` for differences.
- `requires` and `conflicts` name modules that are in the hub.

## Changing a module

A published version never changes: its archive keeps its URL and checksum for good. So every change to a file of a
module, its README included, needs a higher `version` in `module.yaml`, and `hub.py check --site site` (and CI) refuses
the change without one.

- **PATCH** (`1.2.0` to `1.2.1`): a fix that changes nothing for people who use the module.
- **MINOR**: new inputs or behaviour; machines that have it keep working without a change.
- **MAJOR**: an input was renamed or removed, or a machine needs attention after the update. Say in `notes` what to do.

`min_proxer` is the oldest Proxer version the module works with. Leave it alone unless the change starts to use
something newer (a step type, a parameter, a filter, a context value); then set it to the first Proxer release that has
it. A module that needs something unreleased cannot be merged before that release, because CI validates with Proxer's
`main` but people install releases. After the change: `hub.py readme <id>`, and extend the module's test.

## An app

An app is a finished application: questions, generated secrets, and the modules that set it up, usually `docker`
and `compose-app` with a compose file. One that is installed on the machine itself (`gitlab`, `ai-host`) has no compose
file and says `once: true` for its modules without `instances`. A part people can do without gets a yes/no question and
`when: values.<question>` on its module (`router`; from Proxer 0.25.0). Switched off, its `remove` steps run, so it has to
have them, and the rest of the app has to go on without it.

1. `python tools/hub.py new <id> --app-set --category <Category> --name "<Name>"` writes `app-sets/<id>/set.yaml`,
   `compose.yaml` and the README, and they validate. On a Proxer instance the tool `draft_app_set` makes a draft from a
   compose file or from an app that runs; copy its files here.
2. Replace the example. The rules:
   - **Fixed versions**: every image has a version tag, never `latest` (`validate` refuses it).
   - **Nothing of one's own network**; what differs from one homelab to the next is a question in `ask`, every password
     a generated secret in `secrets`. Secrets reach a container through `env`, never through the compose file.
   - **Sensible defaults**: whoever only clicks through gets an app that works.
   - `notes` say who becomes the administrator and where the password is, what a backup has to contain, and what stays
     after removing the app.
   - With `needs.database` and the choice `bundled`, the compose file starts the database itself as the service
     `database`.
3. `python tools/hub.py readme <id>`. `tests/test_app_sets.py` runs for every app by itself (README up to date,
   volumes declared, every `${NAME}` in `env`, no risky container settings); add tests there for what is special.
4. A changed app needs a higher `version`, exactly like a module.

## An image

- **Image**: one file `images/<id>.yaml` with `id` (= file name), `name`, `description`, `version`, `os`, `url` (https)
  and `checksum_url` or `checksum`; optional `min_proxer`. No `node`, `storage` or `schedule`: they belong to an
  installation. A finished system that is not configured from outside says `appliance: true` and `web`. A changed image
  needs a higher `version`. Copy the nearest existing file.
  `tools/hub.py new` does not write one.

## Modules that belong together

They are built as an app, also when the app has no containers. Do not add files to `sets/`: the lists there stay because
Proxer reads them at the first setup (`base`) and because older versions show them. The website does not.

## Tests

`tests/` runs the modules with Proxer's own engine against a scripted guest, never against a real machine.
`tests/helpers.py` has what they share:

| Helper | What it gives |
|---|---|
| `hub_modules()` | every module of the hub, loaded with Proxer's loader |
| `hub_set(id)` | a list of `sets/` as data |
| `ctx(module, inputs, vm=, secrets=)` | the module and the context its templates see (`inputs`, `vm`, `facts`) |
| `step(module, "Step name", inputs)` | that step rendered: `.params`, `.p("cmd")`, `.content()` |
| `render(module, "file.j2", inputs)` | a template of the module rendered to text |
| `Guest()` | a guest where every script succeeds; `.scripts` are the scripts it got, `.files()` the files written |

What the test of a new module covers (the generated `tests/test_<id>.py` shows each):

1. **Lint and plan**: `mod.errors == []`, the defaults pass `check_inputs`, `plan_lines` has no line with `!`.
2. **A run against `Guest()`** with `run_modules`: nothing failed, and the files that matter are in `conn.files()`
   with the content you expect, for the defaults and for the inputs that change most.
3. **Rendered templates**: parse what has a format (`yaml.safe_load`, `json.loads`, `configparser`, `tomllib`) and
   assert the lines that matter; also with awkward values (a quote, a space, an empty list).
4. **Shell lines**: `bash -n` on `cmd` and every guard, with a value that contains `'` and `;`. A script in `files/` or
   a long shell line gets a shellcheck test (`test_gitlab.py::test_scripts_pass_shellcheck` is a model).
5. **A second run changes nothing**, where it can be shown. `Guest()` keeps no state: a package or file is missing in
   every run and every guard succeeds, so it proves nothing about that. Run a `command` or `line` step for real with `LocalConnection()` and its paths in `tmp_path`
   (check differs, fix, check is `None`), or run the module's script against stand-ins for the programs it calls
   (`test_remove_snap.py`, `test_ai_projects.py`).
6. **Input rules**: a bad value is refused by `check_inputs`.
7. **Removal**: `remove` exists and does not touch the data.

`tests/test_service_checks.py` renders the checks of every module by itself; `tests/conftest.py` switches the service
checks off in every other test, because no service listens on a scripted guest. Tests must not need the network or
root.

## Trying it on a real machine

Tests with a scripted guest do not show that a package exists, that a service starts or that a check gives the right
answer. When you have a Proxer instance with its MCP server (`guide('software')` there explains the tools) and a test
machine you may change, try the module before the pull request:

1. `validate_module(yaml, templates, files)` with the files as they are here, then `save_module(id, ..., create=true)`.
2. Add `{id, inputs}` to the test machine: `get_vm`, `preview_vm`, `save_vm`.
3. `start_job('check', machine)`: read what would change; nothing is changed yet.
4. `start_job('configure', machine)` and `get_job(id, wait=50)` until it has ended: no step failed, the service
   checks at the end succeed.
5. `start_job('configure', machine)` a second time: every step of the module must be `ok`, none `changed`.
6. `get_service_checks`: the checks of the module are `ok`. Stop the service once by hand if you can and see that the
   check then fails with a reason a person understands.
7. `start_job('module-remove', machine, {module: '<id>'})` when the module has `remove` (it deletes: ask the person
   whose machine it is first). Then look that the data is still there, and `configure` once more to see that it
   comes back.

An app: `check_app_set`, `save_app_set`, `preview_app`, `save_app`, `start_job('app-install', id)` twice,
`get_app`, and `start_job('app-remove', id)` after asking.

Use only a machine made for testing. Say in the pull request what you tried and on what (Proxer version, Ubuntu or
Debian and its version), or plainly that it was not tried on a real machine. Do not claim more than you saw.

## Before the pull request

```bash
.venv/bin/python tools/hub.py readme <id>
.venv/bin/python tools/hub.py validate
.venv/bin/python tools/hub.py check --site site
.venv/bin/pytest -q
.venv/bin/ruff check .
```

Done means:

- all five pass, and no test was skipped, weakened or removed to get there;
- a new module or a change in behaviour has a test;
- the version is raised for every changed module, app and image;
- the README is the generated one;
- no secret, no private address or name, no `TODO`;
- the pull request says what the module does, what was tested and how (see above), and what is not covered.

Pull requests: one module or one topic each, branch from `main` (`feature/...`, `fix/...`), texts in English and in
plain words, no names of private people or networks. Other files of the repository (`tools/`, `web/`, CI) change only
when the task asks for it. A logo in `web/logos.json` only when its owner allows this use, with its credit and terms.

## What CI does

`.github/workflows/ci.yml` runs for every pull request and for `main`: `ruff check .`, `hub.py validate`,
`hub.py check --site site` (against the published branch `gh-pages`) and `pytest -q`, with Proxer installed from its
`main`. A merge to `main` then publishes by itself: `hub.py build` writes the archives of new versions, `index.json` and
the website to `gh-pages`, and every Proxer installation sees the new version at its next refresh. There is no release
step and no way to take a version back: a mistake is fixed with a higher version. So merge only what is finished.
