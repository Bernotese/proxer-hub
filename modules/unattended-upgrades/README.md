# Unattended upgrades

Installs security updates automatically every day, with an optional reboot when one needs it.

Installs unattended-upgrades and switches on the daily run (/etc/apt/apt.conf.d/20auto-upgrades).
Its own settings are in /etc/apt/apt.conf.d/52proxer-unattended-upgrades, so the file of the
distribution stays as it is.

By default only security updates are installed. "All updates" adds every package source the machine
has, also third-party ones such as Docker's. Packages under "Never upgraded" are held back
(the names are regular expressions, as unattended-upgrades reads them).

With automatic reboot on, the machine restarts at the given time (its local time, see the timezone
module) when an update needs it. Without it, a pending reboot shows on the Updates page.

Switching "Enabled" off removes the package and both files again. It is part of the set "Base setup"
(`base`), which the setup at the first login puts into the baseline (Modules → Baseline).

- **Category:** System
- **Runs on:** ubuntu, debian
- **More:** https://wiki.debian.org/UnattendedUpgrades

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Enabled | `enabled` | bool | `true` | Off removes unattended-upgrades and its settings |
| All updates, not only security updates | `all_updates` | bool | `false` |  |
| Reboot automatically when an update needs it | `auto_reboot` | bool | `false` |  |
| Reboot time | `reboot_time` | string | `"04:00"` | HH:MM, local time |
| Remove kernels that are no longer used | `remove_unused_kernels` | bool | `true` |  |
| Remove dependencies that are no longer needed (autoremove) | `remove_unused_dependencies` | bool | `false` |  |
| Never upgraded | `blacklist` | list |  | Package names (regular expressions), e.g. docker-ce, linux- |
| Report by mail to | `mail` | string |  | Needs a working mail setup on the machine; empty = no mail |
| Mail only when something failed | `mail_only_on_error` | bool | `true` |  |

## What it does on the machine

1. Unattended upgrades
2. Daily update schedule
3. Upgrade settings
4. Upgrade settings removed
