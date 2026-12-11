#!/usr/bin/env bash
set -euo pipefail
OS_FAMILY=${1:?usage: screenshot.sh <os> <name>}
NAME=${2:?usage: screenshot.sh <os> <name>}
export OS_FAMILY
source "$(dirname "$0")/lib.sh"
ensure_dirs

safe=$(printf '%s' "$NAME" | tr -cs 'A-Za-z0-9._-' '-')
OUT="$REPORT_DIR/screenshots/${OS_FAMILY}-${safe}-$(date -u +%Y%m%dT%H%M%SZ).png"

case "$OS_FAMILY" in
  linux|windows)
    sock=$(qmp_socket)
    [ -S "$sock" ] || die "QMP socket missing: $sock"
    produced=$(python3 "$ROOT/scripts/qemu/qmp.py" screendump "$sock" "$OUT")
    if [ "$produced" != "$OUT" ]; then
      if command -v magick >/dev/null 2>&1; then
        magick "$produced" "$OUT"
      elif command -v convert >/dev/null 2>&1; then
        convert "$produced" "$OUT"
      else
        rm -f "$produced"
        die "ImageMagick (magick/convert) is required to convert QEMU screendump to PNG"
      fi
      rm -f "$produced"
    fi
    ;;
  macos)
    load_vm_env
    if vm_ssh "screencapture -x /tmp/ib-e2e-shot.png" >/dev/null 2>&1 && \
       vm_scp_from "/tmp/ib-e2e-shot.png" "$OUT" >/dev/null 2>&1; then
      :
    elif [ -n "${VM_VNC:-}" ] && command -v vncsnapshot >/dev/null 2>&1; then
      tmp="${OUT%.png}.jpg"
      target=$VM_VNC
      passwd_file=""
      if [[ "$VM_VNC" =~ ^vnc://([^@]*)@([^:]+):([0-9]+)$ ]]; then
        pass="${BASH_REMATCH[1]#:}"
        host="${BASH_REMATCH[2]}"
        port="${BASH_REMATCH[3]}"
        target="${host}:$((port - 5900))"
        if [ -n "$pass" ]; then
          passwd_file="$WORK_ROOT/vnc.pass"
          printf '%s' "$pass" >"$passwd_file"
          chmod 600 "$passwd_file"
        fi
      fi
      if [ -n "$passwd_file" ]; then
        vncsnapshot -quiet -passwd "$passwd_file" "$target" "$tmp"
      else
        vncsnapshot -quiet "$target" "$tmp"
      fi
      if command -v magick >/dev/null 2>&1; then
        magick "$tmp" "$OUT"
      elif command -v convert >/dev/null 2>&1; then
        convert "$tmp" "$OUT"
      else
        rm -f "$tmp"
        die "ImageMagick (magick/convert) is required to convert VNC capture to PNG"
      fi
    else
      die "macOS screenshot failed (screencapture and VNC both unavailable)"
    fi
    ;;
  *)
    die "unknown OS: $OS_FAMILY"
    ;;
esac

[ -s "$OUT" ] || die "empty screenshot: $OUT"
printf '%s\n' "$OUT"
