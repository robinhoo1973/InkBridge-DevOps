#!/usr/bin/env bash
# Shared helpers for the InkBridge QEMU E2E workflows.
set -euo pipefail

ROOT=${ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}
REPORT_DIR=${REPORT_DIR:-$ROOT/report}
WORK_ROOT=${WORK_ROOT:-${RUNNER_TEMP:-/tmp}/inkbridge-e2e}
if [ -z "${QEMU_CACHE_ROOT:-}" ]; then
  if [ "$(uname -s)" = Darwin ]; then
    QEMU_CACHE_ROOT="$HOME/Library/Caches/inkbridge-e2e"
  else
    QEMU_CACHE_ROOT="$HOME/.cache/inkbridge-e2e"
  fi
fi
CACHE_ROOT=$QEMU_CACHE_ROOT
OS_FAMILY=${OS_FAMILY:-}
VM_ID=${VM_ID:-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-0}}
QEMU_IMAGE_REVISION=${QEMU_IMAGE_REVISION:-1}

case "${OS_FAMILY:-}" in
  linux)
    VM_SSH_PORT=${VM_SSH_PORT:-2222}
    VM_SSH_USER=${VM_SSH_USER:-runner}
    ;;
  windows)
    VM_SSH_PORT=${VM_SSH_PORT:-2223}
    VM_SSH_USER=${VM_SSH_USER:-runner}
    ;;
  macos)
    VM_SSH_PORT=${VM_SSH_PORT:-22}
    VM_SSH_USER=${VM_SSH_USER:-admin}
    ;;
esac

log() {
  mkdir -p "$REPORT_DIR/logs"
  printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$REPORT_DIR/logs/orchestrator.log"
}

warn() { log "WARN: $*"; }

die() {
  log "ERROR: $*"
  exit 1
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "missing command: $1"
}

