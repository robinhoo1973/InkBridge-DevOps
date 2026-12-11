#!/usr/bin/env bash
# Fail closed when an uploaded report is not a usable, adjudicated report.
set -euo pipefail
dir=${1:?usage: check_report.sh <report-dir>}
here=$(cd "$(dirname "$0")" && pwd)
for f in verdict index.html README.txt report.html results.json; do
  [ -f "$dir/$f" ] || { echo "missing report file: $dir/$f" >&2; exit 1; }
done
if grep -Eq "src=['\"]screenshots/" "$dir/index.html"; then
  echo "index.html still depends on relative screenshots; packaging failed" >&2
  exit 1
fi
python=${PYTHON:-}
if [ -z "$python" ]; then
  if command -v python3 >/dev/null 2>&1; then
    python=python3
  elif command -v python >/dev/null 2>&1; then
    python=python
  else
    echo "python3/python not found" >&2
    exit 1
  fi
fi
"$python" "$here/validate_report.py" --dir "$dir"
echo "report package ok: $dir"
