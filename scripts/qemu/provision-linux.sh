#!/usr/bin/env bash
# Provision a clean Debian 13 minimal guest with XFCE and cache it as golden.qcow2.
set -euo pipefail
export OS_FAMILY=linux
source "$(dirname "$0")/lib.sh"
export QEMU_OS_VERSION=${QEMU_OS_VERSION:-debian-13-xfce}
ensure_dirs
phase provision START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase provision FAIL "exit $rc"; fi' EXIT

CACHE=$(os_cache_dir)
WORK=$(os_work_dir)
DEBIAN_RELEASE=${DEBIAN_RELEASE:-trixie}
DEBIAN_VERSION=${DEBIAN_VERSION:-13}
BASE="$CACHE/base/debian-${DEBIAN_VERSION}-genericcloud-amd64.qcow2"
IMAGE_URL=${DEBIAN_IMAGE_URL:-https://cloud.debian.org/images/cloud/${DEBIAN_RELEASE}/latest/debian-${DEBIAN_VERSION}-genericcloud-amd64.qcow2}
SUMS_URL=${DEBIAN_SUMS_URL:-https://cloud.debian.org/images/cloud/${DEBIAN_RELEASE}/latest/SHA512SUMS}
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

download_file "$IMAGE_URL" "$BASE"
download_file "$SUMS_URL" "$CACHE/base/SHA512SUMS"
expected=$(awk -v f="$(basename "$BASE")" '
  {
    name = $2
    sub(/^\*/, "", name)
    if (name == f || name == "debian-" f || f == "debian-" name) {
      print $1
      exit
    }
  }
' "$CACHE/base/SHA512SUMS")
[ -n "$expected" ] || die "cannot find SHA512 for $(basename "$BASE")"
actual=$(sha512_file "$BASE")
[ "$actual" = "$expected" ] || die "Debian image checksum mismatch"

ensure_ssh_key
pubkey=$(cat "$(ssh_key_path).pub")
cat >"$WORK/user-data" <<EOF
#cloud-config
users:
  - default
  - name: runner
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    lock_passwd: false
    ssh_authorized_keys:
      - $pubkey
ssh_pwauth: false
chpasswd:
  list: |
    runner:inkbridge-e2e
  expire: false
package_update: true
packages:
  - sudo
EOF
cat >"$WORK/meta-data" <<EOF
instance-id: inkbridge-e2e-${VM_ID}
local-hostname: inkbridge-linux
EOF
rm -f "$WORK/seed.iso"
cloud-localds "$WORK/seed.iso" "$WORK/user-data" "$WORK/meta-data"

rm -f "$WORK/disk.qcow2" "$WORK/console.log"
qemu-img create -q -f qcow2 -F qcow2 -b "$BASE" "$WORK/disk.qcow2" 20G

log "booting Debian cloud image for provisioning"
qemu-system-x86_64 \
  -machine q35,accel=kvm -cpu host -smp 4 -m 4096 \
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
  die "Debian guest did not become reachable over SSH"
fi

log "installing XFCE and GUI test environment"
vm_ssh 'bash -s' <<'EOF'
set -euo pipefail
sudo cloud-init status --wait || true
echo "lightdm shared/default-x-display-manager select lightdm" | sudo debconf-set-selections
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  linux-image-amd64 \
  xserver-xorg xinit x11-utils x11-xserver-utils xserver-xorg-video-vesa \
  xfce4-session xfwm4 xfce4-panel xfce4-settings xfce4-terminal xfdesktop4 thunar \
  lightdm lightdm-gtk-greeter dbus-x11 \
  fonts-noto-cjk imagemagick xdotool \
  libgl1 libgl1-mesa-dri libxkbcommon-x11-0 libxi6 libxcursor1 \
  libxrandr2 libxinerama1 libxxf86vm1 \
  ca-certificates curl unzip python3 usbutils
sudo fc-cache -f >/dev/null 2>&1 || true
fc-list | grep -qi 'Noto Sans CJK' || { echo 'CJK font missing' >&2; exit 1; }
cloud_pkgs=$(dpkg -l | awk '/^ii  linux-image-.*-cloud-amd64/ {print $2}')
if [ -n "$cloud_pkgs" ]; then
  sudo DEBIAN_FRONTEND=noninteractive apt-get purge -y $cloud_pkgs
fi
sudo update-grub
sudo groupadd -f autologin || true
sudo usermod -aG autologin runner || true
sudo mkdir -p /etc/lightdm/lightdm.conf.d /etc/xdg/autostart
sudo tee /etc/lightdm/lightdm.conf.d/50-inkbridge-e2e.conf >/dev/null <<'LIGHTDM'
[Seat:*]
autologin-user=runner
autologin-user-timeout=0
user-session=xfce
LIGHTDM
sudo tee /etc/xdg/autostart/inkbridge-e2e-xhost.desktop >/dev/null <<'XHOST'
[Desktop Entry]
Type=Application
Name=InkBridge E2E xhost
Exec=sh -c "xhost +local:"
OnlyShowIn=XFCE;
X-GNOME-Autostart-enabled=true
XHOST
sudo systemctl set-default graphical.target
sudo systemctl enable lightdm
sudo systemctl disable --now unattended-upgrades >/dev/null 2>&1 || true
sudo apt-get clean
EOF

log "shutting down Debian guest"
vm_ssh 'sudo poweroff' >/dev/null 2>&1 || true
for _ in $(seq 1 120); do
  kill -0 "$qemu_pid" 2>/dev/null || break
  sleep 1
done
kill -0 "$qemu_pid" 2>/dev/null && die "Debian guest did not shut down"
qemu_pid=""

log "caching clean Debian + XFCE guest"
"$ROOT/scripts/qemu/cache.sh" save linux "$WORK/disk.qcow2"
phase provision PASS "Debian ${DEBIAN_VERSION} + XFCE guest provisioned"
trap - EXIT
