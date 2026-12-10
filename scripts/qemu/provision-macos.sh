#!/usr/bin/env bash
# Provision a clean macOS guest on Apple Silicon.
#
# Apple's license only permits macOS virtualization on Apple-branded hardware.
# Tart uses Apple's Virtualization.framework; it is the supported backend here.
set -euo pipefail
export OS_FAMILY=macos
source "$(dirname "$0")/lib.sh"
export QEMU_OS_VERSION=${QEMU_OS_VERSION:-macos-tart-base}
ensure_dirs
phase provision START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

CACHE=$(os_cache_dir)
WORK=$(os_work_dir)
BASE_VM=inkbridge-macos-base
TART_BASE_IMAGE=${TART_BASE_IMAGE:-ghcr.io/cirruslabs/macos-sonoma-base:latest}
mkdir -p "$CACHE" "$WORK"
exec 9>"$CACHE/.lock"
flock 9

tart_has_vm() {
  tart list --format json 2>/dev/null | python3 -c '
import json, sys
name = sys.argv[1]
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(1)
sys.exit(0 if any(item.get("Name") == name for item in data) else 1)
' "$1"
}

metadata_ok() {
  local meta
  meta=$(cache_metadata)
  [ -f "$meta" ] || return 1
  python3 - "$meta" "$QEMU_IMAGE_REVISION" <<'PY'
import json, sys
try:
    doc = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(1)
sys.exit(0 if doc.get("revision") == sys.argv[2] else 1)
PY
}

if tart_has_vm "$BASE_VM" && metadata_ok; then
  phase provision PASS "cache hit"
  trap - EXIT
  exit 0
fi

if ! tart_has_vm "$BASE_VM"; then
  log "cloning macOS base VM from $TART_BASE_IMAGE"
  tart clone "$TART_BASE_IMAGE" "$BASE_VM"
fi

log "booting macOS base VM for SSH key provisioning"
tart run --no-graphics "$BASE_VM" >"$WORK/tart-base.log" 2>&1 &
tart_pid=$!
cleanup() {
  if [ -n "${tart_pid:-}" ] && kill -0 "$tart_pid" 2>/dev/null; then
    tart stop "$BASE_VM" >/dev/null 2>&1 || true
    kill "$tart_pid" 2>/dev/null || true
    wait "$tart_pid" 2>/dev/null || true
  fi
}
trap 'rc=$?; cleanup; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

ip=""
for _ in $(seq 1 120); do
  ip=$(tart ip "$BASE_VM" 2>/dev/null || true)
  [ -n "$ip" ] && break
  sleep 2
done
[ -n "$ip" ] || die "macOS VM did not get an IP"

ensure_ssh_key
pubkey=$(cat "$(ssh_key_path).pub")
for _ in $(seq 1 60); do
  if tart exec "$BASE_VM" -- true >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
tart exec "$BASE_VM" -- sh -c "mkdir -p /Users/admin/.ssh && chmod 700 /Users/admin/.ssh && grep -qF '$pubkey' /Users/admin/.ssh/authorized_keys 2>/dev/null || echo '$pubkey' >> /Users/admin/.ssh/authorized_keys && chmod 600 /Users/admin/.ssh/authorized_keys"

log "stopping macOS base VM"
tart stop "$BASE_VM" >/dev/null 2>&1 || true
for _ in $(seq 1 60); do
  kill -0 "$tart_pid" 2>/dev/null || break
  sleep 1
done
tart_pid=""

"$ROOT/scripts/qemu/cache.sh" save macos "$BASE_VM"
phase provision PASS "macOS base VM provisioned"
trap - EXIT
