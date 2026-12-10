#!/usr/bin/env bash
# Fail the workflow when the report verdict is not PASS.
set -euo pipefail
OS_FAMILY=${1:?usage: gate.sh <linux|windows|macos>}
source "$(dirname "$0")/../qemu/lib.sh"
if [ ! -f "$REPORT_DIR/verdict" ]; then
  echo "missing $REPORT_DIR/verdict" >&2
  exit 1
fi
verdict=$(tr -d '[:space:]' <"$REPORT_DIR/verdict")
echo "$OS_FAMILY verdict: $verdict"
[ "$verdict" = PASS ]
