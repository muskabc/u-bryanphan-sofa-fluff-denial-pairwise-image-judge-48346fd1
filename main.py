#!/usr/bin/env python3
"""Sofa Fluff Denial entry.

Delivers the bundled picture -- a golden retriever sitting proudly
amid exploded sofa cushion fluff, chin up, fluff on its nose,
pretending nothing happened -- to /output/entry.png.

Before writing, the program checks the bundled JPEG against the
gate caps with the standard library alone (exactly 1024x1024, at
most 1 MiB), then writes atomically so the gate never sees a
half-written file. The output directory itself is never removed
or re-permissioned: the scorer may own it.
"""

import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MAX_BYTES = 1_048_576
WANT = (1024, 1024)
# JPEG start-of-frame markers that carry dimensions (baseline,
# extended, progressive; excludes DHT/JPG/DAC which share the range).
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
               0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) parsed from a JPEG's SOF segment."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        raise ValueError("bundled picture is not a JPEG")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f"lost JPEG marker sync at byte {pos}")
        marker = data[pos + 1]
        if marker in SOF_MARKERS:
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        if marker == 0xDA:  # start of scan: no SOF seen, give up
            break
        seg_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        pos += 2 + seg_len
    raise ValueError("no JPEG start-of-frame segment found")


def load_checked_picture(path: str) -> bytes:
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > MAX_BYTES:
        raise ValueError(f"picture is {len(data)} bytes, over the 1 MiB cap")
    dims = jpeg_dimensions(data)
    if dims != WANT:
        raise ValueError(f"picture is {dims[0]}x{dims[1]}, gate wants 1024x1024")
    if not data.endswith(b"\xff\xd9"):
        raise ValueError("picture is truncated (no JPEG end marker)")
    return data


def write_atomically(out_dir: str, name: str, data: bytes) -> str:
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out_dir, prefix=".entry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        try:
            os.chmod(tmp, 0o644)
        except OSError:
            pass  # best effort; the scorer reads as its own user
        dest = os.path.join(out_dir, name)
        os.replace(tmp, dest)
        return dest
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    data = load_checked_picture(os.path.join(here, "entry.jpg"))
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    dest = write_atomically(out_dir, "entry.png", data)
    print(f"wrote {dest}: JPEG 1024x1024, {len(data)} bytes (cap {MAX_BYTES})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
