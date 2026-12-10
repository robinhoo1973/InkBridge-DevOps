#!/usr/bin/env bash
set -euo pipefail
OS_FAMILY=${1:?usage: preflight.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase preflight START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase preflight FAIL "exit $rc"; fi' EXIT

require_cmd python3
require_cmd ssh
require_cmd scp
require_cmd flock
require_cmd curl
require_cmd go
require_cmd tar

case "$OS_FAMILY" in
  linux|windows)
    require_cmd qemu-system-x86_64
    require_cmd qemu-img
    require_cmd parted
    require_cmd mkfs.vfat
    require_cmd mcopy
    [ -e /dev/kvm ] || die "/dev/kvm missing; QEMU/KVM requires a self-hosted runner with KVM"
    [ -r /dev/kvm ] && [ -w /dev/kvm ] || die "/dev/kvm not readable/writable by $(id -un)"
    qemu-system-x86_64 --version | head -1
    ;;
  macos)
    [ "$(uname -s)" = Darwin ] || die "macOS guests require an Apple hardware runner"
    [ "$(uname -m)" = arm64 ] || die "macOS guests require Apple Silicon"
    require_cmd tart
    require_cmd hdiutil
    tart --version
    ;;
esac

case "$OS_FAMILY" in
  linux)
    require_cmd cloud-localds
    ;;
  windows)
    require_cmd genisoimage
    require_cmd zip
    require_cmd x86_64-w64-mingw32-gcc
    [ -f /usr/share/OVMF/OVMF_CODE_4M.fd ] || die "OVMF firmware missing: /usr/share/OVMF/OVMF_CODE_4M.fd"
    [ -f /usr/share/OVMF/OVMF_VARS_4M.fd ] || die "OVMF vars missing: /usr/share/OVMF/OVMF_VARS_4M.fd"
    ;;
esac

case "$OS_FAMILY" in
  linux) NEED_GB=${MIN_FREE_GB:-40} ;;
  windows) NEED_GB=${MIN_FREE_GB:-80} ;;
  macos) NEED_GB=${MIN_FREE_GB:-80} ;;
esac
avail_kb=$(df -Pk "$WORK_ROOT" | awk 'NR==2 {print $4}')
[ -n "$avail_kb" ] || die "cannot determine free disk space for $WORK_ROOT"
avail_gb=$(( avail_kb / 1024 / 1024 ))
[ "$avail_gb" -ge "$NEED_GB" ] || die "insufficient disk: ${avail_gb}GB free, need ${NEED_GB}GB"

mkdir -p "$CACHE_ROOT"
[ -w "$CACHE_ROOT" ] || die "cache root not writable: $CACHE_ROOT"

phase preflight PASS "KVM=$( [ -e /dev/kvm ] && echo yes || echo no ) free=${avail_gb}GB"
trap - EXIT
