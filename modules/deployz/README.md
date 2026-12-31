# deployz

deploys Docker apps with DEV and PROD, tests them with an agent and watches them. Installed from its Git repository.

Clones deployz into /opt/deployz, starts it with Docker Compose and runs its setup. The machine should be for deployz
only: its core container controls Docker.

Without a domain the dashboard is at http://MACHINE:8080 and apps get fixed ports. With domain, e-mail and a
Cloudflare token (Zone DNS Edit + Zone Read) deployz gets a wildcard certificate and serves https://deployz.DOMAIN.

Sign in to Claude once on the machine, for the test agent:
"cd /opt/deployz && sudo docker compose exec -it runner claude auth login".
A new commit of the branch is installed by the next run. Removing the module stops the containers; data stays.

- **Category:** Containers
- **Runs on:** ubuntu, debian
- **Needs:** [docker](../docker)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Git repository | `repo` | string |  | Required. |
| Branch or tag | `ref` | string | `"main"` |  |
| GitLab address | `gitlab_url` | string |  | Required. |
| GitLab access token | `gitlab_token` | secret |  | Scope api; reads code, writes issues Required. |
| Dashboard password | `admin_password` | secret |  | Required. |
| Base domain | `domain` | string |  |  |
| E-mail for Let's Encrypt | `email` | string |  |  |
| Cloudflare API token | `cloudflare_token` | secret |  |  |
| Address for the wildcard DNS record | `ip` | string |  | Empty = do not create it |
| Networks with access to DEV and dashboard | `lan` | string |  | Empty = 10.x and 192.168.x |
| Address of the ports without HTTPS | `bind` | string | `"0.0.0.0"` |  |

## What it does on the machine

1. Git
2. Script
3. deployz installed and set up

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- deployz answers

## Removal

What a run does to take it off a machine:

1. Containers stopped (data stays)
2. Files
