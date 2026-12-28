# SSH server

Configures the OpenSSH server (port, logins, forwarding, modern crypto, banner, extra keys) without locking Proxer out.

Writes /etc/ssh/sshd_config.d/05-proxer-ssh.conf. sshd uses the first value it reads for most
settings and reads the drop-ins in name order, so this file wins over the main sshd_config,
cloud-init's 50-cloud-init.conf and the SSH hardening module's 10-proxer.conf. The new file is checked
with `sshd -t` before it is put in place: when sshd rejects it, the old file stays and the step
fails with sshd's message. sshd is then reloaded (on Ubuntu 22.10 and later, where ssh.socket
listens instead of sshd, the socket is restarted when the port changes).

Proxer keeps access: public key login stays on, the machine's user (Access tab) is always added
to "Allowed users" and its group to "Allowed groups", and root login is never turned off while
Proxer logs in as root. sshd always listens on the SSH port of the machine (Access tab, 22 by
default) as well as on the port set here.

Changing the port: set it here and tick the confirmation, then run Configure. sshd now listens
on both ports. Then set the same port as the machine's SSH port (Access tab) and run Configure
again: Proxer connects on the new port and sshd stops listening on the old one. With the firewall
module (ufw) on the machine, the new port is allowed in ufw as well. Your own SSH clients need
`-p <port>` or a `Port` line in ~/.ssh/config.

Modern crypto limits key exchange, ciphers and MACs to current algorithms (curve25519, sntrup761
and, on OpenSSH 9.9+, ML-KEM; ChaCha20-Poly1305 and AES-GCM/CTR; encrypt-then-MAC SHA-2). Very old
clients (OpenSSH before 6.5, old PuTTY) may then fail to connect.

Extra keys: one per line as `user key`, e.g. `alice ssh-ed25519 AAAA... laptop`. Keys are added
to the user's ~/.ssh/authorized_keys; keys taken out of the list stay until removed by hand.

- **Category:** Security
- **Runs on:** ubuntu, debian
- **Ports:** 22/tcp (SSH)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `22` |  |
| I changed the port on purpose (see notes) | `confirm_port` | bool | `false` | Needed for any port other than 22 |
| Allow password login | `password_auth` | bool | `false` | Has an effect only with "Public keys only" off |
| Public keys only (no password, no keyboard-interactive) | `pubkey_only` | bool | `true` |  |
| Root login | `permit_root_login` | choice: prohibit-password, no, forced-commands-only, yes | `"prohibit-password"` |  |
| Allowed users | `allow_users` | list |  | Empty = everyone; the machine's user is always added |
| Allowed groups | `allow_groups` | list |  | Empty = every group; the machine's user's group is always added |
| Login attempts per connection | `max_auth_tries` | int | `3` |  |
| Seconds to log in | `login_grace_time` | int | `30` | 0 = no limit |
| Keepalive interval (seconds) | `client_alive_interval` | int | `300` | 0 = off |
| Missed keepalives before disconnect | `client_alive_count_max` | int | `3` |  |
| X11 forwarding | `x11_forwarding` | bool | `false` |  |
| Agent forwarding | `agent_forwarding` | bool | `false` |  |
| TCP forwarding (ssh -L / -R tunnels) | `tcp_forwarding` | bool | `true` |  |
| Modern crypto only (key exchange, ciphers, MACs) | `modern_crypto` | bool | `true` |  |
| Show the last login after logging in | `print_last_log` | bool | `true` |  |
| Banner before login | `banner` | text |  | Shown before the password/key prompt; empty = none |
| Extra authorized keys | `authorized_keys` | text |  | One per line: user key [comment] |
| Extra sshd settings | `extra_config` | text |  | One setting per line, e.g. MaxSessions 20; Match blocks are not allowed here |

## What it does on the machine

1. Port change confirmed
2. Install the OpenSSH server
3. Banner
4. Banner removed
5. New sshd settings
6. sshd settings checked and in place
7. Extra authorized keys
8. ufw allows the SSH port (only when ufw is installed)

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- SSH port
