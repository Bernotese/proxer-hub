# Codex

OpenAI's coding agent for the terminal, from OpenAI's own installer, with automatic updates.

Installs the command codex for every user of the machine, in /opt/codex. Each user signs in once: run
"codex login --device-auth" over SSH and enter the code in a browser (allow device code login in the security settings
of ChatGPT first), or pipe an API key into "codex login --with-api-key". The login stays in that user's ~/.codex.
Proxer does not sign in for you.

OpenAI has no apt repository for Codex, so the page Updates does not show it. With "Update every day" on, a timer
installs new releases at night; a running session keeps its version until it ends. A fixed version is never updated.

"Settings for everyone" is /etc/codex/config.toml: the defaults of the machine, which a user's own ~/.codex/config.toml
can override. Everybody on the machine can read them, so do not put a token there.

Codex runs commands in a sandbox (bubblewrap). Ubuntu 24.04 blocks it by default; the module loads the AppArmor
profile that allows it for bubblewrap only (it stays when the module is removed). In an LXC container the sandbox may not work: use a VM.

- **Category:** AI
- **Runs on:** ubuntu, debian
- **More:** https://developers.openai.com/codex/cli

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Version | `version` | string |  | Empty = the newest release |
| Update every day | `auto_update` | bool | `true` | Only without a fixed version |
| Settings for everyone (TOML) | `config` | text |  | e.g. sandbox_mode = "workspace-write". Empty = none |

## What it does on the machine

1. Prerequisites
2. AppArmor profiles
3. Sandbox allowed by AppArmor
4. Install script
5. No update in between
6. Install Codex
7. Settings are valid TOML
8. Settings folder
9. Settings for everyone
10. No settings for everyone
11. Update service
12. Update timer
13. Update every day

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Codex starts

## Removal

What a run does to take it off a machine:

1. No more updates
2. Update timer
3. Update service
4. Codex (logins and settings of the users stay in ~/.codex)
5. Settings for everyone
