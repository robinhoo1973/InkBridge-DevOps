#!/usr/bin/env bash
# Exercise InkBridge's non-shipped e2e APIs and adjudicate via the shared report.
set -euo pipefail
pid=""
tmp=""

# Interpreter names differ across images (Ubuntu has python3, some Windows
# setups only python). Prefer the native name per OS and probe it, so a
# Microsoft Store `python3` stub that exists on PATH cannot abort the run.
PYTHON=${PYTHON:-}
if [ -z "$PYTHON" ]; then
  candidates="python3 python"
  case "${OSTYPE:-}" in
    msys*|cygwin*|win32*) candidates="python python3" ;;
  esac
  for candidate in $candidates; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys' >/dev/null 2>&1; then
      PYTHON=$candidate
      break
    fi
  done
fi
[ -n "$PYTHON" ] || { echo "python3/python not found" >&2; exit 1; }
export PYTHON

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
# Render the HTML report from whatever evidence survived, including after a
# failed build or scenario. A run must never end without a report artifact;
# the report verdict and the gate decide success, not the absence of HTML.
render_report() {
  local rc=$1
  [ -n "${REPORT:-}" ] || return "$rc"
  mkdir -p "$REPORT/logs" 2>/dev/null || true
  if [ -n "${OUT:-}" ]; then
    [ -f "$OUT/service.log" ] && cp "$OUT/service.log" "$REPORT/logs/service.log" 2>/dev/null || true
    [ -f "$OUT/gui.log" ] && cp "$OUT/gui.log" "$REPORT/logs/gui.log" 2>/dev/null || true
    [ -f "$OUT/snapshot.json" ] && cp "$OUT/snapshot.json" "$REPORT/snapshot.json" 2>/dev/null || true
  fi
  # The workflow uploads product-api/ (not only product-api/report), so both
  # the report copies and the top-level logs must be redacted before upload.
  "$ROOT/scripts/e2e/redact.sh" "$REPORT" || true
  if [ -n "${OUT:-}" ]; then
    for log in "$OUT/service.log" "$OUT/gui.log" "$OUT/upload.log"; do
      [ -f "$log" ] || continue
      "$ROOT/scripts/e2e/redact.sh" "$log" || true
    done
  fi
  if ! "$PYTHON" - "${OUT:-}" "$REPORT" "${gui_status:-}" "${gui_detail:-}" "$rc" <<'PY'
import datetime
import json
import os
import sys

out, report, gui_status, gui_detail, rc = sys.argv[1:6]
try:
    rc = int(rc)
except ValueError:
    rc = 1
stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
rows = []


def add(name, status, detail):
    detail = str(detail or "").replace("\t", " ").replace("\n", " ")
    rows.append((stamp, name, status, detail))


if out and os.path.isdir(out):
    for name in sorted(os.listdir(out)):
        if not name.endswith(".json"):
            continue
        stem = name[:-5]
        if stem in ("results", "snapshot", "upload"):
            continue
        try:
            with open(os.path.join(out, name), encoding="utf-8") as f:
                doc = json.load(f)
            res = (doc.get("results") or [{}])[0]
        except (OSError, ValueError, IndexError, TypeError):
            add(stem, "ERROR", "unreadable harness output")
            continue
        add(stem, res.get("status") or "ERROR", res.get("actual") or res.get("reason") or "")
    upload_path = os.path.join(out, "upload.json")
    if os.path.isfile(upload_path):
        try:
            with open(upload_path, encoding="utf-8") as f:
                upload = json.load(f)["results"][0]
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            upload = {}
        status = upload.get("status") or "BLOCKED"
        reason = upload.get("reason") or "upload unavailable"
        with open(os.path.join(report, "observations.txt"), "w", encoding="utf-8") as f:
            f.write("upload: %s - %s\n" % (status, reason))
        # Cloud delivery has no injectable seam: record it as N/A so the report
        # never omits it and never presents it as PASS. Any other status is a
        # lane regression and must fail closed.
        if status == "BLOCKED":
            add("upload", "SKIP", "N/A: " + reason)
        else:
            add("upload", "ERROR", "upload scenario must remain BLOCKED; got %s" % status)

if os.environ.get("E2E_GUI", "auto") != "false":
    add("gui-snapshot", gui_status or "ERROR", gui_detail or "GUI observer did not complete")
else:
    add("gui-snapshot", "SKIP", "GUI observer disabled")

with open(os.path.join(report, "cases.tsv"), "w", encoding="utf-8") as f:
    for row in rows:
        f.write("\t".join(row) + "\n")
with open(os.path.join(report, "phases.tsv"), "w", encoding="utf-8") as f:
    f.write("%s\ttests\tSTART\t\n" % stamp)
    bad = rc != 0 or any(status in ("FAIL", "ERROR") for _, _, status, _ in rows)
    f.write("%s\ttests\t%s\t%s\n" % (stamp, "FAIL" if bad else "PASS", "product-api scenarios"))
with open(os.path.join(report, "suite.txt"), "w", encoding="utf-8") as f:
    f.write("product-api\n")
PY
  then
    rc=1
  fi
  product_ref=${PRODUCT_REF:-}
  if [ -z "$product_ref" ] && [ -n "${PRODUCT:-}" ]; then
    product_ref=$(git -C "$PRODUCT" rev-parse HEAD 2>/dev/null || true)
  fi
  "$PYTHON" "$ROOT/scripts/e2e/report.py" --dir "$REPORT" --os product-api \
    --product-ref "$product_ref" --provenance test-build || rc=1
  "$PYTHON" "$ROOT/scripts/e2e/package_report.py" --dir "$REPORT" || rc=1
  "$ROOT/scripts/e2e/gate.sh" --allow-test-build "$REPORT" || rc=1
  return "$rc"
}

