#!/usr/bin/env bash
# Validate an adjudicated report and fail unless its verdict is PASS.
set -euo pipefail
arg=${1:?usage: gate.sh <report-dir|linux|windows|macos>}
here=$(cd "$(dirname "$0")" && pwd)
case "$arg" in
  linux|windows|macos)
    OS_FAMILY=$arg
    export OS_FAMILY
    source "$here/../qemu/lib.sh"
    dir=$REPORT_DIR
    ;;
  *)
    dir=$arg
    ;;
esac
"$here/check_report.sh" "$dir"
verdict=$(tr -d '[:space:]' <"$dir/verdict")
echo "$arg verdict: $verdict"
[ "$verdict" = PASS ]
