# Docker Compose app

Runs one Docker Compose stack from a compose file you paste in. Needs the docker module.

The stack lives in /opt/stacks/<stack name>/ (compose.yaml and .env). When either file changes,
Proxer validates the file, pulls the images and recreates the changed containers. On every run it
checks that all services of the stack are running and starts the ones that are not.

- **Category:** Containers
- **Runs on:** ubuntu, debian
- **Needs:** [docker](../docker)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Stack name | `name` | string | `"app"` | Folder and compose project name |
| compose.yaml | `compose` | text | `"services:\n  whoami:\n    image: traefik/whoami\n    ports: [\"8080:80\"]\n    restart: unless-stopped\n"` |  |
| .env file (optional) | `env` | text |  | Stored in git like the other inputs: put passwords into a vault entry and name it below |
| .env from the secret store | `env_secret` | string |  | Name of a vault entry (kind text) whose value is the whole .env file; replaces the field above |
| Page that must answer (optional) | `check_url` | string |  | Asked on the machine after every run and then every few minutes |

## What it does on the machine

1. Stack folder
2. compose.yaml
3. .env
4. All services running

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- All containers run
- Page of the app
