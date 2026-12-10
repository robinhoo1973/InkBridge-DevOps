#!/usr/bin/env bash
# Provision a clean Windows 11 evaluation guest and cache it as golden.qcow2.
#
# Requirements:
#   WINDOWS_ISO_URL       direct URL to a Windows 11 evaluation ISO (secret)
#   WINDOWS_ISO_SHA256    optional expected SHA256
set -euo pipefail
export OS_FAMILY=windows
source "$(dirname "$0")/lib.sh"
export QEMU_OS_VERSION=${QEMU_OS_VERSION:-windows11-eval}
ensure_dirs
phase provision START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

[ -n "${WINDOWS_ISO_URL:-}" ] || die "WINDOWS_ISO_URL is not set (repository secret)"
CACHE=$(os_cache_dir)
WORK=$(os_work_dir)
mkdir -p "$CACHE/base" "$WORK"

exec 9>"$CACHE/.lock"
flock 9

if cache_hit; then
  phase provision PASS "cache hit"
  trap - EXIT
  exit 0
fi

qemu_pid=""
cleanup() {
  if [ -n "$qemu_pid" ] && kill -0 "$qemu_pid" 2>/dev/null; then
    kill "$qemu_pid" 2>/dev/null || true
    wait "$qemu_pid" 2>/dev/null || true
  fi
}
trap 'rc=$?; cleanup; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

ISO="$CACHE/base/windows11-eval.iso"
download_file "$WINDOWS_ISO_URL" "$ISO"
if [ -n "${WINDOWS_ISO_SHA256:-}" ]; then
  actual=$(sha256_file "$ISO")
  [ "$actual" = "$WINDOWS_ISO_SHA256" ] || die "Windows ISO checksum mismatch"
fi

OVMF_CODE=${OVMF_CODE:-/usr/share/OVMF/OVMF_CODE_4M.fd}
OVMF_VARS_SRC=${OVMF_VARS_SRC:-/usr/share/OVMF/OVMF_VARS_4M.fd}
[ -f "$OVMF_CODE" ] || die "missing OVMF code: $OVMF_CODE"
[ -f "$OVMF_VARS_SRC" ] || die "missing OVMF vars: $OVMF_VARS_SRC"

ensure_ssh_key
pubkey=$(cat "$(ssh_key_path).pub")
admin_password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')
image_index=${WINDOWS_IMAGE_INDEX:-1}
python3 - "$ROOT/scripts/qemu/windows-autounattend.xml" "$WORK/autounattend.xml" "$admin_password" "$pubkey" "$image_index" <<'PY'
import sys
src, dst, password, pubkey, image_index = sys.argv[1:6]
text = open(src, encoding="utf-8").read()
text = (
    text.replace("@@ADMIN_PASSWORD@@", password)
    .replace("@@SSH_PUBKEY@@", pubkey)
    .replace("@@IMAGE_INDEX@@", image_index)
)
open(dst, "w", encoding="utf-8").write(text)
PY
rm -f "$WORK/autounattend.iso"
genisoimage -quiet -volid AUTOUNATTEND -o "$WORK/autounattend.iso" "$WORK/autounattend.xml"

rm -f "$WORK/disk.qcow2" "$WORK/OVMF_VARS.fd" "$WORK/console.log"
cp "$OVMF_VARS_SRC" "$WORK/OVMF_VARS.fd"
qemu-img create -q -f qcow2 "$WORK/disk.qcow2" 64G

log "booting Windows 11 evaluation ISO (unattended install; this can take 20-60 minutes)"
qemu-system-x86_64 \
  -machine q35,accel=kvm -cpu host -smp 4 -m 8192 \
  -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" \
  -drive if=pflash,format=raw,file="$WORK/OVMF_VARS.fd" \
  -drive file="$WORK/disk.qcow2",if=none,id=disk0,format=qcow2 \
  -device ide-hd,drive=disk0,bus=ide.0 \
  -drive file="$ISO",media=cdrom,readonly=on \
  -drive file="$WORK/autounattend.iso",media=cdrom,readonly=on \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:${VM_SSH_PORT}-:22 \
  -device e1000e,netdev=net0 \
  -device qemu-xhci,id=xhci \
  -vnc 127.0.0.1:16 \
  -qmp unix:"$WORK/qmp.sock",server=on,wait=off \
  -display none -serial file:"$WORK/console.log" \
  -daemonize -pidfile "$WORK/qemu.pid" \
  -boot once=d,menu=off
qemu_pid=$(cat "$WORK/qemu.pid")

if ! wait_ssh 5400; then
  tail -n 120 "$WORK/console.log" >&2 || true
  die "Windows guest did not become reachable over SSH"
fi

log "running Windows guest bootstrap"
vm_ssh "powershell -NoProfile -ExecutionPolicy Bypass -Command \"Set-Service sshd -StartupType Automatic; Start-Service sshd; powercfg /change standby-timeout-ac 0; powercfg /change monitor-timeout-ac 0; Set-ItemProperty -Path 'HKCU:\\Control Panel\\Desktop' -Name ScreenSaveActive -Value 0\"" || true

log "shutting down Windows guest"
vm_ssh 'shutdown /s /t 0' >/dev/null 2>&1 || true
for _ in $(seq 1 300); do
  kill -0 "$qemu_pid" 2>/dev/null || break
  sleep 1
done
kill -0 "$qemu_pid" 2>/dev/null && die "Windows guest did not shut down"
qemu_pid=""

log "caching clean Windows guest"
cp "$WORK/OVMF_VARS.fd" "$CACHE/OVMF_VARS.fd"
"$ROOT/scripts/qemu/cache.sh" save windows "$WORK/disk.qcow2"
phase provision PASS "Windows 11 evaluation guest provisioned"
trap - EXIT
