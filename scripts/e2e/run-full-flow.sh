#!/usr/bin/env bash
# Build InkBridge, copy it into the guest, and run the full-flow suite.
#
# Suite contract: a guest script prints lines
#   E2E_STEP <name> <PASS|FAIL|SKIP> <detail>
# and exits non-zero if any required case failed.
set -uo pipefail

OS_FAMILY=${1:?usage: run-full-flow.sh <linux|windows|macos>}
export OS_FAMILY
source "$(dirname "$0")/../qemu/lib.sh"
set +e
rm -rf "$REPORT_DIR/logs" "$REPORT_DIR/screenshots"
rm -f "$REPORT_DIR/cases.tsv" "$REPORT_DIR/phases.tsv" \
  "$REPORT_DIR/assertions.json" "$REPORT_DIR/release-tag"
ensure_dirs
[ -n "${INKBRIDGE_TAG:-}" ] && printf '%s\n' "$INKBRIDGE_TAG" >"$REPORT_DIR/release-tag"
phase tests START

PRODUCT=${PRODUCT_REPO:-$ROOT/product}
WORK=$(os_work_dir)
BUNDLE="$WORK/bundle"
mkdir -p "$BUNDLE"

if [ ! -f "$(vm_env_file)" ]; then
  phase tests FAIL "VM is not booted"
  exit 1
fi
. "$(vm_env_file)"

if [ ! -d "$PRODUCT/go" ]; then
  phase tests FAIL "product checkout missing: $PRODUCT"
  exit 1
fi

build_product() {
  log "building product for $OS_FAMILY"
  case "$OS_FAMILY" in
    linux)
      (cd "$PRODUCT/go" && go build -trimpath -o inkbridge ./cmd/inkbridge)
      ;;
    windows)
      (cd "$PRODUCT/go" && CGO_ENABLED=1 GOOS=windows GOARCH=amd64 \
        CC=${CC_WINDOWS:-x86_64-w64-mingw32-gcc} \
        go build -trimpath -ldflags "-H=windowsgui" -o inkbridge.exe ./cmd/inkbridge)
      ;;
    macos)
      (cd "$PRODUCT/go" && go build -trimpath -o inkbridge ./cmd/inkbridge)
      ;;
  esac
}

if ! build_product; then
  phase build FAIL "go build failed"
  phase tests FAIL "product build failed"
  exit 1
fi
phase build PASS

# A local install archive so the installer path is exercised too.
case "$OS_FAMILY" in
  linux)
    printf '%s' '{"version":"0.1.0","build":0,"tag":"e2e","source":"go"}' >"$PRODUCT/go/build-info.json"
    tar -czf "$WORK/inkbridge_local_linux_amd64_go.tar.gz" -C "$PRODUCT/go" inkbridge build-info.json
    ;;
  windows)
    printf '%s' '{"version":"0.1.0","build":0,"tag":"e2e","source":"go"}' >"$PRODUCT/go/build-info.json"
    (cd "$PRODUCT/go" && zip -q "$WORK/inkbridge_local_windows_amd64_go.zip" inkbridge.exe build-info.json)
    ;;
  macos)
    printf '%s' '{"version":"0.1.0","build":0,"tag":"e2e","source":"go"}' >"$PRODUCT/go/build-info.json"
    tar -czf "$WORK/inkbridge_local_macos.tar.gz" -C "$PRODUCT/go" inkbridge build-info.json
    ;;
esac

# Product-provided suite wins; smoke suite proves the VM/install/GUI path.
SUITE=""
for cand in \
  "$PRODUCT/tests/e2e/full-flow-$OS_FAMILY.sh" \
  "$PRODUCT/tests/e2e/full-flow-$OS_FAMILY.ps1"; do
  [ -f "$cand" ] && SUITE=$cand && break
