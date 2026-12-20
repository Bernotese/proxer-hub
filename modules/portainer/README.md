# Portainer

Portainer web UI for Docker, or the Portainer agent for a machine that another Portainer manages. Needs the docker module.

Runs Portainer as a Compose stack in /opt/portainer. Mode "server" is the web UI
(https://<machine>:9443); its data is in /opt/portainer/data. Open it soon after the first start:
Portainer asks you to create the admin user and locks itself after a few minutes without one
(restart the container to get the setup page again).

Mode "agent" runs only the Portainer agent (port 9001). Add the machine in your Portainer server
under Environments → Agent with <machine>:9001. Server and agent both get the Docker socket, which
is full control over Docker on the machine: keep the ports inside your network.

"Image tag" picks the version: lts (long-term support), sts (newest features) or a fixed version
such as 2.33.1. When an input changes, Proxer pulls the image and recreates the container; the
data stays. The edge tunnel port (8000) is only needed for edge agents.

- **Category:** Containers
- **Runs on:** ubuntu, debian
- **Needs:** [docker](../docker)
- **Ports:** 9443/tcp (Web UI (HTTPS), 9001/tcp (Agent (agent mode))
- **More:** https://docs.portainer.io

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Mode | `mode` | choice: server, agent | `"server"` |  |
| Edition | `edition` | choice: ce, ee | `"ce"` | ee = Business Edition (needs a licence key) |
| Image tag | `version` | string | `"lts"` | lts, sts or a version such as 2.33.1 |
| HTTPS port (server) | `https_port` | int | `9443` |  |
| HTTP port (server) | `http_port` | int | `0` | 0 = off; 9000 is Portainer's usual one |
| Edge tunnel port (server) | `edge_port` | int | `0` | 0 = off; 8000 is Portainer's usual one |
| Agent port (agent) | `agent_port` | int | `9001` |  |
| Listen address | `listen_address` | string |  | Empty = every address of the machine |

## What it does on the machine

1. Stack folder
2. compose.yaml
3. Running
