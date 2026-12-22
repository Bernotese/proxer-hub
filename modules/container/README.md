# Docker container

Runs one container with docker run, without a compose file. Needs the docker module.

The container is called like the "Container name" input. Its settings are kept in
/etc/proxer-containers/<name>.spec and .env on the guest and stamped on the container as the
label proxer.spec. When an input changes, Proxer pulls the image and recreates the container;
on every run it starts the container again if it is not running. For several containers that
belong together use the Docker Compose app module instead.

A machine can have several containers: add the module once per container, each with its own name.

Removing it from a machine deletes the container and its settings. Volumes and images stay.

- **Category:** Containers
- **Runs on:** ubuntu, debian
- **Needs:** [docker](../docker)
- **Several on one machine:** yes, told apart by `name`

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Container name | `name` | string | `"web"` |  |
| Image | `image` | string | `"nginx:stable"` | e.g. nginx:stable or ghcr.io/owner/app:1.2 |
| Ports | `ports` | list | `["80:80"]` | host:container, e.g. 8080:80 or 53:53/udp |
| Volumes | `volumes` | list |  | host path or volume name : container path[:ro] |
| Environment (KEY=value per line) | `env` | text |  | Stored in git like the other inputs |
| Restart policy | `restart` | choice: unless-stopped, always, on-failure, no | `"unless-stopped"` |  |
| Page that must answer (optional) | `check_url` | string |  | Asked on the machine after every run and then every few minutes |

## What it does on the machine

1. Settings folder
2. Container settings
3. Container environment
4. Container running with these settings

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Container runs
- Page of the container

## Removal

What a run does to take it off a machine:

1. Container (volumes stay)
2. Container environment
3. Container settings
