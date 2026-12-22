# MySQL

MySQL Community Server from the official MySQL repository with one database and user.

Installs an LTS release from repo.mysql.com, because Debian has no MySQL of its own. It creates the
database and a user with all privileges on it, reachable from any host ('%'). The password is a
secret: it is stored outside git and only used when the user is created; changing it later does not
change the existing user's password.

MySQL and MariaDB use the same files and the same port, so a machine can have only one of them. The
module stops with a message when MariaDB or a MySQL from the distribution is already installed. It
never replaces them and never touches their data. For a new project without a preference take the
module mariadb; take this one when an application asks for MySQL.

root logs in without a password through the local socket (`sudo mysql`). Choosing a newer release
later only switches the repository: the server follows with the next package update, and MySQL cannot
go back to an older release. The repository has packages for amd64 only.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Not together with:** [mariadb](../mariadb)
- **Ports:** 3306/tcp (MySQL)
- **More:** https://dev.mysql.com/doc/

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Release | `release` | choice: 8.4-lts, 9.7-lts | `"8.4-lts"` |  |
| Database | `db_name` | string | `"app"` |  |
| User | `db_user` | string | `"app"` |  |
| Password | `db_password` | secret |  | Required. |
| Listen on all interfaces | `listen_all` | bool | `false` |  |

## What it does on the machine

1. Processor supported by the MySQL repository
2. No other MySQL or MariaDB server
3. MySQL repository
4. Install MySQL
5. MySQL running
6. Bind address
7. Database
8. Database user

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Database answers
