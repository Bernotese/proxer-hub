# sudo

Who may use sudo, with or without a password, plus your own sudoers rules and sudo's defaults.

Installs sudo and writes /etc/sudoers.d/60-proxer-sudo. The file is checked with `visudo -c`
before it is put in place: when visudo rejects it, the old file stays and the step fails with
visudo's message, so a typo can never break sudo on the machine.

Proxer keeps access: the machine's user (Access tab) always keeps sudo without a password, which
Proxer needs to run modules.

"Administrators" get full sudo and are asked for their own password, "Administrators without a
password" are not asked. A name starting with % is a group (%admin). The users themselves are
created elsewhere (Users module, cloud-init). "Own rules" are sudoers lines as you would write
them with visudo, e.g. `deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart myapp`.

Defaults: how long a password is remembered, a log of every command in /var/log/sudo.log, and
whether commands run in their own pseudo terminal (use_pty, the default of current sudo versions).

- **Category:** Security
- **Runs on:** ubuntu, debian
- **More:** https://www.sudo.ws

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Administrators (password asked) | `admins` | list |  | Users, or groups as %name |
| Administrators without a password | `nopasswd_admins` | list |  | Users, or groups as %name |
| Own rules | `rules` | text |  | One sudoers line each |
| Minutes a password is remembered | `timestamp_timeout` | int | `15` | 0 = ask every time, -1 = until logout |
| Log every command to /var/log/sudo.log | `log_commands` | bool | `false` |  |
| Run commands in their own pseudo terminal | `use_pty` | bool | `true` |  |
| Password attempts | `passwd_tries` | int | `3` |  |

## What it does on the machine

1. Install sudo
2. Folder for the new rules
3. New sudo rules
4. sudo rules checked and in place
