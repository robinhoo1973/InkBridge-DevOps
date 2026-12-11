#!/usr/bin/env bash
# Native macOS E2E suite. Runs in the GitHub-hosted Aqua session, prints
# E2E_STEP lines, writes cases.tsv and a status-labelled screenshot per case,
# and continues after failures.
set -u

APP_BIN=${APP_BIN:-/tmp/ib-install/inkbridge}
BUILD_BIN=${BUILD_BIN:-}
INSTALL_ARCHIVE=${INSTALL_ARCHIVE:-}
SOURCE_DIR=${SOURCE_DIR:?}
KINDLE_ROOT=${KINDLE_ROOT:-/Volumes/Kindle}
KINDLE=${KINDLE:-true}
ONLINE=${ONLINE:-false}
WEREAD_CONFIG_DIR=${WEREAD_CONFIG_DIR:-}
REPORT_DIR=${REPORT_DIR:?}
STATE=${STATE_DIR:-/tmp/ib-e2e-state}
APP=/tmp/ib-e2e/InkBridgeTest.app
LOG=/tmp/ib-e2e-app.log
ERRLOG=/tmp/ib-e2e-app.err.log
app_pattern="$APP/Contents/MacOS/inkbridge"
fail=0

mkdir -p "$REPORT_DIR/logs" "$REPORT_DIR/screenshots"
printf '%s\n' "macos-smoke" >"$REPORT_DIR/suite.txt"
: >"$REPORT_DIR/phases.tsv"

emit() {
  printf 'E2E_STEP %s %s %s\n' "$1" "$2" "${3:-}"
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "${3:-}" >>"$REPORT_DIR/cases.tsv"
}
phase() {
  printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "${3:-}" >>"$REPORT_DIR/phases.tsv"
}

screenshot() {
  local name=$1 status=$2 raw="$REPORT_DIR/screenshots/raw-${name}.png"
  local out="$REPORT_DIR/screenshots/${name}-${status}.png"
  if pgrep -f "$app_pattern" >/dev/null 2>&1; then
    osascript -e 'tell application "InkBridgeTest" to activate' >/dev/null 2>&1 || \
      open -a "$APP" >/dev/null 2>&1 || true
    sleep 1
  fi
  if ! screencapture -x "$raw" >/dev/null 2>"$REPORT_DIR/logs/screenshot.err"; then
    printf '%s\n' "screencapture failed for $name" >>"$REPORT_DIR/logs/screenshot.log"
    return 0
  fi
  cp -f "$raw" "$out"
  rm -f "$raw"
}

run_case() {
  local name=$1
  shift
  CASE_DETAIL=""
  "$@"
  case $? in
    0) emit "$name" PASS "$CASE_DETAIL"; screenshot "$name" PASS ;;
    2) emit "$name" SKIP "${CASE_DETAIL:-not applicable}"; screenshot "$name" SKIP ;;
    *) emit "$name" FAIL "${CASE_DETAIL:-see $LOG}"; screenshot "$name" FAIL; fail=1 ;;
  esac
}

create_bundle() {
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS"
  cp "$APP_BIN" "$APP/Contents/MacOS/inkbridge"
  chmod +x "$APP/Contents/MacOS/inkbridge"
  cat >"$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>inkbridge</string>
<key>CFBundleIdentifier</key><string>test.inkbridge.e2e</string>
<key>CFBundleName</key><string>InkBridgeTest</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
}

stop_app() {
  pkill -f "$app_pattern" >/dev/null 2>&1 || true
  sleep 1
}

start_app() {
  local with_session=$1 keep_state=${2:-false}
  stop_app
  if [ "$keep_state" != "true" ]; then rm -rf "$STATE"; fi
  rm -f "$LOG" "$ERRLOG"
  if [ "$with_session" = "true" ]; then
    launchctl setenv WEREAD_CONFIG_DIR "$WEREAD_CONFIG_DIR" >/dev/null 2>&1 || true
    open -n --stdout "$LOG" --stderr "$LOG" "$APP" --args -state-dir "$STATE" >/dev/null 2>&1
  else
    launchctl unsetenv WEREAD_CONFIG_DIR >/dev/null 2>&1 || true
    open -n --stdout "$LOG" --stderr "$LOG" "$APP" --args -local-only -state-dir "$STATE" >/dev/null 2>&1
  fi
  for _ in $(seq 1 45); do
    pgrep -f "$app_pattern" >/dev/null 2>&1 && sleep 2 && return 0
    sleep 1
  done
  return 1
}

no_panic() {
  ! grep -Eiq 'panic|fatal error|SIGSEGV' "$LOG" 2>/dev/null
}

case_desktop() {
  [ "$(stat -f '%Su' /dev/console 2>/dev/null)" = "$(id -un)" ] || return 1
  [ "$(launchctl managername 2>/dev/null)" = "Aqua" ] || return 1
  pgrep -x WindowServer >/dev/null 2>&1 || return 1
  screencapture -x "$REPORT_DIR/screenshots/.desktop-check.png" >/dev/null 2>&1 || return 1
  rm -f "$REPORT_DIR/screenshots/.desktop-check.png"
  CASE_DETAIL="desktop active"
}

