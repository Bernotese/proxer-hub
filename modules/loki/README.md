# Loki

Loki stores the logs of all machines in one place and deletes them after a set time.

Installs Loki from apt.grafana.com and runs it as a single program that keeps everything on this
machine's disk, in /var/lib/loki. The new /etc/loki/config.yml is checked with
`loki -verify-config` before Loki is restarted: when Loki rejects it, the step fails with its
message and the running Loki keeps its old configuration. A configuration that was there before is
replaced; logs it kept in another folder stay there, but Loki no longer shows them.

Loki collects nothing by itself. Put the Alloy module on every machine whose logs you want, and
read them in Grafana: the Grafana module adds Loki by itself when both are on the same machine,
otherwise give it this server's URL as "Loki URL".

Loki has no login: whoever reaches the port can read all logs and send new ones. Keep it inside
your network (firewall module, "Listen address") or put a reverse proxy with authentication in
front. The Grafana and Alloy modules look for Loki of the same machine at 127.0.0.1:3100; with
another port or listen address, fill in the URL there.

"Keep logs for" counts for everything that is stored, also for older logs: with a shorter time Loki
deletes what is older, for good. It runs every few minutes and frees the space about two hours
later. Loki has no limit for the size, so watch the disk. Put /var/lib/loki on a disk of its own
(module disks) when there are many logs.

Removing the module takes Loki off the machine and keeps the logs in /var/lib/loki. The repository
apt.grafana.com stays, Grafana and Alloy use it too.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Ports:** 3100/tcp (API)
- **More:** https://grafana.com/docs/loki/latest/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `3100` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Keep logs for | `retention` | string | `"30d"` | e.g. 14d, 8w, 1y, at least 1d; empty = for ever |

## What it does on the machine

1. Prerequisites
2. Grafana repository
3. Loki
4. Folder for the logs
5. New configuration
6. Configuration checked and in place
7. Loki running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Loki is ready

## Removal

What a run does to take it off a machine:

1. Loki stopped
2. Loki
3. Configuration
