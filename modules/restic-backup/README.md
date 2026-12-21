# restic backup

Encrypted daily backup of folders to a NAS, an S3 storage, an SFTP or a REST server with restic.

Backs up the folders every day, encrypted on the machine and without storing the same data twice.
Old backups are thinned out by the numbers below, and once a week restic checks the repository.
/var/backups is part of the default folders, and with it the dumps of the module database-dumps.

Without the repository password nobody can read the backup, you included. It is in Proxer's secret
store: keep a copy outside of this server, for example in your password manager. Several machines can
share one repository when they have the same password; each machine only thins out its own backups.

Where the backup goes ("Repository"):

- NAS over NFS: `/mnt/nas/restic`, mounted with the module nfs
- S3 or compatible: `s3:https://s3.example.org/bucket`, with access key and secret key
- REST server: `rest:https://nas.lab:8000/repo`, user and password go into the two key fields
- SFTP: `sftp:backup@nas.lab:/backup/restic`; root of this machine needs an SSH key without a passphrase
  that the server accepts, and must have connected once (known_hosts)

A folder on the machine's own system disk is refused, because it would be lost together with the machine,
and because that is where the data lands when the NAS is not mounted. The repository is created once;
if it cannot be reached later, the backup fails and never starts an empty new one.

- Back up now: `systemctl start proxer-restic`, result: `journalctl -u proxer-restic`
- List: `proxer-restic snapshots` (any restic command works like this, as root)
- Restore: `proxer-restic restore latest --host $(hostname) --target /tmp/restore --include /etc`

When a backup fails, the next check in Proxer reports it, and applying the module starts it again.
Files of a running database are not a usable backup: use database-dumps for those.

- **Category:** Backup
- **Runs on:** ubuntu, debian
- **More:** https://restic.net

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Repository | `repository` | string |  | Folder on a mounted NAS, s3:…, sftp:… or rest:… (no passwords in here) Required. |
| Repository password | `password` | secret |  | Encrypts the backup. Keep a copy elsewhere Required. |
| Access key (S3) or user (REST) | `access_key` | string |  |  |
| Secret key (S3) or password (REST) | `secret_key` | secret |  |  |
| Folders | `paths` | list | `["/etc", "/home", "/root", "/opt", "/srv", "/var/backups"]` |  |
| Leave out | `exclude` | list | `["*.tmp", ".cache", "node_modules"]` | Names, paths or patterns, as restic's --exclude |
| Time of day | `time` | string | `"03:30"` | Starts up to 15 minutes later, so that not all machines start at once |
| Daily backups kept | `keep_daily` | int | `7` |  |
| Weekly backups kept | `keep_weekly` | int | `4` |  |
| Monthly backups kept | `keep_monthly` | int | `6` | All three 0 = keep everything |
| Check the repository once a week | `check` | bool | `true` |  |
| Allow a repository on the system disk | `allow_local` | bool | `false` |  |

## What it does on the machine

1. Install restic
2. Settings folder
3. Backup script
4. Settings
5. Repository
6. Service
7. Timer
8. Timer running
9. Last backup did not fail

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Backup timer
- Last backup
