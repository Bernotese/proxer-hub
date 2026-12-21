# Database dumps

Dumps every PostgreSQL, MariaDB and MySQL database it finds once a day, on the machine and in Docker containers.

There is nothing to list: every run looks for database servers and dumps each of their databases into
its own compressed SQL file, plus one file with the users and their rights. It finds servers installed
on the machine and those in running Docker containers (official images and images that use the same
variables, such as POSTGRES_USER or MARIADB_ROOT_PASSWORD). A new database is part of the next run.

The files are in /var/backups/databases/<server>/<database>-<date>.sql.gz, readable by root only. Old
files are deleted after the days you set, but only for a server whose new dumps all worked. The files of
a server that no longer exists stay until you delete them. Dumps do not stop the databases.

The dumps are on the same machine as the databases. Copy them to another place, for example with the
module restic-backup, which includes this folder by default and waits until the dumps are done.

- Dump now: `systemctl start proxer-db-dump`, result: `journalctl -u proxer-db-dump`
- Restore PostgreSQL: `zcat FILE | sudo -u postgres psql` (the file creates the database: rename or drop the old one first)
- Restore MariaDB or MySQL: `zcat FILE | sudo mysql` (replaces the tables that are in the file)
- In a container: `zcat FILE | docker exec -i NAME psql -U USER postgres`, or `mariadb -uroot -p...`

When a run fails, for example because a server on the machine is stopped, the next check in Proxer
reports it, and applying the module starts the dump again. A stopped container is not a failure.

- **Category:** Backup
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Time of day | `time` | string | `"02:30"` |  |
| Keep for (days) | `keep_days` | int | `7` |  |
| Folder | `directory` | string | `"/var/backups/databases"` | A folder of its own: it is made readable by root only |
| Databases in Docker containers | `containers` | bool | `true` |  |
| Leave out (databases) | `exclude` | list |  | Database names, * matches anything: test_* |

## What it does on the machine

1. Dump folder
2. Dump script
3. Settings
4. Service
5. Timer
6. Timer running
7. Last dump did not fail

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Dump timer
- Last dump
