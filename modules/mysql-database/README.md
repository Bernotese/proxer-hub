# MariaDB or MySQL database for an app

One database with its own user on a MariaDB or MySQL server that is there already, installed or in a container.

Proxer adds this module by itself when an app uses a database server. It creates a database and a user
with the app's name (dashes become underscores), and touches nothing else on the server. A database or
user of that name it did not create itself is left alone, and the run stops.

When a server installed on the machine answers on the machine itself only, it listens on the network
afterwards (70-proxer-apps.cnf), which restarts it once. The user may only come from the app's machine; an
app on the same machine comes from a Docker network whose address nobody knows before, so its user may come
from anywhere. A server in a container is not configured: it has to publish its port already, and it needs
the root password in its environment (MARIADB_ROOT_PASSWORD, MYSQL_ROOT_PASSWORD or the _FILE form).

Removing the module keeps the database and locks the user. Adding it again gives the same database back.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Several on one machine:** yes, told apart by `name`

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Name of the app | `name` | string | `"app"` |  |
| Password | `password` | secret |  | Required. |
| Who connects | `client` | string | `"local"` | The IP address of the app's machine, or local for programs and containers on the server's machine |
| Container of the server | `container` | string |  | Empty: the server is installed on the machine |
| Port | `port` | int | `3306` |  |
| Oldest version that is enough | `min_version` | string |  |  |

## What it does on the machine

1. Folder for helpers
2. Helper script
3. Server is new enough
4. The name is free on the server
5. Database and user of the app
6. The app may connect

## Removal

What a run does to take it off a machine:

1. The app may no longer connect (the database stays)
2. Helper script
