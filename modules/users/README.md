# Users

Login users with their SSH keys and, if wanted, sudo. Removes the ones you list as gone.

Creates the users, puts the SSH keys into their authorized_keys and adds them to the groups. With
several people who need different keys or rights, duplicate this module and give each copy its users.

Keys are only ever added: a key you remove from the list stays on the machine until you delete it
there. Users under "Removed users" lose their login (the account is deleted, the home directory stays);
root, system accounts (UID below 1000) and names that are also under "Users" are left alone.
Proxer's own login cannot be removed here. Users get no password: they log in with a key, and with
"Allow sudo without a password" on they may use sudo.

- **Category:** System
- **Runs on:** ubuntu, debian

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Users | `users` | list |  |  |
| SSH public keys | `ssh_keys` | text |  | One per line; every user above gets all of them |
| Allow sudo without a password | `sudo` | bool | `false` |  |
| Extra groups | `groups` | list |  | e.g. docker (groups must exist) |
| Login shell | `shell` | string | `"/bin/bash"` |  |
| Removed users | `absent` | list |  | Their home directories stay |

## What it does on the machine

1. Users
2. SSH keys
3. sudo
4. Removed users
