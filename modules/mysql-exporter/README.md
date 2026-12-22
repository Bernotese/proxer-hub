# MySQL and MariaDB exporter

Prometheus metrics of the MariaDB or MySQL server on the same machine, on port 9104.

Installs prometheus-mysqld-exporter from the distribution, next to a MariaDB or MySQL server on
the same machine; it works with both. It connects over the local socket as the database user
prometheus@localhost. The module creates that user with a random password, which exists only on the
machine in /etc/prometheus-mysql-exporter.cnf. The user reads the server's status, not the contents
of your tables.

To create the user, the module logs in to the database as root without a password, as a fresh
installation allows. When root needs one, put it into /root/.my.cnf first.

"Size of every table" adds the size and row count per table. For that the user gets read access to
all databases, and with many tables every scrape takes longer.

In the Prometheus module add the machine under "Further scrape jobs": mysql=<machine>:9104.
The metric mysql_up is 1 while the database answers.

The metrics have no login. "Listen address" limits the exporter to one address of the machine;
empty listens on all of them. With the firewall module (ufw), allow the port there. The settings
are written to /etc/default/prometheus-mysqld-exporter; the service restarts when they change.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Ports:** 9104/tcp (Metrics)
- **More:** https://github.com/prometheus/mysqld_exporter

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `9104` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Socket of the database | `socket` | string | `"/run/mysqld/mysqld.sock"` |  |
| Size of every table | `table_sizes` | bool | `false` | Gives the exporter's user read access to all databases |
| Further arguments | `extra_args` | string |  | Passed to mysqld_exporter as they are, e.g. --collect.info_schema.innodb_metrics |

## What it does on the machine

1. Database server on this machine
2. Install MySQL exporter
3. Login of the exporter
4. Database user for the exporter
5. Settings
6. MySQL exporter running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Metrics
- Exporter reaches the database
