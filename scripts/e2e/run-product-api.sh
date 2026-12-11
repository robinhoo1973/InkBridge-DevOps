#!/usr/bin/env bash
# Exercise InkBridge's non-shipped e2e APIs and copy only observations.
set -euo pipefail
pid=""
tmp=""
stop_gui() {
  if [ -z "$pid" ]; then
    return 0
  fi
  # xvfb-run is a shell wrapper; kill its children (GUI and Xvfb) first,
  # then the wrapper itself, so no observer survives the script.
  pkill -P "$pid" 2>/dev/null || true
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  pid=""
}
cleanup() {
  stop_gui
  if [ -n "$tmp" ]; then
    rm -rf "$tmp"
    tmp=""
  fi
}
trap cleanup EXIT
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PRODUCT=${PRODUCT_REPO:-$ROOT/product}
OUT=${1:-$ROOT/report/product-api}
mkdir -p "$OUT"
# Resolve before cd so a relative argument keeps its original meaning.
OUT=$(cd "$OUT" && pwd)
[ -d "$PRODUCT/go" ] || { echo "product checkout missing: $PRODUCT" >&2; exit 1; }
command -v go >/dev/null 2>&1 || { echo "go not found" >&2; exit 1; }
cd "$PRODUCT/go"

echo "building service harness"
go build -tags e2e -o "$OUT/inkbridge-e2e" ./cmd/inkbridge-e2e

for scenario in $("$OUT/inkbridge-e2e" --list | grep -vx upload); do
  echo "running $scenario"
  "$OUT/inkbridge-e2e" --scenario "$scenario" --json-out "$OUT/$scenario.json" \
    >>"$OUT/service.log" 2>&1 || { cat "$OUT/service.log" >&2; exit 1; }
done

echo "verifying upload remains BLOCKED"
upload_log="$OUT/upload.log"
: > "$upload_log"
if "$OUT/inkbridge-e2e" --scenario upload --json-out "$OUT/upload.json" \
  >>"$upload_log" 2>&1; then
  echo "upload scenario unexpectedly PASSed" >&2
  exit 1
fi
grep -q 'E2E_STEP upload BLOCKED' "$upload_log" || {
  echo "upload scenario did not report BLOCKED" >&2
  exit 1
}

if [ "${E2E_GUI:-auto}" != "false" ]; then
  echo "building GUI observer"
  go build -tags e2e -o "$OUT/inkbridge-e2e-gui" ./cmd/inkbridge-e2e-gui
  tmp=$(mktemp -d)
  mkdir -p "$tmp/kindle/documents" "$tmp/state"
  snapshot="$tmp/snapshot.json"
  gui_args=("$OUT/inkbridge-e2e-gui" -local-only -root "$tmp/kindle"
    -state-dir "$tmp/state" -e2e-state "$snapshot")
  if command -v xvfb-run >/dev/null 2>&1; then
    xvfb-run -a -s '-screen 0 1280x800x24' "${gui_args[@]}" >"$OUT/gui.log" 2>&1 &
  elif [ -n "${DISPLAY:-}" ]; then
    "${gui_args[@]}" >"$OUT/gui.log" 2>&1 &
  else
    echo "no display/xvfb; skipping GUI observer" | tee -a "$OUT/gui.log"
    exit 0
  fi
  pid=$!
  # The observer writes one snapshot synchronously from attach(), before the
  # window is shown. Require a second, post-show update so a window/GL failure
  # cannot pass the lane.
  if ! python3 - "$snapshot" "$pid" <<'PY'
import json, os, sys, time
path = sys.argv[1]
pid = int(sys.argv[2])
deadline = time.time() + 25
first = None
while time.time() < deadline:
    try:
        os.kill(pid, 0)
    except OSError:
        raise SystemExit("GUI observer exited before producing a post-start snapshot")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        time.sleep(0.2)
        continue
    updated = doc.get("updated")
    if not updated:
        time.sleep(0.2)
        continue
    if first is None:
        first = updated
    elif updated != first:
        sys.exit(0)
    time.sleep(0.2)
raise SystemExit("GUI observer produced no post-start snapshot")
PY
  then
    echo "GUI observer produced no post-start snapshot" >&2
    cat "$OUT/gui.log" >&2 || true
    exit 1
  fi
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "GUI observer exited before validation" >&2
    cat "$OUT/gui.log" >&2 || true
    exit 1
  fi
  # Freeze the writer before validation/copy: a later 250ms tick must not
  # replace the file that passed validation.
  stop_gui
  sleep 0.2
  # Validate before copying so a forbidden field never reaches the artifact.
  python3 - "$snapshot" <<'PY'
import json, re, sys
doc = json.load(open(sys.argv[1], encoding="utf-8"))
allowed = {
    "version", "phase", "busy", "login_active", "detail_open", "detail_tab",
    "selected_book_fingerprint",
    "guide_active", "dialog_open", "window", "widgets",
    "updated",
}
extra = sorted(set(doc) - allowed)
if extra:
    raise SystemExit("snapshot has unexpected fields: %s" % ", ".join(extra))
if doc.get("phase") not in ("catalog", "guide", "detail", "dialog", "login"):
    raise SystemExit("invalid GUI snapshot phase: %r" % (doc.get("phase"),))
widgets = doc.get("widgets") or {}
if not isinstance(widgets, dict):
    raise SystemExit("invalid GUI snapshot: widgets is not an object")
if not widgets:
    raise SystemExit("invalid GUI snapshot: no widgets")
window = doc.get("window") or {}
if not isinstance(window, dict):
    raise SystemExit("invalid GUI snapshot: window is not an object")
if int(window.get("width") or 0) <= 0 or int(window.get("height") or 0) <= 0:
    raise SystemExit("invalid GUI snapshot: no window bounds")
window_extra = sorted(set(window) - {"width", "height", "scale"})
if window_extra:
    raise SystemExit("GUI snapshot window has unexpected fields: %s" % ", ".join(window_extra))
bounds_keys = {"found", "visible", "x", "y", "width", "height"}
for widget_name, bounds in widgets.items():
    if not isinstance(bounds, dict):
        raise SystemExit("invalid GUI snapshot: widget %r is not an object" % widget_name)
    extra_bounds = sorted(set(bounds) - bounds_keys)
    if extra_bounds:
        raise SystemExit("GUI snapshot widget %r has unexpected fields: %s" % (
            widget_name, ", ".join(extra_bounds)))
forbidden = {"title", "author", "note", "ledger", "token", "cookie", "credential", "path", "account"}
blocked = re.compile(r"(?:^|_)(%s)(?:$|_)" % "|".join(sorted(forbidden)))
def walk(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if blocked.search(key.lower()):
                raise SystemExit("snapshot exposed forbidden field: %s" % key)
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(doc)
print("snapshot ok: phase=%s widgets=%d" % (doc["phase"], len(widgets)))
PY
  cp "$snapshot" "$OUT/snapshot.json"
fi

echo "product test API observations: $OUT"
