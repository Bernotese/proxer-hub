# SSH hardening

SSH logins with keys only and no root password login.

Writes /etc/ssh/sshd_config.d/10-proxer.conf: no password and no keyboard-interactive logins, root
only with a key. Proxer itself connects with its key, so it keeps access. The file is checked with
`sshd -t` before sshd is reloaded.

For everything else about sshd (port, allowed users, forwarding, crypto, banner) use the SSH server
module; its settings win over this file. Switching "Enabled" off removes the file again.

It is part of the set "Base setup" (`base`), which the
setup at the first login puts into the baseline (Modules → Baseline), so every machine gets it before its own modules.

- **Category:** Security
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Keys only, no root password login | `enabled` | bool | `true` | Off removes the settings again |

## What it does on the machine

1. SSH hardening
