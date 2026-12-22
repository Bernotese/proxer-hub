# Node exporter

Prometheus node exporter for host metrics (CPU, memory, disks, network) on port 9100.

Installs prometheus-node-exporter from the distribution. Point Prometheus at
http://<machine>:9100/metrics, or list the machine under "Node exporter targets" of the Prometheus
module.

"Listen address" limits the exporter to one address of the machine (for example the one in your
management network); empty listens on all of them. With the firewall module (ufw) on the machine,
allow the port there. Extra collectors are switched on by name (systemd, processes, ...), the ones
under "Collectors switched off" are disabled (e.g. wifi, nfs).

The textfile collector reads *.prom files from /var/lib/prometheus/node-exporter, which is where
cron jobs and scripts can drop their own metrics. The settings are written to
/etc/default/prometheus-node-exporter; the service restarts when they change.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Ports:** 9100/tcp (Metrics)
- **More:** https://github.com/prometheus/node_exporter

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `9100` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Extra collectors | `collectors` | list |  | e.g. systemd, processes |
| Collectors switched off | `disabled_collectors` | list |  | e.g. wifi, nfs |
| Further arguments | `extra_args` | string |  | Passed to node_exporter as they are |

## What it does on the machine

1. Install node exporter
2. Settings
3. Node exporter running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Metrics
