#!/usr/bin/env bash
# Validate an adjudicated report and fail unless its verdict is PASS and its
# provenance is acceptable. Source-built lanes pass --allow-test-build; a
# release gate must not.
set -euo pipefail
allow_test_build=0
if [ "${1:-}" = "--allow-test-build" ]; then
  allow_test_build=1
  shift
fi
arg=${1:?usage: gate.sh [--allow-test-build] <report-dir|linux|windows|macos>}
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

python=${PYTHON:-}
if [ -z "$python" ]; then
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1; then
    python=python3
  elif command -v python >/dev/null 2>&1 && python -c 'import sys' >/dev/null 2>&1; then
    python=python
  else
    echo "python3/python not found" >&2
    exit 1
  fi
fi
results="$dir/results.json"
if command -v cygpath >/dev/null 2>&1; then
  results=$(cygpath -w "$results")
fi
provenance=$("$python" -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8")).get("provenance", ""))' "$results")
case "$provenance" in
  release) ;;
  test-build)
    if [ "$allow_test_build" -ne 1 ]; then
      echo "gate rejects test-build evidence for a release verdict" >&2
      exit 1
    fi
    ;;
  *)
    echo "gate cannot verify report provenance: ${provenance:-missing}" >&2
    exit 1
    ;;
esac
echo "$arg provenance: $provenance"
