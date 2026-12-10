#!/usr/bin/env bash
# Fail closed when an uploaded report is not a usable, self-contained report.
set -euo pipefail
dir=${1:?usage: check_report.sh <report-dir>}
for f in verdict index.html README.txt report.html results.json; do
  [ -f "$dir/$f" ] || { echo "missing report file: $dir/$f" >&2; exit 1; }
done
if grep -Eq "src=['\"]screenshots/" "$dir/index.html"; then
  echo "index.html still depends on relative screenshots; packaging failed" >&2
  exit 1
fi
if command -v python3 >/dev/null 2>&1; then
  python3 - "$dir" <<'PY'
import json, sys
path = sys.argv[1] + "/results.json"
try:
    doc = json.load(open(path, encoding="utf-8"))
except Exception as exc:
    raise SystemExit("invalid results.json: %s" % exc)
if doc.get("verdict") not in ("PASS", "FAIL"):
    raise SystemExit("results.json has no verdict")
PY
fi
echo "report package ok: $dir"
