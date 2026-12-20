# Login message (MOTD)

Replaces the distribution's login message with a fast, colourful status screen for the machine.

Turns off the vendor message (Ubuntu's news, help, Landscape, ESM and upgrade notices in
/etc/update-motd.d and the motd-news timer; Debian's uname line and the license text in
/etc/motd) and installs /etc/update-motd.d/00-proxer, which pam_motd runs at every login on
Ubuntu and Debian. Vendor scripts are made non-executable, not deleted; a package update that
brings them back shows up as drift and is fixed on the next run.

The screen is plain bash with no network calls and no heavy tools (it reads /proc, `df -l`,
`ip`, `last` and, if installed, `docker ps`), so it takes well under 200 ms. Pending updates come
from a small counter that apt runs after every `apt-get update` and package change
(/etc/apt/apt.conf.d/99proxer-motd), so no apt work happens at login. Network file systems are
left out of the storage list (a hanging NFS server cannot block logins).

Colours: 256 colours work in every current terminal, truecolor gives smooth gradients; `none`
prints plain text. Run `sudo /etc/update-motd.d/00-proxer` to see it, with NO_COLOR=1 for plain
text or PROXER_MOTD_COMPACT=1 for the two-line version.

Sample (plain text):

  ╦═╗╔═╗╦ ╦╔╦╗╔═╗╦═╗╔═╗ ╗
  ╠╦╝║ ║║ ║ ║ ║╣ ╠╦╝║ ║ ║
  ╩╚═╚═╝╚═╝ ╩ ╚═╝╩╚═╚═╝ ╩
  ▸ router01 · vm 105 · managed by Proxer

┌─ system ───────────────────────────────────────────────
│ os       Ubuntu 24.04.1 LTS · kernel 6.8.0-49-generic
│ uptime   3d 4h 12m · load 0.08 0.03 0.01 · 2× AMD EPYC 7302 16-Core
│ memory   ██████░░░░░░░░░░░░░░ 612M / 1.9G 31%
├─ storage ──────────────────────────────────────────────
│ /        █████░░░░░░░░░░░░░░░ 7.1G / 31G 23%
├─ network ──────────────────────────────────────────────
│ ens18    192.168.1.50/24
│ ens19    10.10.0.1/24
├─ status ───────────────────────────────────────────────
│ updates  12 pending (3 security)
│ docker   5 of 6 containers running
│ login    alice from 192.168.1.10 · Sat Dec 13 10:02
└─ proxer  apt, journald, router, ssh, motd, zsh

- **Category:** System
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Banner | `banner` | choice: builtin, figlet, none | `"builtin"` | builtin = box-drawing letters (no package needed), figlet = installs figlet |
| Banner text | `banner_text` | string |  | Empty = the machine's name (letters, digits, -) |
| Colours | `colors` | choice: 256, truecolor, none | `"256"` |  |
| Accent colour | `accent` | choice: cyan, green, amber, purple, red, blue, mono | `"cyan"` |  |
| Compact (two lines instead of the full screen) | `compact` | bool | `false` |  |
| Custom message | `message` | text |  | Shown under the banner, e.g. who owns the machine |
| Show Docker containers (when Docker is installed) | `show_docker` | bool | `true` |  |
| Turn off the distribution's login messages | `disable_vendor` | bool | `true` |  |

## What it does on the machine

1. Ubuntu motd-news off
2. Ubuntu motd-news timer off
3. Vendor login scripts off
4. Static /etc/motd emptied
5. figlet
6. Update counter
7. Update counter after apt runs
8. First update count
9. Login message
