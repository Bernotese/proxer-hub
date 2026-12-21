# Remove Snap

Removes snapd from Ubuntu and keeps APT from installing it again.

Purges the package snapd, which every Ubuntu cloud image carries, and blocks it with an APT rule
(/etc/apt/preferences.d/proxer-no-snapd.pref): nothing can pull it in again as a dependency. That
makes one service less to run and update and frees about 80 MB of disk space; it does not make the
machine noticeably faster.

Installed snaps are protected. When the machine has any, or saved snapshots of removed ones, the
module stops with their names and changes nothing, until "Delete installed snaps and their data" is
on. That deletes them with everything in /var/snap and cannot be undone. Ubuntu 22.04 comes with the
LXD snap, so the option is needed there; look first whether LXD is in use (`lxc list`).

It also stops when another package needs snapd, for example Ubuntu's Firefox or Chromium package,
and names it. Ubuntu's own metapackages (such as ubuntu-server-minimal) do not count: they contain
nothing themselves.

While the block is on, those packages cannot be installed from Ubuntu's sources. With it off, the
rule is removed again. Taking the module off a machine does not bring snapd back: delete the rule and
run `apt install snapd`. An upgrade to the next Ubuntu release may bring snapd back; the next run
removes it.

For VMs with Ubuntu only: it is skipped on Debian and does nothing on a physical host.

- **Category:** System
- **Runs on:** ubuntu
- **More:** https://snapcraft.io/docs/installing-snap-on-ubuntu

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Delete installed snaps and their data | `remove_installed` | bool | `false` | Off: the module stops when the machine has snaps. On: they are deleted for good. Needed on Ubuntu 22.04 (LXD snap). |
| Keep APT from installing snapd again | `block` | bool | `true` |  |

## What it does on the machine

1. No snaps in use
2. snapd removed
3. snapd blocked in APT
