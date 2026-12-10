#!/usr/bin/env bash
# Build a writable FAT32 Kindle volume for the macOS E2E job.
#
# hdiutil produces a partitioned MS-DOS (FAT32) UDRW image whose volume name
# is Kindle, so the test job can mount it at /Volumes/Kindle exactly like a
# real e-reader. The image is uploadable as an artifact because nearly all of
# its 512 MiB is zeroes.
set -euo pipefail

OUT=${1:?usage: kindle.sh <out-dir>}
ROOT=${ROOT:-$(cd "$(dirname "$0")/../.." && pwd)}
mkdir -p "$OUT"

IMG="$OUT/kindle.dmg"
STAGE="$OUT/stage"
rm -f "$IMG"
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

hdiutil create -quiet -size 128m -fs MS-DOS -volname Kindle -format UDRW \
  -srcfolder "$STAGE" "$IMG"

# Verify the image mounts and carries the fixture tree before uploading it.
mnt="$OUT/verify-mnt"
rm -rf "$mnt"
mkdir -p "$mnt"
hdiutil attach -nobrowse -mountpoint "$mnt" "$IMG" >/dev/null
trap 'hdiutil detach -force "$mnt" >/dev/null 2>&1 || true' EXIT
test -f "$mnt/documents/My Clippings.txt"
test -f "$mnt/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f"
printf 'write-probe' >"$mnt/documents/probe.txt"
[ "$(cat "$mnt/documents/probe.txt")" = "write-probe" ]
rm -f "$mnt/documents/probe.txt"
hdiutil detach -force "$mnt" >/dev/null 2>&1 || true
trap - EXIT
rm -rf "$mnt" "$STAGE"

ls -lh "$IMG"