done
if [ -z "$SUITE" ]; then
  case "$OS_FAMILY" in
    linux) SUITE="$ROOT/scripts/e2e/guest/linux-smoke.sh" ;;
    windows) SUITE="$ROOT/scripts/e2e/guest/windows-smoke.ps1" ;;
    macos) SUITE="$ROOT/scripts/e2e/guest/macos-smoke.sh" ;;
  esac
fi
[ -f "$SUITE" ] || { phase tests FAIL "suite not found"; exit 1; }
suite_id=$(basename "$SUITE")
suite_id=${suite_id%.sh}
suite_id=${suite_id%.ps1}
printf '%s\n' "$suite_id" >"$REPORT_DIR/suite.txt"
# A product-provided suite can ship its own assertion manifest. The suite runs
# inside the guest, so copy the manifest from the product checkout into the
# host report directory where report.py looks for it.
case "$SUITE" in
  "$PRODUCT"/tests/e2e/*)
    if [ -f "$PRODUCT/tests/e2e/assertions.json" ]; then
      cp "$PRODUCT/tests/e2e/assertions.json" "$REPORT_DIR/assertions.json"
    fi
    ;;
esac
cp "$SUITE" "$PRODUCT/$(basename "$SUITE")"

copy_bundle() {
  case "$OS_FAMILY" in
    linux|macos)
      tar --exclude=.git --exclude=dist -czf "$WORK/bundle.tgz" -C "$PRODUCT" . || return 1
      vm_ssh "rm -rf /tmp/ib-e2e && mkdir -p /tmp/ib-e2e" || return 1
      vm_scp "$WORK/bundle.tgz" "/tmp/ib-e2e/bundle.tgz" || return 1
      if [ "$OS_FAMILY" = linux ]; then
        vm_scp "$WORK/inkbridge_local_linux_amd64_go.tar.gz" "/tmp/ib-e2e/inkbridge.tar.gz" || return 1
      else
        vm_scp "$WORK/inkbridge_local_macos.tar.gz" "/tmp/ib-e2e/inkbridge.tar.gz" || return 1
      fi
      vm_ssh "tar xzf /tmp/ib-e2e/bundle.tgz -C /tmp/ib-e2e" || return 1
      if [ "${ONLINE:-false}" = "true" ]; then
        vm_ssh "rm -rf /tmp/ib-weread && mkdir -p /tmp/ib-weread && chmod 700 /tmp/ib-weread" || return 1
        vm_scp "$WEREAD_CONFIG_DIR/credentials.json" "/tmp/ib-weread/credentials.json" || return 1
        vm_ssh "chmod 600 /tmp/ib-weread/credentials.json" || return 1
      fi
      ;;
    windows)
      (cd "$PRODUCT" && zip -qr "$WORK/bundle.zip" . -x '.git/*' 'dist/*') || return 1
      vm_ssh "powershell -NoProfile -Command \"Remove-Item -Recurse -Force C:\\ib-e2e -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force C:\\ib-e2e | Out-Null\"" || return 1
      vm_scp "$WORK/bundle.zip" "C:/ib-e2e/bundle.zip" || return 1
      vm_scp "$WORK/inkbridge_local_windows_amd64_go.zip" "C:/ib-e2e/inkbridge.zip" || return 1
      vm_ssh "powershell -NoProfile -Command \"Expand-Archive -Force C:\\ib-e2e\\bundle.zip C:\\ib-e2e\"" || return 1
      if [ "${ONLINE:-false}" = "true" ]; then
        vm_ssh "powershell -NoProfile -Command \"Remove-Item -Recurse -Force C:\\ib-weread -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force C:\\ib-weread | Out-Null\"" || return 1
        vm_scp "$WEREAD_CONFIG_DIR/credentials.json" "C:/ib-weread/credentials.json" || return 1
      fi
      ;;
  esac
}

if ! copy_bundle; then
  phase bundle FAIL "failed to copy product and suite into the guest"
  phase tests FAIL "bundle copy failed"
  exit 1
fi
phase bundle PASS "product and suite copied"

run_suite() {
  local suite_name
  suite_name=$(basename "$SUITE")
  case "$OS_FAMILY" in
    linux|macos)
      local kindle_root=${KINDLE_ROOT:-/media/runner/Kindle}
      [ "$OS_FAMILY" = macos ] && kindle_root=${KINDLE_ROOT:-/Volumes/Kindle}
      vm_ssh "cd /tmp/ib-e2e && ONLINE=${ONLINE:-false} KINDLE=${KINDLE:-true} \
INKBRIDGE_TAG=${INKBRIDGE_TAG:-} \
APP_BIN=/tmp/ib-e2e/go/inkbridge \
INSTALL_ARCHIVE=/tmp/ib-e2e/inkbridge.tar.gz \
KINDLE_ROOT=$kindle_root \
WEREAD_CONFIG_DIR=/tmp/ib-weread \
HOME=/tmp/ib-home \
bash /tmp/ib-e2e/$suite_name" 2>&1
      ;;
    windows)
      vm_ssh "powershell -NoProfile -ExecutionPolicy Bypass -Command \"\$env:ONLINE='${ONLINE:-false}'; \$env:KINDLE='${KINDLE:-true}'; \$env:INKBRIDGE_TAG='${INKBRIDGE_TAG:-}'; \$env:APP_BIN='C:\\ib-e2e\\go\\inkbridge.exe'; \$env:INSTALL_ARCHIVE='C:\\ib-e2e\\inkbridge.zip'; \$env:WEREAD_CONFIG_DIR='C:\\ib-weread'; & 'C:\\ib-e2e\\$suite_name'\"" 2>&1
      ;;
  esac
}

run_suite | tee "$REPORT_DIR/logs/$OS_FAMILY-suite.log" | while IFS= read -r line; do
  case "$line" in
    "E2E_STEP "*)
      read -r _ name status detail <<<"$line"
      case_result "$name" "$status" "${detail:-}"
      screenshot "${name}-${status}" >/dev/null 2>&1 || warn "screenshot failed for $name"
      ;;
    *) ;;
  esac
done
suite_rc=${PIPESTATUS[0]:-0}

# Keep the app log even when a GUI case fails.
case "$OS_FAMILY" in
  linux|macos)
    vm_scp_from /tmp/ib-e2e-app.log "$REPORT_DIR/logs/$OS_FAMILY-app.log" >/dev/null 2>&1 || true
    vm_scp_from /tmp/ib-e2e-install.log "$REPORT_DIR/logs/$OS_FAMILY-install.log" >/dev/null 2>&1 || true
    ;;
  windows)
    vm_scp_from 'C:/ib-e2e-app.log' "$REPORT_DIR/logs/$OS_FAMILY-app.log" >/dev/null 2>&1 || true
    vm_scp_from 'C:/ib-e2e-install.log' "$REPORT_DIR/logs/$OS_FAMILY-install.log" >/dev/null 2>&1 || true
    ;;
esac

seen=0
if [ -f "$REPORT_DIR/cases.tsv" ]; then
  seen=$(wc -l <"$REPORT_DIR/cases.tsv" | tr -d ' ')
fi
fail=0
if [ -f "$REPORT_DIR/cases.tsv" ] && awk -F '\t' '$3=="FAIL"{found=1} END{exit !found}' "$REPORT_DIR/cases.tsv"; then
  fail=1
fi

if [ "$seen" -eq 0 ]; then
  case_result suite FAIL "suite produced no E2E_STEP lines (exit $suite_rc)"
  fail=1
elif [ "$suite_rc" -ne 0 ]; then
  fail=1
fi

if [ "$fail" -eq 0 ]; then
  phase tests PASS "$seen cases"
  exit 0
fi
phase tests FAIL "suite exit $suite_rc; $seen cases"
exit 1
