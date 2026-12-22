# Paperless-ngx

Document archive with full-text search. Scans and PDFs are read, sorted and found again.

Log in with the administrator you name here. Proxer generates the password: it is in the secret store under
`inputs/_app.<app>/admin_password`. Both are used on the first start only, so change them in Paperless-ngx
afterwards.

What you put into the inbox folder is read, filed and deleted from there. On a NAS share new files are looked
for every 60 seconds.

With a DNS name Paperless-ngx answers under that name only, no longer under the address of the machine.

Removing the app keeps the documents, the search index and the database.

- **Category:** Documents
- **Modules:** [docker](../../modules/docker), [compose-app](../../modules/compose-app)
- **Containers:** `ghcr.io/paperless-ngx/paperless-ngx:3.6.3`, `docker.io/valkey/valkey:9.1-alpine`, `docker.io/library/postgres:18.4`
- **Database:** PostgreSQL 14 or newer: in a container of its own, or on a server you have already, or on a new server that other apps can use too
- **Machine:** 2 cores, 4 GB of memory, 32 GB disk
- **More:** https://docs.paperless-ngx.com

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Administrator | `admin_user` | string | `"admin"` | Required. |
| Where the documents live | `documents` | storage |  | Originals and archive versions. Empty: a folder next to the app |
| Inbox folder | `inbox` | storage |  | Files put here are read in. A scanner can write to a NAS share |
| Language of the documents | `ocr_language` | string | `"eng"` | Three letters, several with a plus: deu+eng. English, German, French, Italian and Spanish are there |
| Time zone | `timezone` | string | `"Etc/UTC"` |  |
| Port | `port` | int | `8000` |  |
| User ID of the files | `uid` | int | `1000` | On a NAS share: a user that may write there |
| Group ID of the files | `gid` | int | `1000` |  |
