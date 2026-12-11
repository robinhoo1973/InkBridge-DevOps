#!/usr/bin/env bash
# Redact credential-like strings from captured logs before artifact upload.
set -euo pipefail
dir=${1:?usage: redact.sh <report-dir>}
[ -d "$dir/logs" ] || exit 0
for f in "$dir"/logs/*; do
  [ -f "$f" ] || continue
  python3 - "$f" <<'PY'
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
