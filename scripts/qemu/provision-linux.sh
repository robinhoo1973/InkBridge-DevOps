#!/usr/bin/env bash
# Provision a clean Ubuntu 24.04 GUI guest and cache it as golden.qcow2.
set -euo pipefail
export OS_FAMILY=linux
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase provision START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

CACHE=$(os_cache_dir)
WORK=$(os_work_dir)
BASE="$CACHE/base/noble-server-cloudimg-amd64.img"
IMAGE_URL=${UBUNTU_IMAGE_URL:-https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img}
SUMS_URL=${UBUNTU_SUMS_URL:-https://cloud-images.ubuntu.com/noble/current/SHA256SUMS}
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

download() {
  local url=$1 out=$2
  if [ ! -f "$out" ]; then
    log "downloading $url"
    curl -fL --retry 3 --retry-delay 5 -o "$out.tmp" "$url"
    mv "$out.tmp" "$out"
  fi
}

if [ ! -f "$BASE" ]; then
  download "$IMAGE_URL" "$BASE"
fi
download "$SUMS_URL" "$CACHE/base/SHA256SUMS"
expected=$(awk -v f="$(basename "$BASE")" '
  {
    name = $2
    sub(/^\*/, "", name)
    if (name == f || name == "ubuntu-" f || f == "ubuntu-" name) {
      print $1
      exit
    }
  }
' "$CACHE/base/SHA256SUMS")
[ -n "$expected" ] || die "cannot find checksum for $(basename "$BASE")"
actual=$(sha256_file "$BASE")
[ "$actual" = "$expected" ] || die "Ubuntu image checksum mismatch: $actual != $expected"

ensure_ssh_key
pubkey=$(cat "$(ssh_key_path).pub")
cat >"$WORK/user-data" <<EOF
#cloud-config
users:
  - default
  - name: runner
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    lock_passwd: true
    ssh_authorized_keys:
      - $pubkey
ssh_pwauth: false
package_update: true
EOF
cat >"$WORK/meta-data" <<EOF
instance-id: inkbridge-e2e-${VM_ID}
local-hostname: inkbridge-linux
EOF
rm -f "$WORK/seed.iso"
cloud-localds "$WORK/seed.iso" "$WORK/user-data" "$WORK/meta-data"

rm -f "$WORK/disk.qcow2" "$WORK/console.log"
qemu-img create -q -f qcow2 -F qcow2 -b "$BASE" "$WORK/disk.qcow2" 20G

log "booting Ubuntu cloud image for provisioning"
qemu-system-x86_64 \
  -machine q35,accel=kvm -cpu host -smp 4 -m 8192 \
  -drive file="$WORK/disk.qcow2",if=virtio,format=qcow2 \
  -drive file="$WORK/seed.iso",media=cdrom,readonly=on \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:${VM_SSH_PORT}-:22 \
  -device virtio-net-pci,netdev=net0 \
  -device virtio-rng-pci \
  -display none -serial file:"$WORK/console.log" \
  -daemonize -pidfile "$WORK/qemu.pid"
qemu_pid=$(cat "$WORK/qemu.pid")

if ! wait_ssh 1800; then
  tail -n 80 "$WORK/console.log" >&2 || true
  die "Linux guest did not become reachable over SSH"
fi

log "running Linux guest bootstrap"
vm_ssh 'bash -s' <<'EOF'
set -euo pipefail
sudo cloud-init status --wait || true
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  xvfb openbox x11-utils imagemagick xdotool \
  libgl1-mesa-dri libgl1-mesa-dev xorg-dev \
  libwayland-dev libxkbcommon-dev libxkbcommon-x11-0 \
  libxcursor1 libxrandr2 libxinerama1 libxi6 libxxf86vm1 \
  dbus-x11 fonts-noto-cjk ca-certificates curl unzip python3
sudo systemctl disable --now unattended-upgrades >/dev/null 2>&1 || true
sudo apt-get clean
mkdir -p "$HOME/.local/bin" "$HOME/.config"
EOF

log "shutting down Linux guest"
vm_ssh 'sudo poweroff' >/dev/null 2>&1 || true
for _ in $(seq 1 120); do
  kill -0 "$qemu_pid" 2>/dev/null || break
  sleep 1
done
kill -0 "$qemu_pid" 2>/dev/null && die "Linux guest did not shut down"
qemu_pid=""

log "caching clean Linux guest"
"$ROOT/scripts/qemu/cache.sh" save linux "$WORK/disk.qcow2"
phase provision PASS "Ubuntu 24.04 guest provisioned"
trap - EXIT
