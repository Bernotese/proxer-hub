# Journal (journald)

Limits how much disk space and time the systemd journal keeps.

Writes /etc/systemd/journald.conf.d/10-proxer.conf and restarts systemd-journald when it changed.
Only the settings you fill in are written; an empty field keeps the distribution's default. With
every field empty the file is removed.

Sizes are numbers with K, M or G (500M, 2G). "Keep entries for" takes systemd time spans such as
2week, 1month or 90d. Storage: persistent keeps the journal on disk (/var/log/journal), volatile
only in memory until the next reboot, auto on disk when /var/log/journal exists.

It is part of the set "Base setup" (`base`), which the
setup at the first login puts into the baseline (Modules → Baseline), so every machine gets it before its own modules.

- **Category:** System
- **Runs on:** ubuntu, debian
- **More:** https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Journal size limit | `max_use` | string | `"500M"` | e.g. 500M or 2G; empty = distribution default |
| Disk space to keep free | `keep_free` | string |  | e.g. 1G; empty = distribution default |
| Size of one journal file | `max_file_size` | string |  | e.g. 50M; empty = distribution default |
| Keep entries for | `retention` | string |  | e.g. 2week, 1month, 90d; empty = no time limit |
| Storage | `storage` | choice: default, persistent, volatile, auto, none | `"default"` |  |
| Compress large entries | `compress` | bool | `true` |  |
| Forward to syslog (rsyslog) | `forward_to_syslog` | bool | `false` |  |

## What it does on the machine

1. Journal settings
2. Journal settings removed (every field empty)
