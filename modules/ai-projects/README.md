# AI projects

A list of projects, each with a sandbox of its own that keeps running, Claude Code and Codex in it, and a Hermes agent tied to it.

Makes an AI host out of the modules Docker Sandboxes and Hermes Agent; both must be on the machine. All three come
together as the module set "AI host". Everything runs as the user hermes, who has no sudo.

Every project gets a folder in /home/hermes/projects, a sandbox (a small virtual machine) with that folder, and a
Hermes agent whose commands and files are in that sandbox. Projects cannot see each other, this machine or your home
network. The sandboxes keep running without a session and start again after a reboot.

Memory: a sandbox only takes what it uses, up to its limit. Plan 4 GB for the machine itself and the sum of all limits
on top, and 20 GB of disk per project. The machine needs the CPU type "host"; the image "Ubuntu 24.04 for AI hosts"
of the set brings it.

Sign in to Docker once, it is free and no sandbox starts without it: "sudo -iu hermes sbx login" on the machine, or a
Docker ID and access token in the module Docker Sandboxes. Until then the run stops with that message; run it again
afterwards.

Sign in to the models yourself, Proxer does not know these logins. Hermes: "hermes model" on the machine; the
login counts for all projects, provider and model for them stand here. Claude Code, once for all projects:
"sudo -iu hermes sbx exec -it PROJECT claude", then "/login"; the login stays outside the sandboxes. Codex, in each
project: "sudo -iu hermes sbx exec -it PROJECT codex login --device-auth"; this login is stored inside that sandbox.

A project you take off the list loses nothing: its sandbox is stopped, and sandbox, folder and Hermes agent stay. To
delete sandbox and agent run "sudo proxer-ai-projects delete PROJECT" on the machine; the folder always stays.
"sudo proxer-ai-projects list" shows all.

CPU and memory of a sandbox are fixed when it is made. If you change them here, the run says how to make it anew.

The agent "default" of Hermes, and agents you add in its web app, work on this machine itself and reach all project
folders. Use the agents of the projects for work.

Automatic updates of Ubuntu do not restart Hermes and the sandboxes; they use updated libraries after the next reboot.

- **Category:** AI
- **Runs on:** ubuntu
- **Needs:** [docker-sandboxes](../docker-sandboxes), [hermes-agent](../hermes-agent)
- **More:** https://docs.docker.com/ai/sandboxes/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Projects | `projects` | text |  | One per line: name, then CPUs and GB of memory if they differ from below. Lowercase letters, digits and dashes |
| CPUs per project | `cpus` | int | `2` |  |
| Memory per project (GB) | `memory_gb` | int | `4` |  |
| Model provider of the Hermes agents | `provider` | string |  | As in hermes model. Empty = set it yourself for each agent |
| Model of the Hermes agents | `model` | string |  | Empty = set it yourself for each agent |

## What it does on the machine

1. Docker Sandboxes and Hermes Agent are here
2. Every project is on the list once
3. Prerequisites
4. Folder for the update rules
5. Automatic updates do not restart the services
6. Projects script
7. List of projects
8. Folder of the projects
9. Folder of each project
10. Service that starts the sandboxes
11. Signed in to Docker
12. SSH access of the sandboxes
13. No access to the home network
14. Sandboxes
15. Sandboxes started at boot
16. Sandboxes running
17. Codex in the sandboxes
18. Hermes agents
19. Projects off the list stopped (sandbox, folder and agent stay)
20. CPUs and memory as in the list

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Sandboxes run

## Removal

What a run does to take it off a machine:

1. Sandboxes no longer started at boot (sandboxes, folders and Hermes agents stay)
2. Service, list and update rules
