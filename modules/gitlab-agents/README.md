# GitLab access for agents

A private group with an access token for AI agents, and permission for webhooks to reach them.

Makes a private group on this GitLab and a group access token (role Maintainer, scope api) with the value you give,
so that the same secret can be used by the app "AI host". Enter a secret of at least 20 characters, for example
"${secret:ai-company/gitlab-token|generate,length=40,charset=alnum}". The token is valid for 364 days; a run in its
last 30 days renews it with the same value.

With "Webhook target" GitLab may send webhooks to that one address in the local network.

Removing the module revokes the token. The group and its projects stay.

- **Category:** AI
- **Runs on:** ubuntu, debian
- **Needs:** [gitlab-ce](../gitlab-ce)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Group | `group` | string | `"ai-company"` |  |
| Access token of the group | `token` | secret |  | Required. |
| Webhook target | `webhook_target` | string |  | Host and port in the local network GitLab may send webhooks to |

## What it does on the machine

1. Folder for the script
2. Script
3. Command
4. Group and access token

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Script of the agents access

## Removal

What a run does to take it off a machine:

1. Access token revoked (group and projects stay)
2. Files
