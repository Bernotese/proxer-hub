# Alloy

Grafana Alloy sends the metrics and logs of a machine to Prometheus and Loki.

Installs Grafana Alloy from apt.grafana.com and writes /etc/alloy/config.alloy. Put it on every
machine you want to watch. It sends

- metrics of the machine (CPU, memory, disks, network) to Prometheus, the same ones as the Node
exporter module, so a machine needs only one of the two;

- the journal of the machine, every service and the kernel, to Loki; on request also log files and
the output of Docker containers.

On the machine that has the modules Prometheus and Loki too, there is nothing to fill in: Alloy uses
127.0.0.1:9090 and 127.0.0.1:3100. Fill in the URLs there only when these listen on another port or
address, or when Prometheus has an "External URL" with a path. On every other machine give the URLs
of the server, e.g. http://monitor.lab:9090 and http://monitor.lab:3100. A URL that is left empty
switches that half off; with both empty the module stops with a message.

Prometheus takes metrics only when its module takes them from other machines (its input "Take
metrics from other machines"). That is so by itself when Alloy is on the server as well.

Everything carries the label `instance` with the name of the machine in Proxer. Metrics have
`job="node"`; logs have `unit` and `level` (journal), `container` (Docker) or `filename` (files), and
`service_name` with whichever of them it is. Unit names with a number that is new every time, such
as session-12.scope, are shortened, so Loki does not get a new log stream for each.

The new configuration is checked with `alloy validate` before it is used. Alloy restarts when it
changes, and goes on where it stopped: at the first start it reads the last 24 hours of the journal.
While Prometheus or Loki cannot be reached it keeps trying and catches up later (metrics of about
the last two hours).

Alloy runs as the user alloy, which may read the journal and the files of the group adm (most of
/var/log). For other log files give that user the right to read them; the check "Log files" says
which ones it cannot read. "Logs of Docker containers" puts the user into the group docker. That
group can start any container and so do everything root can: whoever takes over Alloy then has the
machine. That is why it is off by default.

Alloy opens no port to the network. Its own web page, which shows what it does, is on 127.0.0.1:12345.

Removing the module takes Alloy off the machine. What it has sent stays in Prometheus and Loki,
and its own notes on how far it has read stay in /var/lib/alloy. The repository apt.grafana.com stays,
Grafana and Loki use it too.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **More:** https://grafana.com/docs/alloy/latest/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Prometheus URL | `prometheus_url` | string |  | Empty = Prometheus on this machine; without one, no metrics are sent |
| Loki URL | `loki_url` | string |  | Empty = Loki on this machine; without one, no logs are sent |
| Measure every | `scrape_interval` | string | `"30s"` |  |
| Further log files | `log_files` | list |  | Paths, * is allowed, e.g. /var/log/nginx/*.log |
| Logs of Docker containers | `docker_logs` | bool | `false` | Gives Alloy access to Docker, which is as good as root on this machine |
| Port of Alloy's own page | `port` | int | `12345` | On 127.0.0.1 only |
| Extra configuration | `extra_config` | text |  | Alloy components, added as they are; send to prometheus.remote_write.proxer.receiver or loki.write.proxer.receiver |

## What it does on the machine

1. Somewhere to send to
2. Prerequisites
3. Grafana repository
4. Alloy
5. Access to Docker
6. No access to Docker
7. Start options
8. New configuration
9. Configuration checked and in place
10. Alloy running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Alloy is running
- Metrics arrive in Prometheus
- Loki can be reached
- Log files

## Removal

What a run does to take it off a machine:

1. Alloy stopped
2. No access to Docker
3. Alloy
4. Configuration
