#!/usr/bin/env bash
# Stamp the case/status name onto every screenshot using ImageMagick.
# Used by report jobs for OSes whose test process cannot draw the label.
set -euo pipefail
dir=${1:?usage: annotate.sh <report-dir>}
shopt -s nullglob
for f in "$dir"/screenshots/*.png; do
  name=$(basename "$f" .png)
  if command -v convert >/dev/null 2>&1; then
    convert "$f" -gravity northwest -pointsize 36 -fill white \
      -undercolor '#000000C0' -annotate +20+20 "InkBridge E2E $name" "$f"
  fi
done
