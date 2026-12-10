#!/usr/bin/env bash
# Stop and remove the disposable VM. Never touches the cached golden image.
set -euo pipefail
OS_FAMILY=${1:?usage: stop.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase cleanup START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase cleanup FAIL "exit $rc"; fi' EXIT

case "$OS_FAMILY" in
  linux|windows)
    if [ -f "$(vm_env_file)" ]; then
      . "$(vm_env_file)"
      sock=$(qmp_socket)
      if [ -S "$sock" ]; then
        python3 "$ROOT/scripts/qemu/qmp.py" quit "$sock" >/dev/null 2>&1 || true
      fi
      if [ -n "${VM_PID:-}" ]; then
        for _ in $(seq 1 60); do
          kill -0 "$VM_PID" 2>/dev/null || break
          sleep 1
        done
        kill -0 "$VM_PID" 2>/dev/null && kill "$VM_PID" 2>/dev/null || true
      fi
    fi
    rm -f "$(os_work_dir)/run.qcow2" "$(os_work_dir)/qmp.sock"
    phase cleanup PASS "QEMU stopped; overlay removed"
    ;;
  macos)
    vm=inkbridge-${VM_ID}
    if [ -f "$(vm_env_file)" ]; then
      . "$(vm_env_file)"
      vm=${VM_TART:-$vm}
      vm_ssh "hdiutil detach /Volumes/Kindle >/dev/null 2>&1 || true" >/dev/null 2>&1 || true
    fi
    tart stop "$vm" >/dev/null 2>&1 || true
    tart delete "$vm" >/dev/null 2>&1 || true
    phase cleanup PASS "macOS disposable VM removed"
    ;;
  *)
    die "unknown OS: $OS_FAMILY"
    ;;
esac
