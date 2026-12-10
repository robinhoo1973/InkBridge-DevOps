#!/usr/bin/env bash
# Boot a disposable overlay of the cached clean OS image.
set -euo pipefail
OS_FAMILY=${1:?usage: boot.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase boot START

WORK=$(os_work_dir)
CACHE=$(os_cache_dir)
RUN_VM="inkbridge-${VM_ID}"
qemu_pid=""
tart_pid=""

cleanup_failed() {
  if [ -n "$qemu_pid" ] && kill -0 "$qemu_pid" 2>/dev/null; then
    kill "$qemu_pid" 2>/dev/null || true
    wait "$qemu_pid" 2>/dev/null || true
  fi
  if [ -n "$tart_pid" ] && kill -0 "$tart_pid" 2>/dev/null; then
    tart stop "$RUN_VM" >/dev/null 2>&1 || true
    kill "$tart_pid" 2>/dev/null || true
  fi
}
trap 'rc=$?; if [ "$rc" -ne 0 ]; then cleanup_failed; phase boot FAIL "exit $rc"; fi' EXIT

case "$OS_FAMILY" in
  linux|windows)
    [ -f "$CACHE/golden.qcow2" ] || die "golden image missing: $CACHE/golden.qcow2"
    rm -f "$WORK/run.qcow2" "$WORK/qmp.sock" "$WORK/console.log"
    qemu-img create -q -f qcow2 -F qcow2 -b "$CACHE/golden.qcow2" "$WORK/run.qcow2"

    common=(
      -machine q35,accel=kvm -cpu host -smp 4
      -netdev user,id=net0,hostfwd=tcp:127.0.0.1:${VM_SSH_PORT}-:22
      -device qemu-xhci,id=xhci
      -qmp unix:"$WORK/qmp.sock",server=on,wait=off
      -display none -serial file:"$WORK/console.log"
      -daemonize -pidfile "$WORK/qemu.pid"
    )

    if [ "$OS_FAMILY" = linux ]; then
      env -u RUNNER_TRACKING_ID qemu-system-x86_64 "${common[@]}" -m 4096 \
        -drive file="$WORK/run.qcow2",if=virtio,format=qcow2 \
        -device virtio-net-pci,netdev=net0 \
        -device virtio-rng-pci \
        -vnc 127.0.0.1:15
      vnc="127.0.0.1:15"
    else
      OVMF_CODE=${OVMF_CODE:-/usr/share/OVMF/OVMF_CODE_4M.fd}
      OVMF_VARS_SRC=${OVMF_VARS_SRC:-/usr/share/OVMF/OVMF_VARS_4M.fd}
      [ -f "$CACHE/OVMF_VARS.fd" ] || die "Windows OVMF vars missing from cache; re-provision"
      cp "$CACHE/OVMF_VARS.fd" "$WORK/OVMF_VARS.fd"
      env -u RUNNER_TRACKING_ID qemu-system-x86_64 "${common[@]}" -m 6144 \
        -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
        -drive if=pflash,format=raw,file="$WORK/OVMF_VARS.fd" \
        -drive file="$WORK/run.qcow2",if=none,id=disk0,format=qcow2 \
        -device ide-hd,drive=disk0,bus=ide.0 \
        -device e1000e,netdev=net0 \
        -vnc 127.0.0.1:16 \
        -boot order=c,menu=off
      vnc="127.0.0.1:16"
    fi
    qemu_pid=$(cat "$WORK/qemu.pid")
    wait_ssh 900 || { tail -n 80 "$WORK/console.log" >&2 || true; die "guest SSH did not become ready"; }
    kernel=$(vm_ssh uname -r)
    log "guest kernel: $kernel"
    case "$kernel" in
      *cloud*) die "cloud kernel lacks USB/DRM modules; re-provision the Linux guest" ;;
    esac
    cat >"$(vm_env_file)" <<EOF
VM_SSH_HOST=127.0.0.1
VM_SSH_PORT=$VM_SSH_PORT
VM_SSH_USER=$VM_SSH_USER
VM_VNC=$vnc
VM_PID=$qemu_pid
VM_DISK=$WORK/run.qcow2
EOF
    ;;
  macos)
    tart list --format json | python3 -c '
import json, sys
name = sys.argv[1]
data = json.load(sys.stdin)
sys.exit(0 if any(item.get("Name") == name for item in data) else 1)
' "$RUN_VM" && tart delete "$RUN_VM" >/dev/null 2>&1 || true
    tart clone inkbridge-macos-base "$RUN_VM"
    nohup env -u RUNNER_TRACKING_ID tart run --vnc-experimental "$RUN_VM" >"$WORK/tart.log" 2>&1 &
    tart_pid=$!
    for _ in $(seq 1 120); do
      vm_ip=$(tart ip "$RUN_VM" 2>/dev/null || true)
      [ -n "$vm_ip" ] && break
      sleep 2
    done
    [ -n "${vm_ip:-}" ] || die "macOS VM did not get an IP"
    vnc_url=$(grep -Eo 'vnc://[^ ]+' "$WORK/tart.log" | tail -1 || true)
    cat >"$(vm_env_file)" <<EOF
VM_SSH_HOST=$vm_ip
VM_SSH_PORT=22
VM_SSH_USER=admin
VM_VNC=$vnc_url
VM_TART=$RUN_VM
EOF
    . "$(vm_env_file)"
    wait_ssh 600 || die "macOS guest SSH did not become ready"
    ;;
  *)
    die "unknown OS: $OS_FAMILY"
    ;;
esac

phase boot PASS "guest reachable"
trap - EXIT
