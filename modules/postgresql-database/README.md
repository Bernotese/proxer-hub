# PostgreSQL database for an app

One database with its own user on a PostgreSQL server that is there already, installed or in a container.

Proxer adds this module by itself when an app uses a database server. It creates a role and a database
with the app's name (dashes become underscores), and touches nothing else on the server. A role or
database of that name it did not create itself is left alone, and the run stops.

For a server installed on the machine it also lets the app in: one line for this user and this database in
pg_hba.conf, and when the server answers on the machine itself only, listen_addresses = '*' in
conf.d/70-proxer-apps.conf, which restarts PostgreSQL once. A server in a container is not configured: it
has to publish its port already.

Removing the module keeps the database. The role can no longer log in, and its line in pg_hba.conf goes.
Adding it again gives the same database back.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Several on one machine:** yes, told apart by `name`

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Name of the app | `name` | string | `"app"` |  |
| Password | `password` | secret |  | Required. |
| Who connects | `client` | string | `"local"` | The IP address of the app's machine, or local for programs and containers on the server's machine |
| Container of the server | `container` | string |  | Empty: PostgreSQL is installed on the machine |
| Port | `port` | int | `5432` | Finds the cluster when several are installed |
| Extensions | `extensions` | list |  |  |
| Oldest version that is enough | `min_version` | string |  |  |

## What it does on the machine

1. Folder for helpers
2. Helper script
3. Server is new enough
4. The name is free on the server
5. User of the app
6. Database of the app
7. Extensions
8. The app may connect

## Removal

What a run does to take it off a machine:

1. The app may no longer connect (the database stays)
2. Helper script
