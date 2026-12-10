#!/usr/bin/env bash
# Build the InkBridge GUI for macOS on a GitHub-hosted macOS runner.
#
# Produces the same inputs the test job consumes on Windows:
#   inkbridge                        GUI binary (CGO/Fyne, host architecture)
#   build-info.json                  installer metadata
#   inkbridge_local_macos.tar.gz     install.sh archive
#   source.tgz                       product checkout (install.sh + tools)
set -euo pipefail

PRODUCT=${1:?usage: build.sh <product-checkout> <out-dir>}
OUT=${2:?usage: build.sh <product-checkout> <out-dir>}

[ -d "$PRODUCT/go" ] || { echo "product checkout missing: $PRODUCT" >&2; exit 1; }
mkdir -p "$OUT"

export CGO_ENABLED=1
command -v go >/dev/null || { echo "go is not on PATH" >&2; exit 1; }
command -v cc >/dev/null || { echo "C toolchain is not on PATH" >&2; exit 1; }

# GitHub's macOS VMs expose no accelerated OpenGL renderer. GLFW hard-codes
# NSOpenGLPFAAccelerated, which makes CreateWindow fail before Fyne can fall
# back to Apple's software renderer. Drop that single attribute in the module
# cache before compiling; the product source stays untouched.
(cd "$PRODUCT/go" && go mod download github.com/go-gl/glfw/v3.4/glfw)
GLFW_DIR=$(cd "$PRODUCT/go" && go list -m -f '{{.Dir}}' github.com/go-gl/glfw/v3.4/glfw 2>/dev/null || true)
if [ -n "$GLFW_DIR" ] && [ -f "$GLFW_DIR/glfw/src/nsgl_context.m" ]; then
  rm -rf "$OUT/glfw-src"
  cp -R "$GLFW_DIR" "$OUT/glfw-src"
  chmod -R u+w "$OUT/glfw-src"
  sed -i '' '/ADD_ATTRIB(NSOpenGLPFAAccelerated);/d' "$OUT/glfw-src/glfw/src/nsgl_context.m"
  grep -q 'ADD_ATTRIB(NSOpenGLPFAAccelerated)' "$OUT/glfw-src/glfw/src/nsgl_context.m" && {
    echo "failed to patch GLFW NSGL context" >&2
    exit 1
  }
  cp "$PRODUCT/go/go.mod" "$OUT/go.mod.orig"
  cp "$PRODUCT/go/go.sum" "$OUT/go.sum.orig"
  (cd "$PRODUCT/go" && go mod edit -replace github.com/go-gl/glfw/v3.4/glfw="$OUT/glfw-src")
fi

(
  cd "$PRODUCT/go"
  go build -trimpath -o "$OUT/inkbridge" ./cmd/inkbridge
)
if [ -f "$OUT/go.mod.orig" ]; then
  mv "$OUT/go.mod.orig" "$PRODUCT/go/go.mod"
  mv "$OUT/go.sum.orig" "$PRODUCT/go/go.sum"
fi
rm -rf "$OUT/glfw-src"

printf '%s\n' '{"version":"0.1.0","build":0,"tag":"e2e","source":"go"}' >"$OUT/build-info.json"

(
  cd "$OUT"
  tar -czf inkbridge_local_macos.tar.gz inkbridge build-info.json
)
tar --exclude=.git --exclude=dist -czf "$OUT/source.tgz" -C "$PRODUCT" .

file "$OUT/inkbridge"
ls -lh "$OUT"
