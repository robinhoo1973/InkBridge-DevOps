#!/usr/bin/env bash
# Build the Windows GUI and the local install archive on a Linux host.
set -euo pipefail

PRODUCT=${1:?usage: build.sh <product-checkout> <out-dir>}
OUT=${2:?usage: build.sh <product-checkout> <out-dir>}

[ -d "$PRODUCT/go" ] || { echo "product checkout missing: $PRODUCT" >&2; exit 1; }
mkdir -p "$OUT"

export CGO_ENABLED=1
export GOOS=windows
export GOARCH=amd64
export CC=${CC_WINDOWS:-x86_64-w64-mingw32-gcc}
command -v "$CC" >/dev/null || { echo "missing Windows C compiler: $CC" >&2; exit 1; }

(
  cd "$PRODUCT/go"
  go build -trimpath -ldflags "-H=windowsgui" -o "$OUT/inkbridge.exe" ./cmd/inkbridge
)

printf '%s\n' '{"version":"0.1.0","build":0,"tag":"e2e","source":"go"}' >"$OUT/build-info.json"
(
  cd "$OUT"
  zip -q install.zip inkbridge.exe build-info.json
)
tar --exclude=.git --exclude=dist -czf "$OUT/source.tgz" -C "$PRODUCT" .

file "$OUT/inkbridge.exe"
ls -lh "$OUT"
