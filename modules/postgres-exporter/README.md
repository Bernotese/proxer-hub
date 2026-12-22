# PostgreSQL exporter

Prometheus metrics of the PostgreSQL server on the same machine, on port 9187.

Installs prometheus-postgres-exporter from the distribution, next to a PostgreSQL on the same
machine (module postgresql). It connects over the local socket as the database role prometheus,
which the module creates without a password. The role is a member of pg_monitor: it reads
statistics, not the contents of your tables.

In the Prometheus module add the machine under "Further scrape jobs": postgres=<machine>:9187.
The metric pg_up is 1 while the database answers.

The metrics have no login. "Listen address" limits the exporter to one address of the machine;
empty listens on all of them. With the firewall module (ufw), allow the port there. The settings
are written to /etc/default/prometheus-postgres-exporter; the service restarts when they change.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Needs:** [postgresql](../postgresql)
- **Ports:** 9187/tcp (Metrics)
- **More:** https://github.com/prometheus-community/postgres_exporter

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `9187` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Further arguments | `extra_args` | string |  | Passed to postgres_exporter as they are, e.g. --collector.long_running_transactions |

## What it does on the machine

1. Install PostgreSQL exporter
2. Database role for the exporter
3. Settings
4. PostgreSQL exporter running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Metrics
- Exporter reaches the database
