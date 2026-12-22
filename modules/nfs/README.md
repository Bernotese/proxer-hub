# NFS mounts

Mounts NFS shares (e.g. from a NAS) through /etc/fstab, optionally as systemd automounts.

Installs nfs-common and adds one /etc/fstab line per share, creates the mount point and mounts
it right away. A line is `server:/export /mount/point` with optional mount options as a third
column; without them the options below are used (plus `vers=` when a version is chosen).

Automount adds `noauto,x-systemd.automount`: the share is mounted on first access and unmounted
after the idle time, so a NAS that is off does not delay booting. Changed options take effect
at the next mount (reboot, or `umount` and `mount` the share).

To take a share away, list its mount point under "Remove": it is unmounted and its fstab line is
deleted. Taking it out of the list alone leaves it mounted. The NFS server must allow the
machine's address (the export's client list); with root_squash, root on this machine cannot
write files it does not own on the share.

A machine can have the module several times, each with its own name and shares: Proxer adds a copy for an
app that keeps its data on a NAS. Removing the module unmounts its shares; nothing on them changes.

- **Category:** Storage
- **Runs on:** ubuntu, debian
- **Several on one machine:** yes, told apart by `name`

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Name of this list | `name` | string | `"shares"` |  |
| Shares | `mounts` | text |  | One per line: server:/export /mount/point [options]; # starts a comment |
| Mount options | `options` | string | `"defaults,_netdev"` | Used for lines without options |
| NFS version | `version` | choice: , 4.2, 4.1, 4, 3 |  | Empty = negotiate (newest the server offers) |
| Automount on access (systemd) | `automount` | bool | `false` |  |
| Automount idle time (seconds) | `idle_timeout` | int | `600` | 0 = stay mounted |
| Remove (mount points) | `remove` | list |  | Unmounted and taken out of /etc/fstab |

## What it does on the machine

1. Install the NFS client
2. Mount point
3. fstab entry
4. Mounted
5. Automount active
6. Unmount removed shares
7. fstab entry removed

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Share (each)
- Automount (each)

## Removal

What a run does to take it off a machine:

1. Unmounted
2. fstab entry