cleanup() {
  local rc=$?
  trap - EXIT
  stop_gui
  if [ -n "$tmp" ]; then
    rm -rf "$tmp"
    tmp=""
  fi
  render_report "$rc" || rc=1
  exit "$rc"
}
trap cleanup EXIT
# A job timeout/cancel sends SIGTERM; convert it into a normal exit so the
# EXIT trap can still render the HTML report.
trap 'exit 143' SIGTERM
trap 'exit 130' SIGINT
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PRODUCT=${PRODUCT_REPO:-$ROOT/product}
OUT=${1:-$ROOT/report/product-api}
mkdir -p "$OUT"
# Resolve before cd so a relative argument keeps its original meaning.
OUT=$(cd "$OUT" && pwd)
REPORT="$OUT/report"
rm -rf "$REPORT"
mkdir -p "$REPORT/logs"
[ -d "$PRODUCT/go" ] || { echo "product checkout missing: $PRODUCT" >&2; exit 1; }
command -v go >/dev/null 2>&1 || { echo "go not found" >&2; exit 1; }
cd "$PRODUCT/go"

echo "building service harness"
go build -tags e2e -o "$OUT/inkbridge-e2e" ./cmd/inkbridge-e2e
: >"$OUT/service.log"

# `grep -v` exits 1 when every listed scenario is upload, and Windows output
# can carry CRLF; neither may abort the lane before evidence is collected.
scenarios=$("$OUT/inkbridge-e2e" --list | tr -d '\r' | grep -vx upload || true)
[ -n "$scenarios" ] || { echo "harness listed no executable scenarios" >&2; exit 1; }
for scenario in $scenarios; do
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
cat "$upload_log" >>"$OUT/service.log"

gui_status="SKIP"
gui_detail="GUI observer disabled"
if [ "${E2E_GUI:-auto}" != "false" ]; then
  # Until the observer passes every check, a failed GUI run must surface as an
  # ERROR/FAIL case in the report instead of looking like a disabled observer.
  gui_status="ERROR"
  gui_detail="GUI observer did not complete"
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
    echo "no display/xvfb; GUI observer cannot run" | tee -a "$OUT/gui.log"
    gui_status="BLOCKED"
    gui_detail="no display/xvfb; GUI observer is required when E2E_GUI is not false"
    gui_args=()
  fi
  if [ "${#gui_args[@]}" -gt 0 ]; then
    pid=$!
    # The observer writes one snapshot synchronously from attach(), before the
    # window is shown. Require a second, post-show update so a window/GL failure
    # cannot pass the lane.
    if ! "$PYTHON" - "$snapshot" "$pid" <<'PY'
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
    if not updated or doc.get("shown") is not True:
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
      gui_status="FAIL"
      gui_detail="GUI observer produced no post-start snapshot"
      echo "GUI observer produced no post-start snapshot" >&2
      cat "$OUT/gui.log" >&2 || true
      exit 1
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
      gui_status="FAIL"
      gui_detail="GUI observer exited before validation"
      echo "GUI observer exited before validation" >&2
      cat "$OUT/gui.log" >&2 || true
      exit 1
    fi
    # A snapshot alone proves the event loop advanced; it does not prove a
    # window exists. Require the writer PID to descend from this run and an
    # OS-visible X11 window with the exact [e2e] suffix before accepting it.
    if ! "$PYTHON" - "$snapshot" "$pid" <<'PY'
