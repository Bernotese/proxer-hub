# Grafana

Grafana dashboards from the official Grafana repository, with Prometheus and Loki as data sources and dashboards for machines and logs.

Installs Grafana from apt.grafana.com and writes /etc/grafana/grafana.ini (everything not listed
here keeps Grafana's default). Grafana restarts when the file changes.

The admin password is used when Grafana starts for the first time. Leave it empty and Grafana
starts with admin / admin and asks for a new password at the first login. Changing the input later
does not change an existing admin's password (do that in Grafana, or with
`grafana cli admin reset-admin-password`).

Data sources: when the modules Prometheus and Loki are on the same machine, Grafana gets them as the
data sources Prometheus and Loki by itself (127.0.0.1:9090 and 127.0.0.1:3100). Fill in the URLs
when they are on another machine, or listen on another port or address. Prometheus becomes the
default. What you made by hand, in Grafana or in a provisioning file of your own, is left alone: when
there is a data source of the same name already, or another default, the ones found by themselves
step back. A URL you fill in counts
in any case and replaces a data source of that name. Everybody who can open Grafana can then read
these metrics and logs, with "Read access without login" that is everybody in the network.

"Dashboards for machines and logs" adds the folder Proxer with the dashboards Machines (CPU, memory,
disks, network; needs metrics from the modules Alloy or Node exporter) and Logs (needs Loki and
Alloy). They cannot be changed in Grafana, only copied ("Save as copy"), because an update of the
module replaces them.

Plugins are installed by id (grafana-clock-panel); plugins taken out of the list stay installed.

Behind a reverse proxy set "Public URL" to the address people use, so links and redirects are right.
"Listen address" 127.0.0.1 keeps Grafana reachable through the proxy only.

Removing the module takes Grafana, its settings and the dashboards Machines and Logs off the machine.
/var/lib/grafana stays, with the users, passwords, plugins and the dashboards you made; they are
there again when the module comes back. The repository apt.grafana.com stays, Loki and Alloy use it too.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Ports:** 3000/tcp (Web UI)
- **More:** https://grafana.com/docs/grafana/latest/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Edition | `edition` | choice: oss, enterprise | `"oss"` | Enterprise is the same without a licence, plus the option to add one |
| Port | `port` | int | `3000` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Domain | `domain` | string |  | Empty = the machine's name |
| Public URL | `root_url` | string |  | Set it behind a reverse proxy |
| Admin user | `admin_user` | string | `"admin"` |  |
| Admin password | `admin_password` | secret |  | Used at the first start only; empty = admin (Grafana asks for a new one) |
| Visitors may create an account | `allow_sign_up` | bool | `false` |  |
| Read access without login (role Viewer) | `anonymous` | bool | `false` |  |
| Prometheus URL | `prometheus_url` | string |  | Adds Prometheus (metrics) as a data source; empty = Prometheus on this machine, if it is there |
| Loki URL | `loki_url` | string |  | Adds Loki (logs) as a data source; empty = Loki on this machine, if it is there |
| Dashboards for machines and logs | `dashboards` | bool | `true` |  |
| Plugins | `plugins` | list |  | Plugin ids, e.g. grafana-clock-panel |

## What it does on the machine

1. Prerequisites
2. Grafana repository
3. Grafana
4. Settings
5. Program for the data sources
6. Data sources
7. Dashboard Machines
8. Dashboard Machines removed
9. Dashboard Logs
10. Dashboard Logs removed
11. Folder of the dashboards
12. Folder of the dashboards removed
13. Plugins
14. Grafana running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web interface

## Removal

What a run does to take it off a machine:

1. Grafana stopped
2. Grafana
3. Configuration
