# MariaDB (MySQL)

MariaDB server from the distribution with one database and user.

Creates the database and a user with all privileges on it, reachable from any host ('%').
The password is a secret: it is stored outside git and only used when the user is created;
changing it later does not change the existing user's password.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Ports:** 3306/tcp (MariaDB)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Database | `db_name` | string | `"app"` |  |
| User | `db_user` | string | `"app"` |  |
| Password | `db_password` | secret |  | Required. |
| Listen on all interfaces | `listen_all` | bool | `false` |  |

## What it does on the machine

1. Install MariaDB
2. MariaDB running
3. Bind address
4. Database
5. Database user
