#!/usr/bin/env bash
# Managed by Proxer (module restic-backup). restic with the repository and the keys of this machine.
#
#   proxer-restic run              the daily backup: back up, thin out old backups, check once a week
#   proxer-restic prepare          create the repository, once
#   proxer-restic ready            exit code 0 when the repository can be opened
#   proxer-restic ANYTHING ELSE    restic itself, for example: proxer-restic snapshots
#
# Settings: /etc/proxer-restic/config
set -uo pipefail
export HOME=/root PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export RESTIC_CACHE_DIR=/var/cache/proxer-restic

die() { echo "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run this as root"
PATHS=() EXCLUDE=() KEEP_DAILY=7 KEEP_WEEKLY=4 KEEP_MONTHLY=6 CHECK=1 ALLOW_LOCAL=0 REST_USER="" REST_PASSWORD=""
# shellcheck disable=SC1091
. /etc/proxer-restic/config || die "/etc/proxer-restic/config is missing"
state=/var/lib/proxer-restic
created="$state/repository"  # the repository this machine has used: it is never created a second time
name="$RESTIC_REPOSITORY"
host="$(hostname)"

if [[ "$RESTIC_REPOSITORY" == rest:* && -n "$REST_USER" ]]; then
  # as part of the address: older versions of restic do not read them from variables of their own
  encode() {
    local LC_ALL=C text="$1" i c
    for ((i = 0; i < ${#text}; i++)); do
      c="${text:i:1}"
      case "$c" in [A-Za-z0-9._~-]) printf %s "$c" ;; *) printf '%%%02X' "$(($(printf %d "'$c") & 255))" ;; esac
    done
  }
  scheme="${RESTIC_REPOSITORY%%://*}"
  RESTIC_REPOSITORY="$scheme://$(encode "$REST_USER"):$(encode "$REST_PASSWORD")@${RESTIC_REPOSITORY#*://}"
fi

# A repository folder must not be on the system disk: that is also where it would be when the NAS is not mounted.
check_place() {
  local dir="$RESTIC_REPOSITORY"
  [[ "$dir" == /* && "$ALLOW_LOCAL" != 1 ]] || return 0
  while [[ ! -d "$dir/." ]]; do dir="$(dirname "$dir")"; done
  [[ "$(stat -L -c %d "$dir/.")" != "$(stat -c %d /)" ]] ||
    die "$RESTIC_REPOSITORY is on the system disk of this machine. Is the NAS mounted?"
}

open_repository() { timeout 90 restic cat config --no-lock < /dev/null > /dev/null; }

case "${1:-}" in
  ready)
    check_place
    [[ -f "$created" && "$(cat "$created")" == "$name" ]] && open_repository ;;
  prepare)
    check_place
    if ! open_repository; then
      if [[ -f "$created" && "$(cat "$created")" == "$name" ]]; then
        die "the repository $name was in use and cannot be opened now (see above). It is not created again." \
          "If you deleted it on purpose, delete $created and apply the module again."
      fi
      restic init < /dev/null || die "the repository $name can neither be opened nor created"
    fi
    mkdir -p "$state" && printf '%s\n' "$name" > "$created" ;;
  run)
    check_place
    [[ -f "$created" && "$(cat "$created")" == "$name" ]] || die "the repository is not prepared: apply the module in Proxer"
    result=0
    wait=()
    # another machine may be thinning out the same repository right now (restic 0.16 and later can wait)
    if grep -q -- --retry-lock <<< "$(restic help backup 2>&1; restic help 2>&1)"; then wait=(--retry-lock 1h); fi
    restic unlock  # removes only locks whose process is gone
    folders=()
    for p in "${PATHS[@]}"; do
      if [[ -e "$p" ]]; then folders+=("$p"); else echo "FAILED $p does not exist" >&2; result=1; fi
    done
    ((${#folders[@]})) || die "there is nothing to back up"
    args=()
    for p in "${EXCLUDE[@]}"; do args+=(--exclude "$p"); done
    if [[ "$RESTIC_REPOSITORY" == /* ]]; then args+=(--exclude "$RESTIC_REPOSITORY"); fi
    restic backup "${wait[@]}" --tag proxer --host "$host" --exclude-caches "${args[@]}" -- "${folders[@]}"
    code=$?
    case "$code" in
      0) ;;
      3) echo "FAILED some files could not be read (see above); the backup has all others" >&2; result=1 ;;
      *) die "the backup failed (exit code $code)" ;;
    esac
    keep=()
    if ((KEEP_DAILY)); then keep+=(--keep-daily "$KEEP_DAILY"); fi
    if ((KEEP_WEEKLY)); then keep+=(--keep-weekly "$KEEP_WEEKLY"); fi
    if ((KEEP_MONTHLY)); then keep+=(--keep-monthly "$KEEP_MONTHLY"); fi
    if ((${#keep[@]})); then
      restic forget "${wait[@]}" --tag proxer --host "$host" --group-by host "${keep[@]}" --prune ||
        { echo "FAILED old backups could not be removed" >&2; result=1; }
    fi
    if ((CHECK)) && [[ -z "$(find "$state" -name checked -mmin -9000)" ]]; then  # 6 days and 6 hours
      if restic check "${wait[@]}"; then touch "$state/checked"
      else echo "FAILED the check of the repository found problems" >&2; result=1; fi
    fi
    exit "$result" ;;
  "") die "usage: proxer-restic run|prepare|ready or any restic command, for example: proxer-restic snapshots" ;;
  *) exec restic "$@" ;;
esac
