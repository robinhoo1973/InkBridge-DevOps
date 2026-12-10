#!/usr/bin/env bash
# Guest-side macOS smoke suite. Prints E2E_STEP lines and continues after failures.
set -u

APP_BIN=${APP_BIN:?}
INSTALL_ARCHIVE=${INSTALL_ARCHIVE:-}
KINDLE_ROOT=${KINDLE_ROOT:-/Volumes/Kindle}
ONLINE=${ONLINE:-false}
WEREAD_CONFIG_DIR=${WEREAD_CONFIG_DIR:-}
STATE=${STATE_DIR:-/tmp/ib-e2e-state}
APP=/tmp/ib-e2e/InkBridgeTest.app
LOG=/tmp/ib-e2e-app.log
fail=0
app_pattern="$APP/Contents/MacOS/inkbridge"

emit() { printf 'E2E_STEP %s %s %s\n' "$1" "$2" "${3:-}"; }

run_case() {
  local name=$1
  shift
  "$@"
  case $? in
    0) emit "$name" PASS ;;
    2) emit "$name" SKIP "not applicable" ;;
    *) emit "$name" FAIL "see $LOG"; fail=1 ;;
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

start_app() {
  local with_session=$1
  pkill -f "$app_pattern" >/dev/null 2>&1 || true
  rm -rf "$STATE"
  if [ "$with_session" = "true" ]; then
    launchctl setenv WEREAD_CONFIG_DIR "$WEREAD_CONFIG_DIR" >/dev/null 2>&1 || true
    open -n --stdout "$LOG" --stderr "$LOG" "$APP" --args -state-dir "$STATE"
  else
    launchctl unsetenv WEREAD_CONFIG_DIR >/dev/null 2>&1 || true
    open -n --stdout "$LOG" --stderr "$LOG" "$APP" --args -local-only -state-dir "$STATE"
  fi
  for _ in $(seq 1 40); do
    pgrep -f "$app_pattern" >/dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}

stop_app() {
  pkill -f "$app_pattern" >/dev/null 2>&1 || true
}

no_panic() {
  ! grep -Eiq 'panic|fatal error|SIGSEGV' "$LOG" 2>/dev/null
}

case_install() {
  rm -rf /tmp/ib-install /tmp/ib-bin /tmp/ib-home
  mkdir -p /tmp/ib-home
  INKBRIDGE_ARCHIVE="$INSTALL_ARCHIVE" \
    INKBRIDGE_HOME=/tmp/ib-install \
    INKBRIDGE_BIN=/tmp/ib-bin \
    HOME=/tmp/ib-home \
    sh /tmp/ib-e2e/install.sh >/tmp/ib-e2e-install.log 2>&1 || return 1
  test -x /tmp/ib-install/inkbridge
}

case_launch() {
  create_bundle
  start_app false && no_panic
}

case_kindle() {
  [ "${KINDLE:-true}" = "true" ] || return 2
  test -d "$KINDLE_ROOT/documents" || return 1
  test -f "$KINDLE_ROOT/documents/My Clippings.txt" || return 1
  test -f "$KINDLE_ROOT/documents/测试书_B012345678.azw3" || return 1
  test -d "$KINDLE_ROOT/documents/测试书_B012345678.sdr" || return 1
  test -f "$KINDLE_ROOT/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f"
}

case_restart() {
  stop_app
  start_app false
}

case_session() {
  [ "$ONLINE" = "true" ] || return 2
  create_bundle
  start_app true
  sleep 10
  pgrep -f "$app_pattern" >/dev/null 2>&1 && no_panic
}

cleanup() {
  stop_app
  launchctl unsetenv WEREAD_CONFIG_DIR >/dev/null 2>&1 || true
}
trap cleanup EXIT

run_case install case_install
run_case launch case_launch
run_case kindle case_kindle
run_case restart case_restart
run_case session case_session

exit "$fail"
