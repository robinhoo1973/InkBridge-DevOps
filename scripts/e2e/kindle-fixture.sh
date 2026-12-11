#!/usr/bin/env bash
# Stage the deterministic Kindle fixture tree used by the plan and smoke lanes.
# The caller is responsible for putting this tree on a FAT32 volume and
# exporting KINDLE_ROOT.
set -euo pipefail

dest=${1:?usage: kindle-fixture.sh <fixture-dir>}
root=$(cd "$(dirname "$0")/../.." && pwd)

rm -rf "$dest"
mkdir -p "$dest/documents/测试书.sdr" \
  "$dest/documents/测试书_B012345678.sdr" \
  "$dest/system" "$dest/koreader/weread/cache/testbook"

cat >"$dest/documents/My Clippings.txt" <<'EOF'
测试书 (测试作者)
- 您在第 10 页（位置 #100-102）的标注 | 添加于 2026年1月1日星期四 上午12:00:00

这是自动化测试使用的高亮
==========
EOF
printf 'test-fixture' >"$dest/documents/测试书.azw3"
printf 'cloud-alias-fixture' >"$dest/documents/测试书_B012345678.azw3"
python3 "$root/scripts/qemu/krds_fixture.py" \
  "$dest/documents/测试书.sdr/测试书.azw3f" 1234
python3 "$root/scripts/qemu/krds_fixture.py" \
  "$dest/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f" 5678
python3 "$root/scripts/qemu/krds_fixture.py" \
  "$dest/documents/测试书_B012345678.sdr/测试书_B012345678.azw3r" 6789
: >"$dest/system/version.txt"
printf '%s' '{"title":"测试书","author":"测试作者","book_id":"testbook"}' \
  >"$dest/koreader/weread/cache/testbook/metadata.json"

# Fail before the caller builds a filesystem if the fixture is incomplete.
test -f "$dest/documents/My Clippings.txt"
test -f "$dest/documents/测试书_B012345678.azw3"
test -f "$dest/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f"
test -f "$dest/documents/测试书_B012345678.sdr/测试书_B012345678.azw3r"
