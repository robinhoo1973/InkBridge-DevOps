#!/usr/bin/env bash
# Always-run report step. Redacts logs, renders reports, writes the verdict file.
set -euo pipefail
OS_FAMILY=${1:?usage: report.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/../qemu/lib.sh"
ensure_dirs
phase report START

"$ROOT/scripts/e2e/redact.sh" "$REPORT_DIR"

if python3 "$ROOT/scripts/e2e/report.py" \
  --dir "$REPORT_DIR" \
  --os "$OS_FAMILY" \
  --product-ref "${PRODUCT_REF:-}" \
  --provenance "${INKBRIDGE_PROVENANCE:-test-build}"; then
  phase report PASS
else
  phase report FAIL "report renderer failed"
  exit 1
fi