download_file() {
  local url=$1 out=$2 dir base tmp connections src
  [ -s "$out" ] && return 0
  case "$url" in
    file://*)
      src=${url#file://}
      [ -f "$src" ] || die "local media not found: $src"
      mkdir -p "$(dirname "$out")"
      cp -f "$src" "$out"
      return 0
      ;;
  esac
  if [ -f "$url" ]; then
    mkdir -p "$(dirname "$out")"
    cp -f "$url" "$out"
    return 0
  fi
  dir=$(dirname "$out")
  base=$(basename "$out")
  tmp="${base}.tmp"
  mkdir -p "$dir"
  log "downloading $(basename "$out")"
  if command -v aria2c >/dev/null 2>&1; then
    connections=${ARIA2_CONNECTIONS:-8}
    stall_limit=${ARIA2_STALL_SECONDS:-120}
    aria2c --allow-overwrite=true --auto-file-renaming=false \
      --file-allocation=none --summary-interval=0 --console-log-level=warn \
      --max-tries=5 --retry-wait=5 --continue=true \
      --connect-timeout=20 --timeout=60 --lowest-speed-limit=10K \
      -x "$connections" -s "$connections" -k 1M \
      -d "$dir" -o "$tmp" "$url" &
    aria_pid=$!
    last=-1
    stalled=0
    while kill -0 "$aria_pid" 2>/dev/null; do
      size=$(wc -c <"$dir/$tmp" 2>/dev/null || printf '0')
      if [ "$size" -gt "$last" ]; then
        last=$size
        stalled=0
      else
        stalled=$((stalled + 5))
        if [ "$stalled" -ge "$stall_limit" ]; then
          warn "aria2c stalled for ${stall_limit}s; falling back to curl"
          kill "$aria_pid" 2>/dev/null || true
          break
        fi
      fi
      sleep 5
    done
    if wait "$aria_pid"; then
      mv "$dir/$tmp" "$out"
      return 0
    fi
    rm -f "$dir/$tmp.aria2"
    warn "aria2c failed; resuming with curl"
  fi
  curl -fL --retry 5 --retry-delay 5 --continue-at - -o "$out.tmp" "$url" || \
    curl -fL --retry 5 --retry-delay 5 -o "$out.tmp" "$url"
  mv "$out.tmp" "$out"
}

ensure_dirs() {
  mkdir -p "$REPORT_DIR"/logs "$REPORT_DIR"/screenshots
  mkdir -p "$(os_work_dir)" "$(os_cache_dir)"
}

os_cache_dir() { printf '%s/%s' "$CACHE_ROOT" "$OS_FAMILY"; }
os_work_dir() { printf '%s/%s' "$WORK_ROOT" "$OS_FAMILY"; }
vm_env_file() { printf '%s/vm.env' "$(os_work_dir)"; }
qmp_socket() { printf '%s/qmp.sock' "$(os_work_dir)"; }
qemu_pidfile() { printf '%s/qemu.pid' "$(os_work_dir)"; }
ssh_key_path() { printf '%s/ssh/id_ed25519' "$CACHE_ROOT"; }

ensure_ssh_key() {
  local key
  key=$(ssh_key_path)
  mkdir -p "$(dirname "$key")"
  chmod 700 "$(dirname "$key")"
  if [ ! -f "$key" ]; then
    ssh-keygen -q -t ed25519 -N '' -C "inkbridge-e2e" -f "$key"
    chmod 600 "$key"
  fi
}

phase() {
  local name=$1 status=$2 detail=${3:-}
  mkdir -p "$REPORT_DIR"
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$name" "$status" "$detail" >>"$REPORT_DIR/phases.tsv"
  log "phase $name: $status${detail:+ ($detail)}"
}

case_result() {
  local name=$1 status=$2 detail=${3:-}
  mkdir -p "$REPORT_DIR"
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$name" "$status" "$detail" >>"$REPORT_DIR/cases.tsv"
}

load_vm_env() {
  local f
  f=$(vm_env_file)
  [ -f "$f" ] || die "VM state not found: $f"
  # shellcheck disable=SC1090
  . "$f"
}

ssh_base() {
  local key
  key=$(ssh_key_path)
  printf '%s\0' ssh \
    -p "${VM_SSH_PORT}" \
    -i "$key" \
    -o BatchMode=yes \
    -o StrictHostKeyChecking=no \
    -o UserKnownHostsFile=/dev/null \
    -o ConnectTimeout=5 \
    -o ServerAliveInterval=5 \
    -o LogLevel=ERROR
}

vm_ssh() {
  local host=${VM_SSH_HOST:-127.0.0.1}
  local args=()
  while IFS= read -r -d '' arg; do args+=("$arg"); done < <(ssh_base)
  "${args[@]}" "${VM_SSH_USER}@${host}" "$@"
}

vm_scp() {
  local src=$1 dst=$2 host=${VM_SSH_HOST:-127.0.0.1}
  local key
  key=$(ssh_key_path)
  scp -q -P "${VM_SSH_PORT}" -i "$key" \
    -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    "$src" "${VM_SSH_USER}@${host}:${dst}"
}

vm_scp_from() {
  local src=$1 dst=$2 host=${VM_SSH_HOST:-127.0.0.1}
  local key
  key=$(ssh_key_path)
  scp -q -P "${VM_SSH_PORT}" -i "$key" \
    -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    "${VM_SSH_USER}@${host}:${src}" "$dst"
}

wait_tcp() {
  local host=$1 port=$2 timeout=${3:-300} start
  start=$(date +%s)
  while :; do
    if (exec 3<>"/dev/tcp/$host/$port") 2>/dev/null; then
      exec 3>&- 3<&-
      return 0
    fi
    if [ $(( $(date +%s) - start )) -ge "$timeout" ]; then
      return 1
    fi
    sleep 2
  done
}

wait_ssh() {
  local timeout=${1:-600} start
  start=$(date +%s)
  while :; do
    if vm_ssh true >/dev/null 2>&1; then
      return 0
    fi
    if [ $(( $(date +%s) - start )) -ge "$timeout" ]; then
      return 1
    fi
    sleep 3
  done
}

cache_metadata() {
  printf '%s/metadata.json' "$(os_cache_dir)"
}

cache_hit() {
  local golden meta revision
  golden="$(os_cache_dir)/golden.qcow2"
  meta=$(cache_metadata)
  [ -f "$golden" ] && [ -f "$meta" ] || return 1
  if [ "$OS_FAMILY" = windows ] && [ ! -f "$(os_cache_dir)/OVMF_VARS.fd" ]; then
    return 1
  fi
  python3 - "$meta" "$QEMU_IMAGE_REVISION" "${QEMU_OS_VERSION:-}" <<'PY'
import json, sys
try:
    doc = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(1)
if doc.get("revision", "") != sys.argv[2]:
    sys.exit(1)
if sys.argv[3] and doc.get("version", "") != sys.argv[3]:
    sys.exit(1)
PY
}

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

sha512_file() {
  if command -v sha512sum >/dev/null 2>&1; then
    sha512sum "$1" | awk '{print $1}'
  else
    shasum -a 512 "$1" | awk '{print $1}'
  fi
}

write_metadata() {
  local os=$1 version=$2 golden=$3
  local sha created revision
  created=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  revision=$QEMU_IMAGE_REVISION
  if [ -f "$golden" ]; then
    sha=$(sha256_file "$golden")
  else
    sha=""
  fi
  python3 - "$(cache_metadata)" "$os" "$version" "$sha" "$created" "$revision" <<'PY'
import json, sys
path, os_name, version, sha, created, revision = sys.argv[1:7]
json.dump({
    "schema": 1,
    "os": os_name,
    "version": version,
    "sha256": sha,
    "created": created,
    "revision": revision,
}, open(path, "w"), indent=2)
PY
}

screenshot() {
  local name=$1
  "$ROOT/scripts/qemu/screenshot.sh" "$OS_FAMILY" "$name"
}

copy_credentials_to_guest() {
  local guest_dir=$1
  [ "${ONLINE:-false}" = "true" ] || return 0
  [ -n "${WEREAD_CONFIG_DIR:-}" ] || die "ONLINE=true but WEREAD_CONFIG_DIR is not set"
  [ -f "$WEREAD_CONFIG_DIR/credentials.json" ] || die "missing $WEREAD_CONFIG_DIR/credentials.json"
  vm_ssh "rm -rf '$guest_dir' && mkdir -p '$guest_dir' && chmod 700 '$guest_dir'"
  vm_scp "$WEREAD_CONFIG_DIR/credentials.json" "$guest_dir/credentials.json"
  vm_ssh "chmod 600 '$guest_dir/credentials.json'"
}
