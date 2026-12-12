#!/usr/bin/env bash
# Redact credential-like strings from captured logs before artifact upload.
# Accepts a report directory (redacts its logs/) or one log file.
set -euo pipefail
target=${1:?usage: redact.sh <report-dir|log-file>}
python=${PYTHON:-}
if [ -z "$python" ]; then
  # `command -v python3` can find the Microsoft Store execution alias on
  # Windows; probe that the interpreter actually runs before using it.
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 \
        && "$candidate" -c 'import sys' >/dev/null 2>&1; then
      python=$candidate
      break
    fi
  done
fi
[ -n "$python" ] || { echo "python3/python not found" >&2; exit 1; }
if [ -d "$target" ]; then
  [ -d "$target/logs" ] || exit 0
  files=("$target"/logs/*)
else
  files=("$target")
fi
for f in "${files[@]}"; do
  [ -f "$f" ] || continue
  "$python" - "$f" <<'PY'
import re, sys
path = sys.argv[1]
try:
    text = open(path, encoding="utf-8", errors="replace").read()
except OSError:
    sys.exit(0)
text, leaked = re.subn(
    r"(?i)(access[_-]?token|refresh[_-]?token|authorization|cookie|set-cookie|credentials)([^\n]{0,240})",
    r"\1=<redacted>",
    text,
)
if leaked:
    text += "\nE2E_LEAK_DETECTED\n"
open(path, "w", encoding="utf-8").write(text)
PY
done
