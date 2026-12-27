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

Models: either give keys here, best as entries of Proxer's secret store, or leave them empty and sign in once by hand.

Claude with a subscription (Pro, Max): run "claude setup-token" on any computer with Claude Code and a browser, and enter
what it prints (sk-ant-oat01-..., valid for one year) under "Claude token". Without a subscription enter an API key,
which is billed per use. By hand, once for all projects: "sudo -iu hermes sbx exec -it PROJECT claude", then "/login".

OpenAI: a ChatGPT Plus or Pro subscription has no token that could be entered here. Sign in by hand, which stays valid:
Codex in each project with "sudo -iu hermes sbx exec -it PROJECT codex login --device-auth", Hermes with "hermes model" on
the machine, once for all projects. Do not copy Codex's auth.json into the secret store: Codex renews it, the copy
goes stale. An OpenAI API key works for both, but is billed per use, on top of a subscription.

Hermes agents get the OpenAI API key with the model provider "openai-api" and the Claude API key with "anthropic". They
do not get the Claude token: outside Claude Code it only works with bought extra credits.

The keys are kept outside the sandboxes, in files only the user hermes can read. A sandbox has a placeholder; the proxy
of Docker Sandboxes puts the key into requests to api.anthropic.com or api.openai.com and nowhere else. Whatever runs
in a project can use the models with it, but cannot read it. A changed key is used by the next run of this module, an
emptied one is taken away. What you set yourself stays: Codex keeps a sign-in with ChatGPT and Hermes its own key,
while Claude Code prefers the token given here. With a wrong Claude API key Claude Code retries for minutes before it
gives up.

A sandbox can only use the kind of key it was made with. When you enter the first Claude token or API key later, or change
from one to the other, the run says which sandboxes have to be made anew: "sudo proxer-ai-projects rebuild PROJECT"
deletes the old one. The same goes for a sandbox with a Claude key in which you want to use "/login" again.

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
| Model provider of the Hermes agents | `provider` | string |  | As in hermes model; openai-api or anthropic with an API key. Empty = set it yourself for each agent |
| Model of the Hermes agents | `model` | string |  | Empty = set it yourself for each agent |
| Claude token (subscription) | `claude_token` | secret |  | From claude setup-token. For Claude Code in the projects. Empty = sign in by hand |
| Claude API key | `claude_api_key` | secret |  | Billed per use. For Claude Code when there is no token, and for Hermes with the provider anthropic |
| OpenAI API key | `openai_api_key` | secret |  | Billed per use, not part of ChatGPT Plus. For Codex, and for Hermes with the provider openai-api |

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
14. Folders of the kits
15. Kit for the Claude token
16. Kit for the Claude API key
17. Kit for the OpenAI key
18. Keys for the sandboxes
19. Sandboxes
20. Sandboxes started at boot
21. Sandboxes running
22. Codex in the sandboxes
23. Claude Code and Codex use the keys
24. Hermes agents
25. Keys for the Hermes agents
26. Projects off the list stopped (sandbox, folder and agent stay)
27. Every sandbox can use the keys
28. CPUs and memory as in the list

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Sandboxes run

## Removal

What a run does to take it off a machine:

1. Keys given here taken away (what you set yourself stays)
2. Sandboxes no longer started at boot (sandboxes, folders and Hermes agents stay)
3. Service, list and update rules
4. Kits of the sandboxes
