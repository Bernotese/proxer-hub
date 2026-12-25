# Claude Code

Anthropic's coding agent for the terminal, from Anthropic's signed apt repository.

Installs the command claude for every user of the machine. Each user signs in once: run claude over SSH and open the
link it prints in a browser (subscription or API account). The login stays in that user's ~/.claude. Proxer does not
sign in for you.

Updates arrive as a normal package: on the page Updates or with apt. "Stable" is about a week behind and
skips releases with major problems, "latest" gets every release at once.

"Managed settings" apply to every user of the machine and win over their own settings. Everybody on the machine can
read them, so do not put a token there.

Claude Code works with the rights of the user who starts it: it can read what that user can read. Use a machine or a
sandbox (module Docker Sandboxes) per project when projects must not see each other. To let it use Proxer, create an API
token in Proxer and run as that user: claude mcp add --scope user --transport http proxer https://<proxer>/api/mcp
--header "Authorization: Bearer <token>".

- **Category:** AI
- **Runs on:** ubuntu, debian
- **More:** https://code.claude.com/docs/en/setup

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Release channel | `channel` | choice: stable, latest | `"stable"` |  |
| Managed settings (JSON) | `settings` | text |  | e.g. {"permissions": {"deny": ["Read(./.env)"]}}. Empty = none |

## What it does on the machine

1. Prerequisites
2. Claude Code repository
3. Install Claude Code
4. Managed settings are a JSON object
5. Managed settings folder
6. Managed settings

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Claude Code starts

## Removal

What a run does to take it off a machine:

1. Claude Code (logins and settings of the users stay in ~/.claude)
2. Managed settings
3. Repository
4. Key of the repository
