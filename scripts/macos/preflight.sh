#!/usr/bin/env bash
# Preflight for the GitHub-hosted macOS runner.
#
# The macOS E2E suite needs a real Aqua session: the product is a Fyne GUI,
# and every case is evidenced by a `screencapture` screenshot. GitHub-hosted
# macOS images pre-approve screen capture for the runner and provide an
# auto-login console session, so the checks below should pass on a stock
# `macos-15-intel` image. If a future image drops the GUI session or the
# screen-capture approval, fail here (fail-closed) instead of producing a
# report with unusable evidence.
set -euo pipefail

EVIDENCE_DIR=${EVIDENCE_DIR:-${RUNNER_TEMP:-/tmp}/preflight}
mkdir -p "$EVIDENCE_DIR"
REPORT="$EVIDENCE_DIR/preflight.txt"
: >"$REPORT"

log() {
  printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" | tee -a "$REPORT"
}

fail() {
  log "PREFLIGHT FAIL: $*"
  exit 1
}

log "host=$(uname -s) arch=$(uname -m)"
[ "$(uname -s)" = Darwin ] || fail "not running on macOS"

sw_vers | tee -a "$REPORT"
xcode-select -p | tee -a "$REPORT"
cc --version | head -1 | tee -a "$REPORT"
python3 --version | tee -a "$REPORT"
command -v hdiutil >/dev/null || fail "hdiutil missing"
command -v screencapture >/dev/null || fail "screencapture missing"
command -v sips >/dev/null || fail "sips missing"

# --- GUI session -----------------------------------------------------------
console_user=$(stat -f '%Su' /dev/console)
manager=$(launchctl managername 2>/dev/null || true)
log "console_user=$console_user current_user=$(id -un) launchd_manager=$manager"
[ "$console_user" = "$(id -un)" ] || fail "runner is not the console user (got $console_user)"
[ "$manager" = Aqua ] || fail "runner is not in an Aqua session (got $manager)"
pgrep -x WindowServer >/dev/null || fail "WindowServer is not running"
pgrep -x Dock >/dev/null || fail "Dock is not running (no logged-in desktop)"
log "GUI session available"

# --- Screen capture --------------------------------------------------------
desktop="$EVIDENCE_DIR/desktop.png"
rm -f "$desktop"
screencapture -x "$desktop" >"$EVIDENCE_DIR/screencapture.err" 2>&1 || {
  cat "$EVIDENCE_DIR/screencapture.err" | tee -a "$REPORT"
  fail "screencapture failed; the runner image does not grant screen capture"
}
[ -s "$desktop" ] || fail "screencapture produced an empty file"
width=$(sips -g pixelWidth "$desktop" 2>/dev/null | awk '/pixelWidth/ {print $2}')
height=$(sips -g pixelHeight "$desktop" 2>/dev/null | awk '/pixelHeight/ {print $2}')
log "desktop screenshot: ${width:-?}x${height:-?} bytes=$(wc -c <"$desktop" | tr -d ' ')"
[ -n "${width:-}" ] && [ "$width" -gt 0 ] || fail "desktop screenshot has no pixels"

# A second capture with a known window on screen proves the image is not a
# stale wallpaper-only frame (a known macOS 26 capture bug).
open -a TextEdit >/dev/null 2>&1 || fail "could not launch TextEdit in the GUI session"
for _ in $(seq 1 20); do
  pgrep -x TextEdit >/dev/null && break
  sleep 1
done
pgrep -x TextEdit >/dev/null || fail "TextEdit did not start"
osascript -e 'tell application "TextEdit" to activate' >/dev/null 2>&1 || true
sleep 2
gui="$EVIDENCE_DIR/gui.png"
screencapture -x "$gui" >/dev/null 2>&1 || fail "second screencapture failed"
desktop_md5=$(md5 -q "$desktop")
gui_md5=$(md5 -q "$gui")
log "desktop_md5=$desktop_md5 gui_md5=$gui_md5"
[ "$desktop_md5" != "$gui_md5" ] || fail "screencapture returned identical frames; GUI capture is not working"
osascript -e 'tell application "TextEdit" to quit' >/dev/null 2>&1 || true

log "PREFLIGHT PASS"
