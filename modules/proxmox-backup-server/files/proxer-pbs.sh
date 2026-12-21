#!/usr/bin/env bash
# Managed by Proxer (module proxmox-backup-server). Sets up the storage, the datastore and the two accounts.
#
#   proxer-pbs ready mount|datastore|users     exit code 0 when it is as wanted
#   proxer-pbs apply mount|datastore|users
#
# Settings: /etc/proxer-pbs/config
set -uo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

die() { echo "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run this as root"
DATASTORE="" NFS="" MANAGE_USER="" MANAGE_PASSWORD="" STORAGE_USER="" STORAGE_PASSWORD=""
# shellcheck disable=SC1091
. /etc/proxer-pbs/config || die "/etc/proxer-pbs/config is missing"
dir="/mnt/datastore/$DATASTORE"
folders=65536  # one folder per possible start of a chunk's name
patience=840   # seconds one call waits for the datastore: Proxer ends a step after 15 minutes

# --- storage ------------------------------------------------------------------------------------------
# The automount point itself is a mount too, so the type has to be asked for.
mounted_source() { findmnt -n -o SOURCE -t nfs,nfs4 --mountpoint "$dir" 2>/dev/null | tail -n 1; }
wake() { timeout 90 ls "$dir" >/dev/null 2>&1; }

mount_ready() {
  [[ -d "$dir" ]] || return 1
  [[ -n "$NFS" ]] || return 0
  wake
  [[ "$(mounted_source)" == "$NFS" ]]
}

mount_apply() {
  install -d -m 0755 "$dir"
  [[ -n "$NFS" ]] || return 0
  local unit log
  unit="$(systemd-escape -p --suffix=automount "$dir")"
  systemctl daemon-reload
  systemctl stop "$unit" 2>/dev/null
  if [[ -n "$(mounted_source)" ]]; then umount "$dir" || die "$dir is in use and still shows the old share"; fi
  systemctl start "$unit" || die "cannot watch $dir"
  wake
  [[ "$(mounted_source)" == "$NFS" ]] && return 0
  log="$(mount -t nfs "$NFS" /mnt 2>&1 && umount /mnt)"
  die "cannot mount $NFS: ${log:-no answer in time}. Is the share there, and may this machine use it?"
}

# --- datastore ----------------------------------------------------------------------------------------
json() { proxmox-backup-manager "$@" --output-format json; }
known() { json datastore list | jq -e --arg n "$DATASTORE" 'any(.[]; .name == $n)' >/dev/null; }
creating() { json task list | jq -e --arg n "$DATASTORE" \
  'any(.[]; .worker_type == "create-datastore" and .worker_id == $n and .endtime == null)' >/dev/null; }
chunk_folders() { find "$dir/.chunks" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | wc -l; }

# A creation that was interrupted leaves some of the folders. They are completed instead of started over.
complete_folders() {
  (( $(chunk_folders) >= folders )) && return 0
  echo "completing the folders of an interrupted creation"
  # shellcheck disable=SC2016
  timeout "$patience" runuser -u backup -- bash -c \
    'cd "$1/.chunks" && printf "%04x\n" $(seq 0 65535) | xargs mkdir -p -m 0750' _ "$dir"
  (( $(chunk_folders) >= folders ))
}

datastore_apply() {
  local out end=$((SECONDS + patience))
  mount_ready || die "$dir is not mounted"
  if ! creating && ! known; then
    if [[ -d "$dir/.chunks" ]]; then
      # The backups of an earlier backup server: they are taken over as they are.
      complete_folders || { echo "still completing: $(chunk_folders) of $folders folders"; return 0; }
      out="$(proxmox-backup-manager datastore create "$DATASTORE" "$dir" --reuse-datastore true 2>&1)" ||
        die "cannot take over the datastore in $dir: $(tail -n 3 <<<"$out")"
      echo "took over the datastore that was in $dir"
      return 0
    fi
    [[ -z "$(find "$dir" -mindepth 1 -maxdepth 1 ! -name lost+found ! -name .zfs -print -quit)" ]] ||
      die "$dir is not empty and holds no datastore: use an empty dataset"
    # The server goes on with it when this call ends.
    out="$(timeout "$patience" proxmox-backup-manager datastore create "$DATASTORE" "$dir" 2>&1)"
    case $? in 0) return 0 ;; 124) ;; *) die "cannot create the datastore: $(tail -n 3 <<<"$out")" ;; esac
  fi
  while creating && (( SECONDS < end )); do sleep 5; done
  creating && { echo "still creating: $(chunk_folders) of $folders folders"; return 0; }
  known || die "the datastore was not created: see the task on the backup server"
}

# --- accounts --------------------------------------------------------------------------------------------
# A real login is the only honest check of a password. It goes through a file, not the command line.
login() {
  curl -fsk --max-time 20 -o /dev/null https://127.0.0.1:8007/api2/json/access/ticket \
    --data-urlencode "username=$1" --data-urlencode "password@-" < <(printf %s "$2")
}
granted() { json acl list | jq -e --arg u "$1" --arg r "$2" --arg p "$3" \
  'any(.[]; .ugid == $u and .roleid == $r and .path == $p)' >/dev/null; }

grant() { proxmox-backup-manager acl update "$3" "$2" --auth-id "$1" || die "cannot give $1 the role $2 on $3"; }

users_ready() {
  local u
  for u in "$MANAGE_USER" "$STORAGE_USER"; do
    json user list | jq -e --arg u "$u" 'any(.[]; .userid == $u and .enable != false)' >/dev/null || return 1
  done
  granted "$MANAGE_USER" DatastoreAdmin "/datastore/$DATASTORE" && granted "$MANAGE_USER" Audit /system &&
    granted "$STORAGE_USER" DatastoreBackup "/datastore/$DATASTORE" &&
    login "$MANAGE_USER" "$MANAGE_PASSWORD" && login "$STORAGE_USER" "$STORAGE_PASSWORD"
}

account() {  # name, password, comment
  if ! json user list | jq -e --arg u "$1" 'any(.[]; .userid == $u)' >/dev/null; then
    proxmox-backup-manager user create "$1" --comment "$3" >/dev/null || die "cannot create $1"
  else
    proxmox-backup-manager user update "$1" --enable true >/dev/null || die "cannot enable $1"
  fi
  login "$1" "$2" && return 0
  proxmox-backup-debug api set /access/password --userid "$1" --password "$2" >/dev/null ||
    die "cannot set the password of $1"
}

users_apply() {
  account "$MANAGE_USER" "$MANAGE_PASSWORD" "Proxer: retention, checks and state of the backups"
  account "$STORAGE_USER" "$STORAGE_PASSWORD" "Proxmox VE: writes and reads backups, cannot remove any"
  grant "$MANAGE_USER" DatastoreAdmin "/datastore/$DATASTORE"
  grant "$MANAGE_USER" Audit /system
  grant "$STORAGE_USER" DatastoreBackup "/datastore/$DATASTORE"
  users_ready || die "the accounts do not work: is proxmox-backup-proxy running?"
}

case "${1:-} ${2:-}" in
  "ready mount") mount_ready ;;
  "ready datastore") known && ! creating ;;
  "ready users") users_ready ;;
  "apply mount") mount_apply ;;
  "apply datastore") datastore_apply ;;
  "apply users") users_apply ;;
  *) die "usage: proxer-pbs ready|apply mount|datastore|users" ;;
esac
