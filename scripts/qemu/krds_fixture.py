#!/usr/bin/env python3
"""Write a minimal Kindle KRDS .azw3f/.azw3r fixture with one reading position."""
import struct
import sys

SIGNATURE = bytes.fromhex("00000000001AB126")


def i32(value):
    return b"\x01" + struct.pack(">i", value)


def raw_string(value):
    data = value.encode("utf-8")
    return b"\x00" + struct.pack(">H", len(data)) + data


def kstring(value):
    return b"\x03" + raw_string(value)


def obj(name, values):
    return b"\xFE" + raw_string(name) + b"".join(values) + b"\xFF"


def main():
    if len(sys.argv) != 3:
        print("usage: krds_fixture.py <output> <position>", file=sys.stderr)
        return 2
    path, position = sys.argv[1], sys.argv[2]
    data = SIGNATURE + i32(1) + i32(1) + obj("lpr", [kstring(position)])
    with open(path, "wb") as f:
        f.write(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
