#!/usr/bin/env python3
"""Minimal QMP client used by the QEMU E2E scripts.

Usage:
  qmp.py screendump <socket> <output.png>
  qmp.py attach-usb <socket> <image> <device-id>
  qmp.py detach-usb <socket> <device-id>
  qmp.py quit <socket>
"""
import json
import os
import socket
import sys
import time


class QMP:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(30)
        self.sock.connect(path)
        self.file = self.sock.makefile("rwb")
        self._read_reply()  # greeting
        self.cmd("qmp_capabilities")

    def _read_reply(self):
        while True:
            line = self.file.readline()
            if not line:
                raise RuntimeError("QMP connection closed")
            msg = json.loads(line)
            if "QMP" in msg or "return" in msg or "error" in msg:
                return msg
            # Ignore asynchronous events.

    def cmd(self, name, arguments=None):
        payload = {"execute": name}
        if arguments is not None:
            payload["arguments"] = arguments
        self.file.write((json.dumps(payload) + "\n").encode())
        self.file.flush()
        return self._read_reply()

    def close(self):
        try:
            self.file.close()
        finally:
            self.sock.close()


def wait_for_file(path, timeout=15.0):
    deadline = time.time() + timeout
    last = -1
    while time.time() < deadline:
        try:
            size = os.path.getsize(path)
        except OSError:
            size = -1
        if size > 0 and size == last:
            return True
        last = size
        time.sleep(0.2)
    return False


def screendump(path, out):
    qmp = QMP(path)
    try:
        reply = qmp.cmd("screendump", {"filename": out, "format": "png"})
        if "error" in reply:
            ppm = out + ".ppm"
            reply = qmp.cmd("screendump", {"filename": ppm})
            if "error" in reply:
                raise RuntimeError(reply["error"])
            if not wait_for_file(ppm):
                raise RuntimeError("screendump did not produce %s" % ppm)
            print(ppm)
            return
        if not wait_for_file(out):
            raise RuntimeError("screendump did not produce %s" % out)
        print(out)
    finally:
        qmp.close()


def attach_usb(path, image, device_id):
    qmp = QMP(path)
    try:
        reply = qmp.cmd("blockdev-add", {
            "driver": "raw",
            "node-name": device_id,
            "file": {"driver": "file", "filename": image},
        })
        if "error" in reply and "Duplicate ID" not in str(reply["error"]):
            raise RuntimeError(reply["error"])
        reply = qmp.cmd("device_add", {
            "driver": "usb-storage",
            "bus": "xhci.0",
            "drive": device_id,
            "id": device_id,
        })
        if "error" in reply and "Duplicate ID" not in str(reply["error"]):
            raise RuntimeError(reply["error"])
    finally:
        qmp.close()


def detach_usb(path, device_id):
    qmp = QMP(path)
    try:
        qmp.cmd("device_del", {"id": device_id})
        time.sleep(0.5)
        reply = qmp.cmd("blockdev-del", {"node-name": device_id})
        if "error" in reply and "not found" not in str(reply["error"]).lower():
            raise RuntimeError(reply["error"])
    finally:
        qmp.close()


def quit_vm(path):
    qmp = QMP(path)
    try:
        qmp.cmd("quit")
    finally:
        try:
            qmp.close()
        except Exception:
            pass


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    mode = sys.argv[1]
    sock = sys.argv[2]
    if mode == "screendump":
        screendump(sock, sys.argv[3])
    elif mode == "attach-usb":
        attach_usb(sock, sys.argv[3], sys.argv[4])
    elif mode == "detach-usb":
        detach_usb(sock, sys.argv[3])
    elif mode == "quit":
        quit_vm(sock)
    else:
        print("unknown mode: %s" % mode, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
