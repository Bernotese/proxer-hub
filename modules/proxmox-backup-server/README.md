# Proxmox Backup Server

Proxmox Backup Server with a datastore on a NAS (NFS), and the accounts Proxer and Proxmox VE need.

Made for a machine of its own with Debian 13. The page Backups in Proxer sets everything up around it (dataset and
share on the NAS, this machine, retention, schedule); you rarely need to add this module by hand.

The backups are deduplicated and compressed by the backup server itself. Leave ZFS deduplication on the NAS
off: it would only cost memory.

The share has to be empty, or hold the datastore of an earlier backup server: that one is taken over with all its
backups, so this machine can be rebuilt at any time. The NAS must allow root on this machine ("maproot root" on
TrueNAS), because the server hands the folder to its own account (UID 34).

A new datastore starts with 65536 folders. On a NAS with hard disks this can take up to an hour, once.

Web interface: https://<this machine>:8007, log in as proxer@pbs with realm "Proxmox Backup authentication
server". The account for Proxmox VE (pve@pbs) can write and read backups, but not remove them, so a broken-into
Proxmox host cannot delete the backups.

Without a subscription Proxmox shows a reminder at the login. The repository without subscription is fine for a
homelab, Proxmox recommends the enterprise repository for production.

- **Category:** Backup
- **Runs on:** debian
- **Ports:** 8007/tcp (Web UI)
- **More:** https://www.proxmox.com/en/products/proxmox-backup-server/overview

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Datastore | `datastore` | string | `"backup"` |  |
| NFS share for the backups | `nfs` | string |  | Empty = on this machine's own disk |
| Password of proxer@pbs | `password` | secret |  | Proxer manages the server with it Required. |
| Password of pve@pbs | `storage_password` | secret |  | Proxmox VE stores the backups with it Required. |
| Use the enterprise repository | `subscription` | bool | `false` | Needs a subscription key |

## What it does on the machine

1. Only for Debian 13
2. Tools
3. Key of the Proxmox repository
4. Repository without subscription
5. Enterprise repository on or off
6. Proxmox Backup Server
7. Settings folder
8. Settings
9. Setup script
10. Services
11. Share in /etc/fstab
12. Storage mounted
13. Datastore
14. Datastore is complete
15. Accounts and rights

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web interface
- Backup service
