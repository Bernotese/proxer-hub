# Docker

Docker Engine and the compose plugin from the official Docker repository, with log rotation.

Installs Docker CE from download.docker.com for the guest's distribution and release.
Log rotation keeps container logs from filling the disk (json-file driver, size and count below);
changing it restarts Docker, containers with a restart policy come back by themselves.

A Docker from the distribution (docker.io) is replaced: images, volumes and containers stay, containers
without a restart policy stay stopped afterwards.

- **Category:** Containers
- **Runs on:** ubuntu, debian
- **More:** https://docs.docker.com/engine/install/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Users in the docker group | `users` | list |  | Empty = the machine's user |
| Rotate container logs | `log_rotation` | bool | `true` |  |
| Log file size | `log_max_size` | string | `"10m"` |  |
| Log files kept | `log_max_files` | int | `3` |  |

## What it does on the machine

1. Prerequisites
2. Docker repository
3. No packages of the distribution in the way
4. Docker Engine
5. Log rotation
6. Docker running
7. Users in the docker group

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Docker answers
