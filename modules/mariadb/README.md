# MariaDB

MariaDB server from the distribution with one database and user.

Creates the database and a user with all privileges on it, reachable from any host ('%').
The password is a secret: it is stored outside git and only used when the user is created;
changing it later does not change the existing user's password.

MariaDB started as a copy of MySQL and speaks its protocol, so most applications that ask for MySQL
work with it. When one needs MySQL itself, use the module mysql. A machine can have only one of the
two: the module stops with a message when MySQL is already installed, and never replaces it.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Not together with:** [mysql](../mysql)
- **Ports:** 3306/tcp (MariaDB)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Database | `db_name` | string | `"app"` |  |
| User | `db_user` | string | `"app"` |  |
| Password | `db_password` | secret |  | Required. |
| Listen on all interfaces | `listen_all` | bool | `false` |  |

## What it does on the machine

1. No MySQL server
2. Install MariaDB
3. MariaDB running
4. Bind address
5. Database
6. Database user

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Database answers
