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

# GitHub-hosted Windows has no OpenGL driver. Mesa llvmpipe supplies a
# software WGL implementation that GLFW can load from the app directory.
MESA_VERSION=${MESA_VERSION:-26.3.1}
MESA_ARCHIVE="$OUT/mesa.7z"
if [ ! -f "$MESA_ARCHIVE" ]; then
  curl -fL --retry 3 -o "$MESA_ARCHIVE" \
    "https://github.com/pal1000/mesa-dist-win/releases/download/${MESA_VERSION}/mesa3d-${MESA_VERSION}-release-msvc.7z"
fi
mkdir -p "$OUT/mesa"
7z e -y -o"$OUT/mesa" "$MESA_ARCHIVE" \
  x64/opengl32.dll x64/libgallium_wgl.dll x64/dxil.dll >/dev/null
rm -f "$MESA_ARCHIVE"
ls -lh "$OUT/mesa"

(
  cd "$OUT"
  zip -q install.zip inkbridge.exe build-info.json
)
tar --exclude=.git --exclude=dist -czf "$OUT/source.tgz" -C "$PRODUCT" .

file "$OUT/inkbridge.exe"
ls -lh "$OUT"
