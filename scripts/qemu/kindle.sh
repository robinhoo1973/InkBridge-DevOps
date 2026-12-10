#!/usr/bin/env bash
# Create and attach a virtual Kindle volume.
#
# Linux/Windows guest:
#   512 MiB raw disk -> MBR -> FAT32 label "Kindle" -> QEMU usb-storage.
# macOS guest:
#   512 MiB MS-DOS DMG -> hdiutil attach at /Volumes/Kindle.
set -euo pipefail

CMD=${1:?usage: kindle.sh <create|attach|detach> <linux|windows|macos>}
OS_FAMILY=${2:?usage: kindle.sh <create|attach|detach> <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs
phase kindle START
trap 'rc=$?; if [ "$rc" -ne 0 ]; then phase kindle FAIL "exit $rc"; fi' EXIT

WORK=$(os_work_dir)
case "$OS_FAMILY" in
  macos) IMG="$WORK/kindle.dmg" ;;
  *) IMG="$WORK/kindle.img" ;;
esac
STAGE="$WORK/kindle-root"
KINDLE_FIXTURE_VERSION=2

populate_stage() {
  rm -rf "$STAGE"
  mkdir -p "$STAGE/documents" "$STAGE/system" "$STAGE/koreader/weread/cache/testbook"
  mkdir -p "$STAGE/documents/测试书.sdr" "$STAGE/documents/测试书_B012345678.sdr"
  cat >"$STAGE/documents/My Clippings.txt" <<'EOF'
测试书 (测试作者)
- 您在第 10 页（位置 #100-102）的标注 | 添加于 2026年1月1日星期四 上午12:00:00

这是自动化测试使用的高亮
==========
EOF
  printf 'test-fixture' >"$STAGE/documents/测试书.azw3"
  printf 'cloud-alias-fixture' >"$STAGE/documents/测试书_B012345678.azw3"
  python3 "$ROOT/scripts/qemu/krds_fixture.py" \
    "$STAGE/documents/测试书.sdr/测试书.azw3f" 1234
  python3 "$ROOT/scripts/qemu/krds_fixture.py" \
    "$STAGE/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f" 5678
  python3 "$ROOT/scripts/qemu/krds_fixture.py" \
    "$STAGE/documents/测试书_B012345678.sdr/测试书_B012345678.azw3r" 6789
  : >"$STAGE/system/version.txt"
  printf '%s' '{"title":"测试书","author":"测试作者","book_id":"testbook"}' \
    >"$STAGE/koreader/weread/cache/testbook/metadata.json"
}

fixture_current() {
  [ -f "$IMG" ] && [ "$(cat "$WORK/kindle-fixture.version" 2>/dev/null || true)" = "$KINDLE_FIXTURE_VERSION" ]
}

create_linux_image() {
  fixture_current && return 0
  log "creating 512MiB Kindle FAT32 image"
  rm -f "$IMG"
  truncate -s 512M "$IMG"
  parted -s "$IMG" mklabel msdos mkpart primary fat32 1MiB 100%
  mkfs.vfat -F 32 -n Kindle --offset 2048 "$IMG" >/dev/null
  populate_stage
  MTOOLS_SKIP_CHECK=1 mmd -i "$IMG@@1M" ::/documents ::/system ::/koreader ::/koreader/weread ::/koreader/weread/cache ::/koreader/weread/cache/testbook
  MTOOLS_SKIP_CHECK=1 mcopy -i "$IMG@@1M" -s "$STAGE/documents" "$STAGE/system" "$STAGE/koreader" ::/
  printf '%s\n' "$KINDLE_FIXTURE_VERSION" >"$WORK/kindle-fixture.version"
}

create_macos_image() {
  fixture_current && return 0
  log "creating 512MiB Kindle MS-DOS DMG"
  rm -f "$IMG"
  populate_stage
  hdiutil create -quiet -size 512m -fs MS-DOS -volname Kindle -format UDRW -srcfolder "$STAGE" "$IMG"
  printf '%s\n' "$KINDLE_FIXTURE_VERSION" >"$WORK/kindle-fixture.version"
}

case "$CMD" in
  create)
    case "$OS_FAMILY" in
      linux|windows) create_linux_image ;;
      macos) create_macos_image ;;
      *) die "unknown OS: $OS_FAMILY" ;;
    esac
    phase kindle PASS "image ready: $IMG"
    ;;
  attach)
    case "$OS_FAMILY" in
      linux|windows)
        create_linux_image
        sock=$(qmp_socket)
        [ -S "$sock" ] || die "QMP socket missing: $sock"
        python3 "$ROOT/scripts/qemu/qmp.py" attach-usb "$sock" "$IMG" kindle
        case "$OS_FAMILY" in
          linux)
            vm_ssh "for i in \$(seq 1 30); do lsblk -J -o NAME,LABEL,MOUNTPOINT | grep -q '\"Kindle\"' && exit 0; sleep 1; done; echo 'Kindle volume not detected' >&2; exit 1"
            ;;
          windows)
            vm_ssh "powershell -NoProfile -Command \"if (-not (Get-Volume | Where-Object FileSystemLabel -like '*Kindle*')) { exit 1 }\""
            ;;
        esac
        ;;
      macos)
        create_macos_image
        load_vm_env
        vm_ssh "hdiutil detach /Volumes/Kindle >/dev/null 2>&1 || true; rm -rf /Volumes/Kindle"
        vm_scp "$IMG" "/tmp/ib-kindl.img"
        vm_ssh "mkdir -p /Volumes/Kindle && hdiutil attach -nobrowse -mountpoint /Volumes/Kindle /tmp/ib-kindl.img >/dev/null && test -d /Volumes/Kindle/documents"
        ;;
    esac
    phase kindle PASS "virtual Kindle attached"
    ;;
  detach)
    case "$OS_FAMILY" in
      linux|windows)
        sock=$(qmp_socket)
        if [ -S "$sock" ]; then
          python3 "$ROOT/scripts/qemu/qmp.py" detach-usb "$sock" kindle || true
        fi
        ;;
      macos)
        vm_ssh "hdiutil detach /Volumes/Kindle >/dev/null 2>&1 || true" || true
        ;;
    esac
    phase kindle PASS "virtual Kindle detached"
    ;;
  *)
    die "unknown command: $CMD"
    ;;
esac
