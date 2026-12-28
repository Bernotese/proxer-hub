# Prometheus

Prometheus server that collects metrics from node exporters and other targets and keeps them for a set time.

Installs Prometheus from the distribution and writes /etc/prometheus/prometheus.yml. The new file
is checked with `promtool check config` before Prometheus is restarted: when promtool rejects it,
the step fails with its message and the running Prometheus keeps its old configuration.

"Node exporter targets" are machines with the Node exporter module: host or host:port (9100 when
left out), e.g. web01.lab, 192.168.1.20:9100. "Further scrape jobs" takes one job per line as
`name=host:port,host:port`, optionally with a metrics path: `name=/path=host:port`. Anything more
special goes into "Extra scrape configs" as YAML, added to `scrape_configs` as it is.

Machines with the Alloy module are not listed here: they send their metrics by themselves. For that
"Take metrics from other machines" has to be on. auto means: on when Alloy is on this machine as
well, as in the module set monitoring, otherwise off. While it is on, whoever reaches the port
can also write metrics.

The web UI and API have no login. Keep the port inside your network (firewall module, "Listen
address") or put a reverse proxy with authentication in front. Data is in /var/lib/prometheus;
"Keep data for" and "Maximum size" limit it (whichever is reached first).

Grafana on the same machine finds Prometheus by itself; on another one give the Grafana module this
server's URL as "Prometheus URL".

Removing the module takes Prometheus and its configuration off the machine. The metrics stay in
/var/lib/prometheus and are there again when the module comes back. The package
prometheus-node-exporter, which the distribution installs along with Prometheus, stays too.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Ports:** 9090/tcp (Web UI and API)
- **More:** https://prometheus.io

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `9090` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| External URL | `external_url` | string |  | How people reach it, when it is behind a reverse proxy |
| Keep data for | `retention` | string | `"15d"` | e.g. 15d, 12w, 1y |
| Maximum size | `retention_size` | string |  | e.g. 10GB; empty = no size limit |
| Scrape interval | `scrape_interval` | string | `"15s"` |  |
| Collect Prometheus' own metrics | `scrape_self` | bool | `true` |  |
| Node exporter targets | `node_targets` | list |  | host or host:port, e.g. web01.lab, 192.168.1.20:9100 |
| Further scrape jobs | `jobs` | text |  | One per line: name=host:port,host:port (or name=/metrics/path=host:port) |
| Take metrics from other machines | `remote_write` | choice: auto, always, never | `"auto"` | For the Alloy module (remote write); auto = when Alloy is on this machine too |
| Alertmanagers | `alertmanagers` | list |  | host:port, e.g. 127.0.0.1:9093 |
| Rule files | `rule_files` | list |  | Paths on the machine, e.g. /etc/prometheus/rules/*.yml |
| Extra scrape configs (YAML) | `extra_scrape_configs` | text |  | A YAML list of scrape configs, added as it is |

## What it does on the machine

1. Install Prometheus
2. Start options
3. New configuration
4. Configuration checked and in place
5. Prometheus running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Prometheus is ready

## Removal

What a run does to take it off a machine:

1. Prometheus stopped
2. Prometheus
3. Configuration
