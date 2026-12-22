# APT packages

Packages every machine should have, package sources, an APT proxy and optional upgrades on every run.

Installs the listed packages and removes the ones under "Removed packages". Optional: an APT proxy
(for example apt-cacher-ng), extra package sources and whether recommended packages are installed
along.

Extra sources: one-line entries as in sources.list, written to /etc/apt/sources.list.d/proxer.list.
The signing key of a third-party source must already be on the machine (`signed-by=` in the line);
a module that needs its own repository uses an `apt_repo` step instead.

"Upgrade all packages on every run" is off by default: updates are yours to roll out (Updates page,
or a job with an upgrade step). With it on, every configure run upgrades everything and pending
updates count as drift.

It is part of the set "Base setup" (`base`), which the
setup at the first login puts into the baseline (Modules → Baseline), so every machine gets it before its own modules.

- **Category:** System
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Packages | `packages` | list | `["curl", "htop", "vim"]` |  |
| Removed packages | `absent` | list |  |  |
| Upgrade all packages on every run | `upgrade` | bool | `false` | Off: updates are yours to roll out (Updates page, an upgrade job). On: every configure upgrades everything, and pending updates count as drift. |
| APT proxy | `proxy` | string |  | Empty = direct |
| Install recommended packages along | `install_recommends` | bool | `true` |  |
| Extra package sources | `sources` | text |  | One sources.list line each |

## What it does on the machine

1. APT proxy
2. Recommended packages
3. Extra package sources
4. Package lists after a change of the sources
5. Packages
6. Removed packages
7. Upgrade packages
