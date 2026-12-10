#!/usr/bin/env bash
# Build a FAT32 VHDX labelled Kindle for the Windows E2E job.
set -euo pipefail

OUT=${1:?usage: kindle.sh <out-dir>}
ROOT=${ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}
mkdir -p "$OUT"

IMG="$OUT/kindle.raw"
VHDX="$OUT/kindle.vhdx"
STAGE="$OUT/stage"
rm -f "$IMG" "$VHDX"
rm -rf "$STAGE"
mkdir -p "$STAGE/documents" "$STAGE/system" \
  "$STAGE/documents/测试书.sdr" "$STAGE/documents/测试书_B012345678.sdr" \
  "$STAGE/koreader/weread/cache/testbook"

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

truncate -s 512M "$IMG"
parted -s "$IMG" mklabel msdos mkpart primary fat32 1MiB 100%
mkfs.vfat -F 32 -n Kindle --offset 2048 "$IMG" >/dev/null
MTOOLS_SKIP_CHECK=1 mmd -i "$IMG@@1M" ::/documents ::/system ::/koreader \
  ::/koreader/weread ::/koreader/weread/cache ::/koreader/weread/cache/testbook
MTOOLS_SKIP_CHECK=1 mcopy -i "$IMG@@1M" -s "$STAGE/documents" "$STAGE/system" "$STAGE/koreader" ::/
qemu-img convert -f raw -O vhdx "$IMG" "$VHDX"
qemu-img info "$VHDX"
rm -f "$IMG"
ls -lh "$VHDX"
