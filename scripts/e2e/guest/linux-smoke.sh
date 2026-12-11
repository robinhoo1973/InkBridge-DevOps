#!/usr/bin/env bash
# Guest-side smoke suite. Prints E2E_STEP lines and never stops at the first failure.
set -u

APP_BIN=${APP_BIN:?}
INSTALL_ARCHIVE=${INSTALL_ARCHIVE:-}
KINDLE_ROOT=${KINDLE_ROOT:-/media/runner/Kindle}
ONLINE=${ONLINE:-false}
WEREAD_CONFIG_DIR=${WEREAD_CONFIG_DIR:-}
STATE=${STATE_DIR:-/tmp/ib-e2e-state}
LOG=/tmp/ib-e2e-app.log
DISPLAY_NUM=${DISPLAY_NUM:-:0}
export DISPLAY=$DISPLAY_NUM
fail=0
app_pid=""

emit() { printf 'E2E_STEP %s %s %s\n' "$1" "$2" "${3:-}"; }

cleanup() {
  [ -n "$app_pid" ] && kill "$app_pid" 2>/dev/null || true
}
trap cleanup EXIT

CASE_DETAIL=""

run_case() {
  local name=$1
  shift
  CASE_DETAIL=""
  "$@"
  case $? in
    0) emit "$name" PASS "$CASE_DETAIL" ;;
    2) emit "$name" SKIP "${CASE_DETAIL:-not applicable}" ;;
    *) emit "$name" FAIL "${CASE_DETAIL:-see $LOG}"; fail=1 ;;
  esac
}

ensure_display() {
  for _ in $(seq 1 120); do
    if xdpyinfo -display "$DISPLAY_NUM" >/dev/null 2>&1; then
      for _ in $(seq 1 120); do
        xhost +local: >/dev/null 2>&1 && return 0
        sleep 1
      done
      return 1
    fi
    sleep 1
  done
  return 1
}

wait_window() {
  for _ in $(seq 1 40); do
    if xdotool search --onlyvisible --name 'Kindle' >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

app_alive() {
  [ -n "$app_pid" ] && kill -0 "$app_pid" 2>/dev/null
}

no_panic() {
  ! grep -Eiq 'panic|fatal error|SIGSEGV' "$LOG" 2>/dev/null
}

start_app() {
  local args=(-state-dir "$STATE")
  "$APP_BIN" "${args[@]}" "$@" >"$LOG" 2>&1 &
  app_pid=$!
  wait_window && app_alive && no_panic
}

stop_app() {
  [ -n "$app_pid" ] && kill "$app_pid" 2>/dev/null || true
  wait "$app_pid" 2>/dev/null || true
  app_pid=""
}

case_install() {
  # Exact README one-liner; install into a disposable HOME.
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
  [ "$ok" -eq 1 ] || return 1
  APP_BIN=/tmp/ib-online-home/.local/share/InkBridge/inkbridge
  test -x "$APP_BIN" || return 1
  local tag
  tag=$(sed -n 's/.*GUI v\([^ ]*\) (.*/\1/p' /tmp/ib-e2e-install.log | tail -n1)
  CASE_DETAIL="installed ${tag:-release}"
}


case_registration() {
  local desktop=/tmp/ib-online-home/.local/share/applications/inkbridge.desktop
  if [ ! -f "$desktop" ]; then
    find /tmp/ib-online-home -maxdepth 6 -type f -name '*.desktop' -print 2>/dev/null
    return 1
  fi
  grep -q "Exec=\"$APP_BIN\"" "$desktop" || { cat "$desktop"; return 1; }
  CASE_DETAIL="desktop entry Exec=$APP_BIN"
}

case_launch() {
  ensure_display || return 1
  if start_app -local-only; then
    CASE_DETAIL="window visible"
    return 0
  fi
  return 1
}

case_kindle() {
  [ "${KINDLE:-true}" = "true" ] || return 2
  lsblk -J -o NAME,LABEL,MOUNTPOINT | grep -q '"Kindle"' || return 1
  for _ in $(seq 1 60); do
    [ -d "$KINDLE_ROOT/documents" ] && break
    sleep 1
  done
  test -d "$KINDLE_ROOT/documents" || return 1
  test -f "$KINDLE_ROOT/documents/My Clippings.txt" || return 1
  test -f "$KINDLE_ROOT/documents/测试书_B012345678.azw3" || return 1
  test -d "$KINDLE_ROOT/documents/测试书_B012345678.sdr" || return 1
  test -f "$KINDLE_ROOT/documents/测试书_B012345678.sdr/测试书_B012345678.azw3f" || return 1
  CASE_DETAIL="Kindle mounted at $KINDLE_ROOT"
}

case_restart() {
  stop_app
  local has_state=false
  [ -n "$(find "$STATE" -type f 2>/dev/null | head -n 1)" ] && has_state=true
  if start_app -local-only && [ "$has_state" = "true" ]; then
    CASE_DETAIL="restart state preserved"
    return 0
  fi
  return 1
}

case_session() {
  if [ "$ONLINE" != "true" ]; then
    return 2
  fi
  ensure_display || return 1
  stop_app
  WEREAD_CONFIG_DIR="$WEREAD_CONFIG_DIR" start_app
  sleep 8
  if app_alive && no_panic; then
    CASE_DETAIL="session launch ok"
    return 0
  fi
  return 1
}

run_case install case_install
run_case registration case_registration
run_case launch case_launch
run_case kindle case_kindle
run_case restart case_restart
run_case session case_session

exit "$fail"
