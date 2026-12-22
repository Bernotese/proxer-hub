# Container exporter (cAdvisor)

Prometheus metrics of every Docker container (CPU, memory, network, disk) on port 9338. Needs the docker module.

Runs Google's cAdvisor as a Compose stack in /opt/cadvisor. In the Prometheus module add the
machine under "Further scrape jobs": containers=<machine>:9338. The metrics carry the container's
name, its image, its Compose project and service as labels. Metrics of the machine itself come
from the Node exporter module.

cAdvisor gets the machine's file system (read-only) and Docker's socket, and its page shows what
runs here without a login. Keep the port inside your network: "Listen address" limits
it to one address of the machine. Docker publishes ports past ufw, so the firewall module does not
protect it.

"Version" is a fixed image tag, so an update happens when you change it. When an input changes,
Proxer pulls the image and recreates the container.

- **Category:** Monitoring
- **Runs on:** ubuntu, debian
- **Needs:** [docker](../docker)
- **Ports:** 9338/tcp (Metrics and web UI)
- **More:** https://github.com/google/cadvisor

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Port | `port` | int | `9338` | cAdvisor's usual 8080 is often taken |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |
| Version | `version` | string | `"v0.61.1"` | A tag of ghcr.io/google/cadvisor |
| Measure every (seconds) | `interval` | int | `15` | Lower is more exact and costs more CPU |

## What it does on the machine

1. Stack folder
2. compose.yaml
3. Running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Metrics