import json, os, subprocess, sys, time

snap_path, wrapper = sys.argv[1], int(sys.argv[2])
deadline = time.time() + 15
last = "snapshot not ready"
while time.time() < deadline:
    try:
        with open(snap_path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        time.sleep(0.2)
        continue
    pid = doc.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        last = "invalid pid"
        time.sleep(0.2)
        continue
    walk = pid
    owned = False
    for _ in range(16):
        if walk == wrapper:
            owned = True
            break
        if walk <= 1:
            break
        try:
            with open("/proc/%d/status" % walk, encoding="utf-8") as f:
                ppid = next((int(line.split()[1]) for line in f
                             if line.startswith("PPid:")), 0)
        except (OSError, ValueError):
            break
        if ppid == walk:
            break
        walk = ppid
    if not owned:
        last = "snapshot pid %d is not a child of the launcher" % pid
        time.sleep(0.2)
        continue
    if doc.get("shown") is not True:
        last = "shown is not true"
        time.sleep(0.2)
        continue
    if not isinstance(doc.get("seq"), int) or doc["seq"] < 2:
        last = "seq did not advance"
        time.sleep(0.2)
        continue
    env = os.environ.copy()
    try:
        with open("/proc/%d/environ" % pid, "rb") as f:
            for item in f.read().split(b"\0"):
                key, sep, value = item.partition(b"=")
                if sep and key.decode("utf-8", "replace") in ("DISPLAY", "XAUTHORITY"):
                    env[key.decode()] = value.decode("utf-8", "replace")
    except OSError:
        pass
    try:
        ids = subprocess.check_output(
            ["xdotool", "search", "--onlyvisible", "--pid", str(pid)],
            text=True, env=env).split()
    except Exception as exc:
        last = "xdotool search failed: %s" % exc
        time.sleep(0.2)
        continue
    titled = False
    for wid in ids:
        try:
            name = subprocess.check_output(
                ["xdotool", "getwindowname", wid], text=True, env=env).strip()
        except Exception:
            continue
        if name.endswith("[e2e]"):
            titled = True
            break
    if titled:
        sys.exit(0)
    last = "no visible window titled *[e2e] for pid %d" % pid
    time.sleep(0.2)
raise SystemExit(last)
PY
    then
      gui_status="FAIL"
      gui_detail="GUI observer produced no OS-visible window"
      echo "GUI observer produced no OS-visible window" >&2
      cat "$OUT/gui.log" >&2 || true
      exit 1
    fi
    # Freeze the writer before validation/copy: a later 250ms tick must not
    # replace the file that passed validation.
    stop_gui
    sleep 0.2
    # Validate before copying so a forbidden field never reaches the artifact.
    gui_status="FAIL"
    gui_detail="GUI snapshot validation failed"
    "$PYTHON" - "$snapshot" <<'PY'
import json, re, sys
doc = json.load(open(sys.argv[1], encoding="utf-8"))
allowed = {
    "version", "pid", "phase", "seq", "shown", "maximized", "minimized", "first_card_hovered", "catalog_count", "first_card_fingerprint", "busy", "jobs_busy", "login_active", "detail_open", "detail_tab",
    "selected_book_fingerprint", "guide_active", "dialog_open", "window",
    "widgets", "updated",
}
extra = sorted(set(doc) - allowed)
if extra:
    raise SystemExit("snapshot has unexpected fields: %s" % ", ".join(extra))
if not isinstance(doc.get("pid"), int) or doc["pid"] <= 0:
    raise SystemExit("invalid GUI snapshot pid: %r" % (doc.get("pid"),))
if doc.get("phase") not in ("catalog", "guide", "detail", "dialog", "login"):
    raise SystemExit("invalid GUI snapshot phase: %r" % (doc.get("phase"),))
widgets = doc.get("widgets") or {}
if not isinstance(widgets, dict) or not widgets:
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
    gui_status="PASS"
    gui_detail=$("$PYTHON" - "$snapshot" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
print("phase=%s widgets=%d" % (d.get("phase", "?"), len(d.get("widgets") or {})))
PY
)
  fi
fi

echo "product test API observations: $OUT"
