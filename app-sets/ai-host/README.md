# AI host

One machine for AI coding projects - each with its own sandbox (Claude Code and Codex in it) and its own Hermes agent, all in one web app.

The machine needs the CPU type "host", because every sandbox is a small virtual machine. An app cannot set that: make
the machine from the image "Ubuntu 24.04 for AI hosts" of the hub, which brings it. On the Proxmox host nested virtualization
has to be on: /sys/module/kvm_intel/parameters/nested (or kvm_amd) says Y or 1. An LXC container does not work. Without all
this the run stops with "No /dev/kvm" and has changed nothing.

Memory: 4 GB for the machine itself and the limits of all projects on top, 16 GB for two or three projects. Disk: 20 GB
per project.

Docker's sandboxes do not start without a Docker account, which is free. Enter your Docker ID and an access token
(Docker account settings, read access is enough). They are only used when nobody is signed in to Docker on the machine
yet. To change them, or when an earlier installation left a sign-in, first run "sudo -iu hermes sbx logout" there.

Web app: log in as admin. Proxer generates the password: it is in the secret store under
`inputs/_app.<app>/webapp_password`. Whoever knows it controls the agents and has a terminal on this machine. Without a
proxy with a certificate the password crosses your network unencrypted. Never forward the port to the internet. With a
proxy, enter its IP address under "Trusted proxies".

Models: give keys here, or leave them empty and sign in once by hand.

- Claude with a subscription (Pro, Max): run "claude setup-token" on any computer with Claude Code and a browser, and
  enter what it prints. It is valid for one year and works for Claude Code in the projects, not for the Hermes agents.
- A Claude or OpenAI API key is billed per use. The Hermes agents use it with the model provider "anthropic" or "openai-api".
- ChatGPT Plus and Pro have no token that could be entered. Sign in on the machine: Codex with
  "sudo -iu hermes sbx exec -it PROJECT codex login --device-auth", Hermes with "hermes model".
- A model server of your own, such as Ollama on a gaming PC or on another machine (module Ollama): enter its address
  and the model, and the Hermes agents use it. It needs a context length of 64000 and a model that can use tools.
  Claude Code and Codex in the sandboxes do not reach your network and keep their own models.

A project you take off the list loses nothing: its sandbox stops, and sandbox, folder and agent stay. "sudo
proxer-ai-projects delete PROJECT" deletes sandbox and agent, the folder always stays. A sandbox keeps the CPUs, the
memory and the kind of key it was made with; when that changes, the run says how to make it anew.

Company: the default agent takes the orders, the agent of each project is its keyholder. For GitLab enter address,
group and a group access token; for issues with the label "agent" also a webhook address and secret.

Backup: a backup of the whole machine has everything. The projects are in /home/hermes/projects.

Removing the app stops sandboxes and agents and takes the programs' services off. Projects, sandboxes,
chats, settings and the Docker sign-in stay in /home/hermes. The model keys entered here are taken away.

If the modules docker-sandboxes, hermes-agent and ai-projects are in your workspace already, update them on the Hub view
first. If the machine has them in its own module list, Proxer 0.25.0 and newer can make them part of the app. Older
versions cannot set up the app there.

- **Category:** AI
- **Modules:** [docker-sandboxes](../../modules/docker-sandboxes), [hermes-agent](../../modules/hermes-agent), [ai-projects](../../modules/ai-projects)
- **Machine:** 8 cores, 16 GB of memory, 100 GB disk
- **More:** https://docs.docker.com/ai/sandboxes/

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Docker ID | `docker_id` | string |  | Required. |
| Docker access token | `docker_token` | secret |  | From the settings of your Docker account, read access is enough Required. |
| Projects | `projects` | text |  | One per line: name, then CPUs and GB of memory if they differ from below. Lowercase letters, digits and dashes |
| CPUs per project | `cpus` | int | `2` |  |
| Memory per project (GB) | `memory_gb` | int | `4` |  |
| Claude token (subscription) | `claude_token` | secret |  | From claude setup-token, for Claude Code in the projects. Empty = sign in by hand |
| Claude API key | `claude_api_key` | secret |  | Billed per use. For Claude Code when there is no token, and for Hermes with the provider anthropic |
| OpenAI API key | `openai_api_key` | secret |  | Billed per use, not part of ChatGPT Plus. For Codex, and for Hermes with the provider openai-api |
| Model provider of the Hermes agents | `provider` | string |  | openai-api or anthropic with an API key. Empty = choose it yourself for each agent |
| Model of the Hermes agents | `model` | string |  | Empty = choose it yourself for each agent |
| Address of your own model server | `model_url` | string |  | For the Hermes agents: Ollama, LM Studio, vLLM and others, with /v1 at the end. Enter the model above; the provider stays empty |
| Key of your own model server | `model_key` | secret |  | Only when it asks for one. Ollama does not |
| Most projects | `max_projects` | int | `3` |  |
| GitLab address | `gitlab_url` | string |  |  |
| GitLab group of the projects | `gitlab_group` | string |  |  |
| GitLab group access token | `gitlab_token` | secret |  | Role Maintainer, scope api |
| Webhook address for GitLab issues | `webhook_url` | string |  |  |
| Webhook secret | `webhook_secret` | secret |  |  |
| Port of the web app | `port` | int | `9120` |  |
| Trusted proxies | `trusted_proxies` | list |  | IP address of the reverse proxy, when the web app gets a DNS name with one |
