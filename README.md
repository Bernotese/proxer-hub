# Proxer Hub

Modules, images and apps for [Proxer](https://github.com/Bernotese/proxer), the web UI that manages the
VMs and LXC containers of a Proxmox homelab. Proxer ships without any: you pick what you need from this hub, in the
UI under **Modules**, **Images** and **Apps**, or with `proxer hub install <id>` (`--app-set <id>` for an app).

**Browse the hub: [bernotese.github.io/proxer-hub](https://bernotese.github.io/proxer-hub/)**

**Documentation: [install and update from the hub](https://bernotese.github.io/proxer-docs/software/hub/)** ·
[modules](https://bernotese.github.io/proxer-docs/software/modules/) ·
[apps](https://bernotese.github.io/proxer-docs/software/apps/) ·
[images](https://bernotese.github.io/proxer-docs/machines/images/) ·
[write a module](https://bernotese.github.io/proxer-docs/software/write-a-module/) ·
[write an app](https://bernotese.github.io/proxer-docs/software/write-an-app-set/)

- **Modules** install and configure software on a machine: Docker, Nginx, PostgreSQL, a firewall,
  a router and more. Each is a small YAML file of check-then-fix steps.
- **Images** are OS cloud images that Proxer turns into Proxmox templates, and finished systems such as Home Assistant OS.
- **Apps** are finished applications, for example Paperless-ngx or Immich: the containers, the database, the
  folders and passwords, and the few questions Proxer asks before it installs them.

## What is in here

```
modules/<id>/module.yaml     the module (format: Proxer's docs/modules.md)
modules/<id>/templates/      Jinja templates the module renders
modules/<id>/files/          static files it copies
modules/<id>/README.md       what it does and its inputs
images/<id>.yaml             an image definition
app-sets/<id>/set.yaml       an app (format: Proxer's docs/app-sets.md)
app-sets/<id>/compose.yaml   the containers of the app
app-sets/<id>/README.md      what it brings and what it asks
sets/<id>.yaml               named lists of modules: `base` for the first setup, others for older Proxer versions only
tests/                       tests of the modules
tools/hub.py                 starts a new module, validates the hub and builds what Proxer downloads
AGENTS.md                    the working order for AI agents (and people) who contribute
tools/website.py, web/       the website: page generator, templates, styles
```

Browse [modules/](modules), [images/](images) and [app-sets/](app-sets); every module
and every app has a README.

## How Proxer reads the hub

On every merge to `main`, CI publishes to the branch `gh-pages`:

- `index.json`: every module with all its versions (name, description, category, requirements,
  the oldest Proxer version it works with, archive and SHA-256), the images, the apps (`app_sets`) and the lists in `sets/`
- `modules/<id>/<id>-<version>.tar.gz`: one archive per module version
- `app-sets/<id>/<id>-<version>.tar.gz`: one archive per app version
- the [website](https://bernotese.github.io/proxer-hub/): lists of the modules, images and apps and one page per
  module, image and app, generated from the same files. Proxer does not read it. Logos are in `web/logos.json`: only
  add one whose owner allows this use, with its credit and terms.

Proxer reads
`https://raw.githubusercontent.com/Bernotese/proxer-hub/gh-pages/index.json`, verifies the checksum
of what it downloads and copies the module into your workspace, where it is yours to read and
change. A published version is never changed or removed, so an installed version can always be
fetched again. The exact format is in Proxer's
[docs/hub.md](https://github.com/Bernotese/proxer/blob/main/docs/hub.md).

Your own hub works the same way: publish an `index.json` in this format anywhere Proxer can reach
and add its URL to `hub.sources` in `proxer.yaml`
([Use another hub](https://bernotese.github.io/proxer-docs/software/hub/#use-another-hub)).

## Versions

Modules, images and apps use `MAJOR.MINOR.PATCH`:

- **PATCH**: a fix that changes nothing for people who use the module
- **MINOR**: new inputs or behaviour, existing machines keep working without a change
- **MAJOR**: an input was renamed or removed, or a machine needs attention after the update

`min_proxer` is the oldest Proxer version the module works with. Raise it when the module starts
to use something newer (a step type, a filter, a context value).

## Contributing a module

1. Fork, then `python tools/hub.py new <id>` (with `--name`, `--category` and `--description`): it writes
   `modules/<id>/module.yaml`, the README and `tests/test_<id>.py`, a small module that validates and whose test
   passes, to start from. The format, the step types and the rules are in
   [docs/modules.md](https://github.com/Bernotese/proxer/blob/main/docs/modules.md);
   [Write a module](https://bernotese.github.io/proxer-docs/software/write-a-module/) is a walk-through. You can also build and try a
   module in Proxer's module editor first, in your own workspace, and copy the folder `modules/<id>/` from there.
2. Replace the example with your module and every `TODO` with your text. Keep `version: 1.0.0`; `min_proxer` is the
   Proxer version you tested with, and every input has a `label`.
3. `python tools/hub.py readme <id>` writes the README from `module.yaml`. What a person should know before using the
   module belongs in its `notes`.
4. Check it locally (below), then open a pull request.

[AGENTS.md](AGENTS.md) has all of this step by step, with the tests a module should bring and how to try it on a real
machine. It is written for AI agents and reads just as well for people.

What a module must do:

- **Check, then fix.** Running it twice changes nothing the second time. Every `command` step has
  `creates`, `unless` or `onlyif`.
- **Quote** every value that goes into a shell line with `| quote`.
- **Say what must answer** with `checks`: a page, a port or a command. Proxer asks after every run and then every
  few minutes, so a run that ends green means that the service works. Without a login and without secrets.
  A check that needs something outside the machine gets `isolated: false`: a restore test leaves it out.
- **No secrets** in the files. Passwords are `secret` inputs or `secret('name', generate=True)`.
- **Say how it goes away again** where that makes sense: `remove` steps undo what the module set up and keep
  the user's data; `notes` says what stays. A module that can be on a machine more than once names the input
  that tells the copies apart in `instances`.
- **Say what it changes** in `notes`, above all when it restarts a service or touches the network.
- Ubuntu and Debian, unless `os:` says otherwise.

Changing an existing module: raise its `version`. CI refuses a module that changed without a
higher version, because the published archive of a version never changes.

A new image is one file, `images/<id>.yaml`, with `id`, `name`, `description`, `version`, `os`,
`url` (https) and `checksum_url` or `checksum`.
A finished system that is not configured from outside, such as `home-assistant-os`, says `appliance: true`, and `web`
with the address of its web interface.

## Contributing an app

1. Create `app-sets/<id>/` with `set.yaml` and `compose.yaml` (`python tools/hub.py new <id> --app-set --category
   <Category>` writes a small one to start from). The format is in
   [docs/app-sets.md](https://github.com/Bernotese/proxer/blob/main/docs/app-sets.md); the apps that are here are
   good examples. Try it in your own workspace first, under
   `sets/<id>/<version>/`.
2. Set `version: 1.0.0`, `min_proxer`, a `description` and a `category`, and give every question a `label`.
3. `python tools/hub.py readme <id>` writes the README.
4. Check it locally (below), then open a pull request.

What an app must do:

- **Fixed versions.** Every image has a version tag, never `latest`, so that an installation today and one in a year
  start the same app.
- **Nothing of your own**: no addresses, names or passwords of your network. What differs from one homelab to the
  next is a question, and every password is a generated secret.
- **Sensible answers by default.** Whoever only clicks through gets an app that works.
- **Say in `notes`** who becomes the administrator, what a backup has to contain and what stays after removing it.
- **Try it for real**: install it, use it, run it a second time (nothing may change), remove it, and check that the
  data is still there.

An app that changed needs a higher version, the same as a module.

### Checking locally

```bash
python3 -m venv .venv
.venv/bin/pip install "proxer @ git+https://github.com/Bernotese/proxer@main#subdirectory=backend" pytest ruff
.venv/bin/python tools/hub.py validate           # everything is well formed
.venv/bin/pytest -q                              # the tests; some are skipped without shellcheck, sshd or jq
.venv/bin/ruff check .
git fetch origin gh-pages && git worktree add site origin/gh-pages
.venv/bin/python tools/hub.py check --site site  # no published version was changed
.venv/bin/python tools/hub.py build --site site  # what CI publishes, with the website
python3 -m http.server -d site 8000              # look at the website on http://localhost:8000
```

Tests live in `tests/` and run the modules with Proxer's own engine against a scripted guest, never
against a real machine. A module with templates or shell lines that are easy to get wrong should
come with a test.

## License

Apache License 2.0, see [LICENSE](LICENSE).
