# Grafana

Grafana dashboards from the official Grafana repository, with an optional Prometheus data source.

Installs Grafana from apt.grafana.com and writes /etc/grafana/grafana.ini (everything not listed
here keeps Grafana's default). Grafana restarts when the file changes.

The admin password is used when Grafana starts for the first time. Leave it empty and Grafana
starts with admin / admin and asks for a new password at the first login. Changing the input later
does not change an existing admin's password (do that in Grafana, or with
`grafana cli admin reset-admin-password`).

With a "Prometheus URL" (e.g. http://127.0.0.1:9090 when the Prometheus module is on the same
machine) a data source named Prometheus is provisioned and set as default. Plugins are installed by
id (grafana-clock-panel); plugins taken out of the list stay installed.

Behind a reverse proxy set "Public URL" to the address people use, so links and redirects are right.
"Listen address" 127.0.0.1 keeps Grafana reachable through the proxy only.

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
| Prometheus URL | `prometheus_url` | string |  | Adds Prometheus as the default data source; empty = none |
| Plugins | `plugins` | list |  | Plugin ids, e.g. grafana-clock-panel |

## What it does on the machine

1. Prerequisites
2. Grafana repository
3. Grafana
4. Settings
5. Prometheus data source
6. Prometheus data source removed
7. Plugins
8. Grafana running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Web interface
