#!/usr/bin/env bash
# Managed by Proxer (module database-dumps). Finds the PostgreSQL, MariaDB and MySQL servers of this
# machine and of its running Docker containers and dumps every database into
# $DIR/<server>/<database>-<date>.sql.gz. Settings: /etc/default/proxer-db-dump.
# Exit code 1 when a server or a database could not be dumped; the others are dumped all the same.
set -uo pipefail
export LC_ALL=C HOME=/root PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
umask 077
cd / || exit 1

DIR=/var/backups/databases KEEP_DAYS=7 CONTAINERS=1 EXCLUDE=()
if [[ -f /etc/default/proxer-db-dump ]]; then
  # shellcheck disable=SC1091
  . /etc/default/proxer-db-dump
fi

mkdir -p "${DIR:?}" || exit 1
exec 9> "$DIR/.lock"
flock -n 9 || { echo "another dump is running" >&2; exit 1; }

stamp="$(date +%Y%m%d-%H%M%S)"
servers=0 dumps=0 failures=0

fail() { echo "FAILED $*" >&2; failures=$((failures + 1)); server_ok=0; }

excluded() {
  local pattern
  for pattern in "${EXCLUDE[@]}"; do
    # shellcheck disable=SC2053
    [[ "$1" == $pattern ]] && return 0
  done
  return 1
}

# begin SERVER: the dumps that follow belong to this server
begin() { server="$1" server_ok=1; servers=$((servers + 1)); mkdir -p "$DIR/$server"; }

# save NAME COMMAND...: the output of the command as one compressed file, which only appears when it is complete
save() {
  local name="$1" file out
  shift
  file="${name//[^A-Za-z0-9._-]/_}"
  [[ "$file" == "$name" ]] || file+="-$(cksum <<< "$name" | cut -d' ' -f1)"
  out="$DIR/$server/$file-$stamp.sql.gz"
  if "$@" < /dev/null | gzip --rsyncable > "$out.part" && mv "$out.part" "$out"; then
    dumps=$((dumps + 1))
    echo "$server/$name: $(du -h "$out" | cut -f1)"
  else
    find "${DIR:?}/${server:?}" -maxdepth 1 -type f -name '*.sql.gz.part' -delete
    fail "$server/$name"
  fi
}

# finish: old files go only when everything of this server was dumped
finish() {
  find "${DIR:?}/${server:?}" -maxdepth 1 -type f -name '*.sql.gz.part' -delete
  if ((server_ok)); then
    find "${DIR:?}/${server:?}" -maxdepth 1 -type f -name '*.sql.gz' -mmin "+$((KEEP_DAYS * 1440))" -delete
  fi
}

# --- PostgreSQL: "pg PROGRAM ARGS..." runs a client program against the current server --------------------
dump_postgres() {
  local list db
  if ! list="$(pg psql -d postgres -XAtc \
      "SELECT datname FROM pg_database WHERE datallowconn AND NOT datistemplate ORDER BY 1" < /dev/null)"; then
    fail "$server: no connection"
    return
  fi
  save _roles pg pg_dumpall --globals-only
  while IFS= read -r db; do
    [[ -z "$db" ]] || excluded "$db" || save "$db" pg pg_dump --create -d "$db"
  done <<< "$list"
}

# --- MariaDB and MySQL: "my client|dump ARGS..." does the same --------------------------------------------
my_users() {
  local list user hex="SET SESSION print_identified_with_as_hex=ON;"
  my client -N -B -e "$hex" 2> /dev/null || hex=""  # MySQL 8: password hashes are binary
  list="$(my client -N -B -r -e "SELECT CONCAT(QUOTE(user), '@', QUOTE(host)) FROM mysql.user WHERE user NOT IN
    ('root', 'mysql.sys', 'mysql.session', 'mysql.infoschema', 'debian-sys-maint') ORDER BY 1")" || return 1
  while IFS= read -r user; do
    [[ -n "$user" ]] || continue
    my client -N -B -r -e "$hex SHOW CREATE USER $user" < /dev/null |
      sed 's/^CREATE USER /CREATE USER IF NOT EXISTS /; s/$/;/' || return 1
  done <<< "$list"
  while IFS= read -r user; do  # after all users: a grant may name another one (roles)
    [[ -n "$user" ]] || continue
    my client -N -B -r -e "SHOW GRANTS FOR $user" < /dev/null | sed 's/$/;/' || return 1
  done <<< "$list"
}

dump_mysql() {  # KIND (mariadb|mysql) ROOT (1 = we are root there and see the users)
  local list db extra=()
  if ! list="$(my client -N -B -r -e "SHOW DATABASES" < /dev/null)"; then
    fail "$server: no connection"
    return
  fi
  if [[ "$1" == mysql ]]; then extra=(--set-gtid-purged=OFF); fi
  if [[ "$2" == 1 ]]; then
    if [[ "$1" == mariadb ]]; then save _users my dump --system=users --insert-ignore
    else save _users my_users; fi
  fi
  while IFS= read -r db; do
    case "$db" in ""|information_schema|performance_schema|sys|mysql) continue ;; esac
    excluded "$db" || save "$db" my dump --single-transaction --quick --routines --events --triggers --hex-blob \
      --no-tablespaces "${extra[@]}" --databases "$db"
  done <<< "$list"
}

