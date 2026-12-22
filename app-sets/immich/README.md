# Immich

Photos and videos from your phones, backed up and browsed on your own server.

Whoever opens the page first creates the administrator. Do that right after the installation, before you give
Immich an address other people reach.

Immich needs PostgreSQL with VectorChord, so it always brings its own database. The database stays on the machine:
it does not work on a network share. The photos can be on a NAS.

Without machine learning there is no search by content and no face recognition, and 4 GB of memory are enough.

Backups need both, the folder with the photos and the database. Immich writes a copy of its database into the
folder "backups" next to the photos every night.

Removing the app keeps the photos and the database.

- **Category:** Media
- **Modules:** [docker](../../modules/docker), [compose-app](../../modules/compose-app)
- **Containers:** `ghcr.io/immich-app/immich-server:v4.0.1`, `ghcr.io/immich-app/immich-machine-learning:v4.0.1`, `docker.io/valkey/valkey:9@sha256:3add1a336a920ea54770a001ab6feb3da5fceea96a40373a3a2cd469b815f0b7`, `ghcr.io/immich-app/postgres:19-vectorchord1.5.0`
- **Database:** PostgreSQL: in a container of its own
- **Machine:** 4 cores, 8 GB of memory, 64 GB disk
- **More:** https://docs.immich.app

## Questions

| Question | Key | Type | Default | Notes |
|---|---|---|---|---|
| Where the photos live | `photos` | storage |  | Originals, thumbnails and converted videos. Empty: a folder next to the app |
| Search by content and faces | `machine_learning` | bool | `true` | Needs about 2 GB of memory more |
| Time zone | `timezone` | string | `"Etc/UTC"` |  |
| Port | `port` | int | `2283` |  |
