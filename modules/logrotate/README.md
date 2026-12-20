# Log rotation (logrotate)

How often log files are rotated, how many are kept, and rotation for your own log files.

Installs logrotate and sets the global defaults in /etc/logrotate.conf (how often, how many old
files, compression). Packages bring their own rules in /etc/logrotate.d; those keep their own
settings where they name them.

"Own log files" rotates further files with the settings below them, written to
/etc/logrotate.d/proxer. Paths may contain wildcards (/var/log/myapp/*.log). copytruncate is for
programs that keep their log file open and cannot be told to reopen it.

The rules are checked with `logrotate -d` after a change; the step fails with logrotate's message
when it rejects them. Container logs are not handled here: see the Docker module's log rotation.

- **Category:** System
- **Runs on:** ubuntu, debian
- **More:** https://github.com/logrotate/logrotate

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Rotate | `frequency` | choice: daily, weekly, monthly | `"weekly"` |  |
| Old files kept | `rotate` | int | `4` |  |
| Compress old files | `compress` | bool | `true` |  |
| Date instead of a number in the file name | `dateext` | bool | `false` |  |
| Own log files | `paths` | list |  | e.g. /var/log/myapp/*.log |
| Own log files: rotate | `paths_frequency` | choice: daily, weekly, monthly | `"weekly"` |  |
| Own log files: old files kept | `paths_rotate` | int | `8` |  |
| Own log files: also rotate above this size | `paths_max_size` | string |  | e.g. 100M; empty = by time only |
| Own log files: copy and truncate instead of moving | `copytruncate` | bool | `false` |  |

## What it does on the machine

1. Install logrotate
2. How often
3. Old files kept
4. Compression
5. Date in the file name
6. Own log files
7. Own log files removed
8. Daily run
