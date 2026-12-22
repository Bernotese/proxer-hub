# PostgreSQL

PostgreSQL from the distribution, with one database and its owner if you want.

Creates a login role and a database it owns. Listening on all interfaces writes conf.d/60-proxer.conf
and allows the given network in pg_hba.conf (scram-sha-256). Turning it off again switches back to
localhost. The password is a secret, stored outside git, and set when the role is created.

- **Category:** Databases
- **Runs on:** ubuntu, debian
- **Ports:** 5432/tcp (PostgreSQL)

## Inputs

| Input | Key | Type | Default | Notes |
|---|---|---|---|---|
| Database | `db_name` | string | `"app"` | Empty: only the server, without a database or user |
| User | `db_user` | string | `"app"` |  |
| Password | `db_password` | secret |  |  |
| Listen on all interfaces | `listen_all` | bool | `false` |  |
| Allowed clients (CIDR) when listening on all | `allow_from` | string | `"0.0.0.0/0"` |  |

## What it does on the machine

1. Install PostgreSQL
2. PostgreSQL running
3. Listen address
4. Allow remote clients
5. Database user
6. Database

## What must answer afterwards

Proxer checks this on the machine after every run and then every few minutes:

- Database answers