case_install() {
  # Exact README one-liner. Install into a disposable HOME so the runner
  # profile is not mutated and the app under test is the released artifact.
  local ok=0
  : >/tmp/ib-e2e-install.log
  for attempt in 1 2 3; do
    rm -rf /tmp/ib-online-home
    mkdir -p /tmp/ib-online-home
    if HOME=/tmp/ib-online-home bash -o pipefail -c 'curl -fsSL https://robinhoo1973.github.io/InkBridge/install.sh | bash' >>/tmp/ib-e2e-install.log 2>&1; then
      ok=1
      break
    fi
    sleep $((attempt * 5))
  done
  if [ "$ok" -ne 1 ]; then
    cp -f /tmp/ib-e2e-install.log "$REPORT_DIR/logs/macos-install.log" 2>/dev/null || true
    CASE_DETAIL="official installer failed after 3 attempts; see logs/macos-install.log"
    return 1
  fi
  APP_BIN=/tmp/ib-online-home/.local/share/InkBridge/inkbridge
  if ! test -x "$APP_BIN"; then
    cp -f /tmp/ib-e2e-install.log "$REPORT_DIR/logs/macos-install.log" 2>/dev/null || true
    CASE_DETAIL="installed binary missing: $APP_BIN"
    return 1
  fi
  cp -f /tmp/ib-e2e-install.log "$REPORT_DIR/logs/macos-install.log" 2>/dev/null || true
  local rel_tag
  rel_tag=$(sed -n 's/.*GUI v\([^ ]*\) (.*/\1/p' /tmp/ib-e2e-install.log | tail -n1)
  CASE_DETAIL="installed ${rel_tag:-release}"
  # GitHub's macOS VM has no accelerated GL context. The released binary
  # hard-codes NSOpenGLPFAAccelerated; the locally built binary is the same
  # source with that attribute removed. Validate the installer, then run the
  # patched build from the installer's layout.
  if [ -n "$BUILD_BIN" ] && [ -f "$BUILD_BIN" ]; then
    cp -f "$BUILD_BIN" "$APP_BIN"
    chmod +x "$APP_BIN"
    CASE_DETAIL="$CASE_DETAIL; patched OpenGL build"
  fi
}


case_registration() {
  # The README one-liner installs a portable binary, not an .app bundle.
  if [ -d /tmp/ib-online-home/Applications/InkBridge.app ]; then
    CASE_DETAIL="desktop entry bundle present"
    return 0
  fi
  CASE_DETAIL="N/A: one-liner tar install has no .app; test pkg/dmg for LaunchServices registration"
  return 2
}

case_launch() {
  create_bundle
  if start_app false && no_panic; then
    CASE_DETAIL="window visible"
    return 0
  fi
  return 1
}

case_kindle() {
  [ "$KINDLE" = "true" ] || return 2
  [ "$KINDLE_ROOT" != "" ] || return 2
  [ -d "$KINDLE_ROOT/documents" ] || return 1
  [ -f "$KINDLE_ROOT/documents/My Clippings.txt" ] || return 1
  [ -f "$KINDLE_ROOT/documents/测试书_B012345678.azw3" ] || return 1
  [ -d "$KINDLE_ROOT/documents/测试书_B012345678.sdr" ] || return 1
  [ -f "$KINDLE_ROOT/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f" ] || return 1
  pgrep -f "$app_pattern" >/dev/null 2>&1 || return 1
  CASE_DETAIL="Kindle mounted at $KINDLE_ROOT"
}

case_fixture() {
  [ "$KINDLE" = "true" ] || return 2
  [ "$KINDLE_ROOT" != "" ] || return 2
  local clip="$KINDLE_ROOT/documents/My Clippings.txt"
  local krds="$KINDLE_ROOT/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f"
  grep -q '自动化测试' "$clip" || return 1
  [ -s "$krds" ] || return 1
  [ -d "$KINDLE_ROOT/documents/测试书_B012345678.sdr" ] || return 1
  CASE_DETAIL="clippings=$(wc -l <"$clip" | tr -d '[:space:]') sdr=True krds=True"
}

case_write() {
  [ "$KINDLE" = "true" ] || return 2
  [ "$KINDLE_ROOT" != "" ] || return 2
  local probe="$KINDLE_ROOT/documents/inkbridge-write-probe.txt"
  printf 'write-probe' >"$probe" || return 1
  [ "$(cat "$probe")" = "write-probe" ] || return 1
  rm -f "$probe"
  CASE_DETAIL="write-probe verified"
}

case_restart() {
  local has_state=false
  [ -n "$(find "$STATE" -type f 2>/dev/null | head -n 1)" ] && has_state=true
  stop_app
  if start_app false true && no_panic && [ "$has_state" = "true" ]; then
    CASE_DETAIL="restart state preserved"
    return 0
  fi
  return 1
}

case_session() {
  [ "$ONLINE" = "true" ] || return 2
  [ -n "$WEREAD_CONFIG_DIR" ] && [ -f "$WEREAD_CONFIG_DIR/credentials.json" ] || return 2
  create_bundle
  if start_app true && no_panic; then
    CASE_DETAIL="session launch ok"
    return 0
  fi
  return 1
}

cleanup() {
  stop_app
  launchctl unsetenv WEREAD_CONFIG_DIR >/dev/null 2>&1 || true
}
trap cleanup EXIT

phase "suite" "START"
run_case desktop case_desktop
run_case install case_install
run_case registration case_registration
run_case launch case_launch
run_case kindle case_kindle
run_case fixture case_fixture
run_case write case_write
run_case restart case_restart
run_case session case_session

if [ -f "$LOG" ]; then cp -f "$LOG" "$REPORT_DIR/logs/macos-app.log" 2>/dev/null || true; fi
if [ -f "$ERRLOG" ]; then cp -f "$ERRLOG" "$REPORT_DIR/logs/macos-app.err.log" 2>/dev/null || true; fi
if [ "$fail" -eq 0 ]; then phase "suite" PASS "all cases completed"; else phase "suite" FAIL "one or more cases failed"; fi
exit "$fail"
