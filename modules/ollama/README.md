# Ollama

Runs language models on this machine, for the AI host and other programs in your network.

Ollama answers on port 11434 with an interface most programs know (the one of OpenAI, under /v1). Nothing you ask
leaves the machine: the models of Ollama's own cloud are off.

Models: names from https://ollama.com/library, for example qwen3:8b. They are 1 to 50 GB each. A long download goes on
in the background when the run ends before it, and the next run says whether it is done. A model you take off the list
stays, "ollama rm NAME" deletes it. "ollama pull NAME" renews one.

What it needs: a model has to fit into the memory of the graphics card, or into that of the machine: the size of its
download, and several GB more for a long context. Without a graphics card even small models answer slowly, and an agent
that works on its own can need minutes for every step. An NVIDIA card passed through to the machine is used when its
driver is installed ("nvidia-smi" shows it); the driver is not part of this module. AMD cards are not set up.

For the app "AI host": switch on "Reachable from the network" here and enter http://ADDRESS:11434/v1 there as the model
server, with the address of this machine. On the AI host itself http://127.0.0.1:11434/v1 does, without the network.
Hermes needs a model that can use tools and a context of 64000.

Ollama has no login. "Reachable from the network" lets everybody in your network use the models, load others and delete
them. Leave it off when only this machine uses them, or let only single machines in with the module Firewall. Never
forward the port from the internet.

Ollama on another computer, such as a gaming PC, works for the AI host as well and does not need this module.

Updates come with new versions of this module. For a model that needs a newer Ollama, enter that version and its
checksum. An update restarts Ollama and ends what it is answering.

Disk: up to 6 GB for Ollama while it is installed, and the models. Removing the module ends the service and keeps the
models in /var/lib/ollama.

- **Category:** AI
- **Runs on:** ubuntu, debian
- **Ports:** 11434/tcp (Ollama)
- **More:** https://ollama.com

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Models | `models` | list |  | One per line. Empty = download them later by hand |
| Reachable from the network | `network` | bool | `false` | There is no login. Off = only this machine |
| Port | `port` | int | `11434` |  |
| Context length (tokens) | `context_length` | int | `64000` | How much a model keeps in view. Hermes needs 64000. More needs more memory |
| Keep a model loaded | `keep_alive` | string | `"30m"` | After the last question, such as 30m or 24h. -1 = always |
| Newer version | `version` | string |  | Empty = 0.40.26, the version of this module. Counts only while it is newer than that |
| Checksum of the newer version | `sha256` | string |  | SHA-256 of ollama-linux-amd64.tar.zst (or arm64), from sha256sum.txt of the release on GitHub |

## What it does on the machine

1. Ollama has a program for this machine
2. A newer version comes with its checksum
3. Prerequisites
4. User ollama
5. Access to graphics cards
6. Folder of the models
7. Program folder
8. Helper of this module
9. Ollama in the wanted version
10. Command ollama
11. Service
12. Ollama starts with the machine
13. Ollama runs with this version and these settings
14. Models

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Ollama
- Ollama answers

## Removal

What a run does to take it off a machine:

1. Services stopped
2. Program, service and commands (the models stay in /var/lib/ollama)
3. Program folder
