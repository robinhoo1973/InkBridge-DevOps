#!/usr/bin/env bash
# Local persistent cache for clean OS images.
#
# Subcommands:
#   cache.sh lookup <linux|windows|macos>
#   cache.sh save <linux|windows|macos> <disk-or-vm-name>
#   cache.sh invalidate <linux|windows|macos>
set -euo pipefail

CMD=${1:?usage: cache.sh <lookup|save|invalidate> <os> [disk]}
OS_FAMILY=${2:?usage: cache.sh <lookup|save|invalidate> <os> [disk]}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase cache START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase cache FAIL "exit $rc"; fi' EXIT

macos_cache_ready() {
  command -v tart >/dev/null 2>&1 || return 1
  tart list --format json 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(1)
for item in data:
    if item.get("Name") == "inkbridge-macos-base":
        sys.exit(0)
sys.exit(1)
'
}

macos_metadata_ok() {
  local meta
  meta=$(cache_metadata)
  [ -f "$meta" ] || return 1
  python3 - "$meta" "$QEMU_IMAGE_REVISION" "${QEMU_OS_VERSION:-}" <<'PY'
import json, sys
try:
    doc = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(1)
if doc.get("revision") != sys.argv[2]:
    sys.exit(1)
if sys.argv[3] and doc.get("version") != sys.argv[3]:
    sys.exit(1)
PY
}

case "$CMD" in
  lookup)
    hit=false
    reason="miss"
    if [ "$OS_FAMILY" = macos ]; then
      if macos_cache_ready && macos_metadata_ok; then
        hit=true
        reason="macOS base VM cached"
      else
        reason="macOS base VM missing or revision changed"
      fi
    else
      if cache_hit; then
        hit=true
        reason="golden qcow2 cached"
      else
        reason="golden qcow2 missing or revision changed"
      fi
    fi
    if [ -n "${GITHUB_OUTPUT:-}" ]; then
      printf 'hit=%s\n' "$hit" >>"$GITHUB_OUTPUT"
      printf 'reason=%s\n' "$reason" >>"$GITHUB_OUTPUT"
    fi
    phase cache PASS "$reason"
    ;;
  save)
    SRC=${3:?usage: cache.sh save <os> <disk-or-vm-name>}
    if [ "$OS_FAMILY" = macos ]; then
      write_metadata macos "${QEMU_OS_VERSION:-tart:${SRC}}" ""
      phase cache PASS "macOS base VM recorded"
      trap - EXIT
      exit 0
    fi
    [ -f "$SRC" ] || die "disk not found: $SRC"
    golden="$(os_cache_dir)/golden.qcow2"
    tmp="${golden}.tmp"
    if [ "${QEMU_CACHE_COMPRESS:-0}" = "1" ]; then
      log "compressing $SRC -> $tmp"
      qemu-img convert -p -O qcow2 -c "$SRC" "$tmp"
    else
      log "writing uncompressed golden $tmp (faster boot)"
      qemu-img convert -p -O qcow2 "$SRC" "$tmp"
    fi
    mv "$tmp" "$golden"
    write_metadata "$OS_FAMILY" "${QEMU_OS_VERSION:-qemu:${SRC}}" "$golden"
    phase cache PASS "golden qcow2 saved"
    ;;
  invalidate)
    rm -f "$(os_cache_dir)/golden.qcow2" "$(cache_metadata)"
    phase cache PASS "cache invalidated"
    ;;
  *)
    die "unknown command: $CMD"
    ;;
esac
