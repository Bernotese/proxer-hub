# Docker Sandboxes

Docker's sbx, which runs coding agents (Claude Code, Codex and others) each in a small virtual machine of its own.

Every sandbox is a microVM with its own files, Docker and network rules, so agents of different projects cannot see each
other or this machine. Runs on Ubuntu 24.04 or newer, in a VM or on a physical host, not in an LXC container, and does not
need Docker itself.

The VM must be able to run VMs (nested virtualization): in Proxer set the CPU type of the machine to "host", and on
the Proxmox host /sys/module/kvm_intel/parameters/nested (or kvm_amd) must say Y or 1. Without /dev/kvm the module
stops with that message. Plan memory and disk for all sandboxes that run at the same time.

Docker wants an account (free). Give a Docker ID and an access token here (Docker account settings, read access is
enough), or sign in yourself over SSH as the sandbox user with "sbx login". Keys for the models are stored with
"sbx secret set anthropic" or "sbx secret set openai"; the sandboxes only see placeholders.

A sandbox stops by itself when no session is open. To keep one running, start it with "sbx run -d --name <name>
claude <folder>": it then runs until "sbx stop". The background service of sbx is started at boot and does not
depend on a login.

A token you change here is only used when nobody is signed in: run "sbx logout" first.

- **Category:** AI
- **Runs on:** ubuntu
- **More:** https://docs.docker.com/sandboxes/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Sandbox user | `user` | string |  | Who runs sbx. Empty = the machine's user, with the module AI projects hermes |
| Docker ID | `docker_id` | string |  | Empty = sign in yourself with sbx login |
| Docker access token | `docker_token` | secret |  |  |
| Network of the sandboxes | `network` | choice: balanced, deny-all, allow-all | `"balanced"` | Only for the first start, later with sbx policy. balanced = common development sites |

## What it does on the machine

1. This machine can run VMs
2. Prerequisites
3. Docker repository
4. Install Docker Sandboxes
5. Sandbox user may use KVM
6. Daemon of the user before stopped
7. Background service
8. Background service running
9. Daemon answers
10. Signed in to Docker

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Daemon answers

## Removal

What a run does to take it off a machine:

1. Background service stopped (the sandboxes stay in the user's ~/.local/state/sandboxes)
2. Daemon stopped
3. Background service
4. Docker Sandboxes (Docker's repository stays, the module Docker may use it)
