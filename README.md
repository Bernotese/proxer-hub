# Proxer Hub

Modules and images for [Proxer](https://github.com/Bernotese/proxer), the web UI that manages the
VMs of a Proxmox homelab. Proxer ships without any: you pick what you need from this hub, in the
UI under **Modules** and **Images**, or with `proxer hub install <id>`.

**Browse the hub: [bernotese.github.io/proxer-hub](https://bernotese.github.io/proxer-hub/)**

- **Modules** install and configure software on a machine: Docker, Nginx, PostgreSQL, a firewall,
  a router and more. Each is a small YAML file of check-then-fix steps.
- **Images** are OS cloud images that Proxer turns into Proxmox templates.
- **Sets** are named bundles, for example `base`: what every machine should have.

## What is in here

```
modules/<id>/module.yaml     the module (format: Proxer's docs/modules.md)
modules/<id>/templates/      Jinja templates the module renders
modules/<id>/files/          static files it copies
modules/<id>/README.md       what it does and its inputs
images/<id>.yaml             an image definition
sets/<id>.yaml               a bundle of modules
tests/                       tests of the modules
tools/hub.py                 validates the hub and builds what Proxer downloads
tools/website.py, web/       the website: page generator, templates, styles
```

Browse [modules/](modules), [images/](images) and [sets/](sets); every module has a README.

## How Proxer reads the hub

On every merge to `main`, CI publishes to the branch `gh-pages`:

- `index.json`: every module with all its versions (name, description, category, requirements,
  the oldest Proxer version it works with, archive and SHA-256), the images and the sets
- `modules/<id>/<id>-<version>.tar.gz`: one archive per module version
- the [website](https://bernotese.github.io/proxer-hub/): lists of the modules, images and sets and one page per
  module and image, generated from the same files. Proxer does not read it. Logos are in `web/logos.json`: only
  add one whose owner allows this use, with its credit and terms.

Proxer reads
`https://raw.githubusercontent.com/Bernotese/proxer-hub/gh-pages/index.json`, verifies the checksum
of what it downloads and copies the module into your workspace, where it is yours to read and
change. A published version is never changed or removed, so an installed version can always be
fetched again. The exact format is in Proxer's
[docs/hub.md](https://github.com/Bernotese/proxer/blob/main/docs/hub.md).

Your own hub works the same way: publish an `index.json` in this format anywhere Proxer can reach
and add its URL to `hub.sources` in `proxer.yaml`.

## Versions

Modules and images use `MAJOR.MINOR.PATCH`:

- **PATCH**: a fix that changes nothing for people who use the module
- **MINOR**: new inputs or behaviour, existing machines keep working without a change
- **MAJOR**: an input was renamed or removed, or a machine needs attention after the update

`min_proxer` is the oldest Proxer version the module works with. Raise it when the module starts
to use something newer (a step type, a filter, a context value).

## Contributing a module

1. Fork, then create `modules/<id>/module.yaml`. The format, the step types and the rules are in
   [docs/modules.md](https://github.com/Bernotese/proxer/blob/main/docs/modules.md). The easiest
   way to write one is Proxer's module editor: build and try it in your own workspace, then copy
   the folder `modules/<id>/` from there.
2. Set `version: 1.0.0`, `min_proxer` (the Proxer version you tested with), a `description`, a
   `category` and a `label` for every input.
3. Write the README: `python tools/hub.py readme <id>` generates one from `module.yaml`; add what
   a person should know before using the module.
4. Check it locally (below), then open a pull request.

What a module must do:

- **Check, then fix.** Running it twice changes nothing the second time. Every `command` step has
  `creates`, `unless` or `onlyif`.
- **Quote** every value that goes into a shell line with `| quote`.
- **Say what must answer** with `checks`: a page, a port or a command. Proxer asks after every run and then every
  few minutes, so a run that ends green means that the service works. Without a login and without secrets.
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

### Checking locally

```bash
python3 -m venv .venv
.venv/bin/pip install "proxer @ git+https://github.com/Bernotese/proxer@main#subdirectory=backend" pytest ruff
.venv/bin/python tools/hub.py validate           # every module, image and set is well formed
.venv/bin/pytest -q                              # the module tests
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
