# Timezone

Sets the machine's timezone.

Sets the timezone with timedatectl. Logs, cron jobs and the reboot time of unattended upgrades use
the machine's local time.

It is part of the set "Base setup" (`base`), which the
setup at the first login puts into the baseline (Modules → Baseline), so every machine gets it before its own modules.

- **Category:** System
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Timezone | `timezone` | string | `"Europe/Berlin"` | IANA name, e.g. Europe/Berlin or UTC |

## What it does on the machine

1. Timezone
