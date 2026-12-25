# Hermes Agent

Nous Research's self-hosted AI agent with memory, projects and a web app, for models of many providers and local ones.

Installs Hermes for a system user of its own, hermes (without sudo), in /home/hermes, and runs its gateway as a service.
The gateway serves the web app, the desktop and mobile apps, messengers and scheduled tasks. The first run takes a few
minutes and needs about 4 GB of disk and, to build the web app, 4 GB of memory.

Afterwards choose a model: "hermes setup" or "hermes model" on the machine, or the settings of the web app. The command
hermes always works as the user hermes, whoever calls it. Keys and logins stay in /home/hermes/.hermes, Proxer does
not know them.

Web app: "local" is only reachable on the machine itself, "hermes webapp --no-open" prints a link for an SSH
tunnel. "network" opens it to your network and needs a password; whoever knows it controls the agent and has a terminal
on this machine. It is plain HTTP: put Proxer's proxy host with a certificate in front, enter its address under "Public
address" and the proxy's IP address under "Trusted proxies", and never forward the port to the internet.

Hermes runs commands directly on this machine, as the user hermes. Its agents (profiles) are not shut off from each
other: for projects that must not see each other, use one machine each.

Browser and computer control are left out; "hermes pm install chromium" adds the browser. Messengers are set up with
"hermes gateway setup". A message that the service definition is outdated can be ignored: Proxer writes it.

- **Category:** AI
- **Runs on:** ubuntu, debian
- **Ports:** 9120/tcp (Web app)
- **More:** https://hermes-agent.nousresearch.com/docs/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Web app | `webapp` | choice: local, network, off | `"local"` | local = only on the machine itself, network = open to your network, with a password |
| Port of the web app | `port` | int | `9120` |  |
| User name of the web app | `webapp_user` | string | `"admin"` |  |
| Password of the web app | `webapp_password` | secret |  | Needed for network or a public address |
| Public address | `public_url` | string |  | Behind a reverse proxy |
| Trusted proxies | `trusted_proxies` | list |  | IP address of the reverse proxy |
| Update every night | `auto_update` | bool | `false` | New stable releases; the gateway restarts, running chats are interrupted |

## What it does on the machine

1. Password for the web app is set
2. Memory for building the web app
3. Prerequisites
4. User hermes
5. Home folder
6. Background tasks without a login
7. Command hermes
8. Install Hermes
9. Settings script
10. Web app settings
11. Web app password
12. Web app built
13. Gateway service
14. Gateway running
15. Update service
16. Update timer
17. Update every night

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Gateway
- Web app

## Removal

What a run does to take it off a machine:

1. Services stopped (chats, settings and keys stay in /home/hermes)
2. Services
3. Commands
4. No background tasks without a login
