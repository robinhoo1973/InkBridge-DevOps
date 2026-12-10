#!/usr/bin/env bash
# Always-run report step. Redacts logs, renders reports, writes the verdict file.
set -euo pipefail
OS_FAMILY=${1:?usage: report.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/../qemu/lib.sh"
ensure_dirs
phase report START

redact() {
  local f=$1
  [ -f "$f" ] || return 0
  python3 - "$f" <<'PY'
import re, sys
path = sys.argv[1]
try:
    text = open(path, encoding="utf-8", errors="replace").read()
except OSError:
    sys.exit(0)
text = re.sub(
    r"(?i)(access[_-]?token|refresh[_-]?token|authorization|cookie|set-cookie|credentials)([^\n]{0,240})",
    r"\1=<redacted>",
    text,
)
open(path, "w", encoding="utf-8").write(text)
PY
}

for f in "$REPORT_DIR"/logs/*; do
  [ -f "$f" ] && redact "$f"
done

if python3 "$ROOT/scripts/e2e/report.py" \
  --dir "$REPORT_DIR" \
  --os "$OS_FAMILY" \
  --product-ref "${PRODUCT_REF:-}"; then
  phase report PASS
else
  phase report FAIL "report renderer failed"
  exit 1
fi