# --- servers of this machine --------------------------------------------------------------------------
if command -v pg_lsclusters > /dev/null; then
  while read -r version cluster _ status owner _; do
    [[ -n "$version" ]] || continue
    if [[ "$status" != online* ]]; then
      # a cluster that does not start by itself (the old one after an upgrade) is down on purpose
      grep -Eqs '^[[:space:]]*(manual|disabled)' "/etc/postgresql/$version/$cluster/start.conf" && continue
      begin "postgresql-$version-$cluster"
      fail "$server: the server is not running"
      continue
    fi
    begin "postgresql-$version-$cluster"
    pg() { local program="$1"; shift; runuser -u "$owner" -- "$program" --cluster "$version/$cluster" "$@"; }
    dump_postgres
    finish
  done <<< "$(pg_lsclusters -h)"
fi

kind=""
if command -v mariadbd > /dev/null; then kind=mariadb client=mariadb dump=mariadb-dump
elif command -v mysqld > /dev/null; then kind=mysql client=mysql dump=mysqldump; fi
if [[ -n "$kind" ]]; then
  begin "$kind"
  login=()
  if [[ -f /etc/mysql/debian.cnf ]] && ! "$client" -e "SELECT 1" < /dev/null > /dev/null 2>&1; then
    login=(--defaults-file=/etc/mysql/debian.cnf)  # root has a password: the maintenance user of the package
  fi
  my() {
    local program="$client"
    [[ "$1" == client ]] || program="$dump"
    shift
    "$program" "${login[@]}" "$@"
  }
  dump_mysql "$kind" 1
  finish
fi

# --- servers in Docker containers -----------------------------------------------------------------------
# The passwords stay in the container: its own variables are read by a shell in there.
# shellcheck disable=SC2016
in_pg='
if [ -z "${POSTGRES_PASSWORD:-}" ] && [ -r "${POSTGRES_PASSWORD_FILE:-}" ]; then
  POSTGRES_PASSWORD="$(cat "$POSTGRES_PASSWORD_FILE")"; fi
program="$1"; shift
PGPASSWORD="${POSTGRES_PASSWORD:-}" exec "$program" -U "${POSTGRES_USER:-postgres}" "$@"'
# shellcheck disable=SC2016
in_my='
value() { # the first of these variables that is set, directly or as NAME_FILE
  for name in "$@"; do
    eval "v=\${$name:-} f=\${${name}_FILE:-}"
    if [ -n "$v" ]; then printf %s "$v"; return; fi
    if [ -n "$f" ] && [ -r "$f" ]; then cat "$f"; return; fi
  done
}
what="$1"; shift
user=root
MYSQL_PWD="$(value MARIADB_ROOT_PASSWORD MYSQL_ROOT_PASSWORD)"
if [ -z "$MYSQL_PWD" ] && [ -z "${MARIADB_ALLOW_EMPTY_ROOT_PASSWORD:-}${MYSQL_ALLOW_EMPTY_PASSWORD:-}" ]; then
  other="$(value MARIADB_USER MYSQL_USER)"
  if [ -n "$other" ]; then user="$other" MYSQL_PWD="$(value MARIADB_PASSWORD MYSQL_PASSWORD)"; fi
fi
export MYSQL_PWD
if command -v mariadb-dump > /dev/null; then kind=mariadb client=mariadb dump=mariadb-dump
else kind=mysql client=mysql dump=mysqldump; fi
case "$what" in
  kind) if [ "$user" = root ]; then echo "$kind 1"; else echo "$kind 0"; fi ;;
  client) exec "$client" -u"$user" "$@" ;;
  dump) exec "$dump" -u"$user" "$@" ;;
esac'

if [[ "$CONTAINERS" == 1 ]] && command -v docker > /dev/null && systemctl is-active --quiet docker; then
  if ! containers="$(docker ps --format '{{.ID}} {{.Names}}')"; then
    fail "docker: the containers cannot be listed"
    containers=""
  fi
  while read -r id name; do
    [[ -n "$id" ]] || continue
    processes="$(docker top "$id" -eo pid,comm 2> /dev/null | awk 'NR > 1 {print $2}')"
    if grep -qx postgres <<< "$processes"; then
      begin "docker-$name"
      pg() { docker exec "$id" sh -c "$in_pg" sh "$@"; }
      dump_postgres
      finish
    fi
    if grep -Eqx 'mariadbd|mysqld' <<< "$processes"; then
      begin "docker-$name"
      my() { docker exec "$id" sh -c "$in_my" sh "$@"; }
      kind="" root=0
      read -r kind root <<< "$(my kind)"
      if [[ -n "$kind" ]]; then
        dump_mysql "$kind" "$root"
      else
        fail "$server: no shell in the container"
      fi
      finish
    fi
  done <<< "$containers"
fi

echo "$dumps dumps of $servers database servers, $failures failed"
((failures == 0))
