#!/usr/bin/env python3
"""News image entry for make.fun news-image-20261128 (Python 3.13, stdlib only).

Copies the front-page image beside this file to /output/entry.png.
Outside the grader's container, MAKEFUN_OUTPUT_DIR stands in for /output:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py

The gate takes a whole PNG or JPEG of at most 1 MiB and 1024 by 1024 pixels,
and the judge sees exactly the bytes copied. The gate's limits are checked
locally and reported on stderr, so a local run shows a refusal before submit.
"""

import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

MAX_BYTES = 1_048_576
MAX_WIDTH = 1024
MAX_HEIGHT = 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def picture_size(head: bytes):
    """(width, height) of a PNG or JPEG from its first bytes, else None."""
    if len(head) >= 24 and head[:8] == PNG_MAGIC and head[12:16] == b"IHDR":
        width, height = struct.unpack(">II", head[16:24])
        return width, height
    if len(head) >= 3 and head[0] == 0xFF and head[1] == 0xD8 and head[2] == 0xFF:
        at = 2
        while at + 9 <= len(head) and head[at] == 0xFF:
            marker = head[at + 1]
            if marker == 0xFF:
                at += 1
            elif marker == 0x01 or 0xD0 <= marker <= 0xD8:
                at += 2
            elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", head[at + 5:at + 9])
                return width, height
            elif marker == 0xD9 or marker == 0xDA:
                return None
            else:
                at += 2 + struct.unpack(">H", head[at + 2:at + 4])[0]
    return None


def picture_whole(data: bytes):
    """None when `data` is a whole PNG (every chunk, CRCs, IEND present).

    The gate refuses a PNG that is cut short or whose chunks fail their
    checksums, so this names the fault locally instead of copying it blind.
    Returns a reason string, or None when the file is whole. Non-PNG data
    is left to picture_size: a JPEG is judged whole by its end marker,
    which this entry never ships, so only PNGs are walked here.
    """
    if not data.startswith(PNG_MAGIC):
        return None
    at = 8
    seen_iend = False
    while at + 12 <= len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        end = at + 12 + length
        if end > len(data):
            return f"picture: entry.png is cut short inside its {kind.decode('latin-1')} chunk"
        crc_stored = struct.unpack(">I", data[at + 8 + length:at + 12 + length])[0]
        crc_actual = zlib.crc32(data[at + 4:at + 8 + length]) & 0xFFFFFFFF
        if crc_stored != crc_actual:
            return f"picture: entry.png chunk {kind.decode('latin-1')} fails its checksum"
        if kind == b"IEND":
            seen_iend = True
            break
        at = end
    if not seen_iend:
        return "picture: entry.png has no IEND chunk (truncated PNG)"
    if len(data) > at + 12:
        return "picture: entry.png has trailing bytes after its IEND chunk"
    return None


def picture_refusals(path: Path):
    """Each gate limit the picture at `path` is past, one line each."""
    data = path.read_bytes()
    size = picture_size(data[: 4 * 1024 * 1024])
    found = []
    whole = picture_whole(data)
    if whole is not None:
        found.append(whole)
    if len(data) > MAX_BYTES:
        found.append(
            f"picture cap: {path.name} is {len(data):,} bytes (max {MAX_BYTES:,})"
        )
    if size is None:
        found.append(
            f"picture: {path.name} is neither a PNG nor a JPEG whose size "
            "can be read (by its first bytes, whatever its name says)"
        )
    elif size[0] > MAX_WIDTH or size[1] > MAX_HEIGHT:
        found.append(
            f"picture cap: {path.name} is {size[0]}x{size[1]} pixels "
            f"(max {MAX_WIDTH}x{MAX_HEIGHT})"
        )
    elif size[0] < 1 or size[1] < 1:
        found.append(
            f"picture cap: {path.name} is {size[0]}x{size[1]} pixels (min 1x1)"
        )
    if not found:
        return []
    facts = (
        f"{len(data):,} bytes"
        if size is None
        else f"{len(data):,} bytes, {size[0]}x{size[1]} pixels"
    )
    noun = "1 reason" if len(found) == 1 else f"{len(found)} reasons"
    return [
        f"main.py: copied {path.name} ({facts}), but the gate refuses it ({noun}):",
        *[f"  {line}" for line in found],
    ]


def main():
    src = Path(__file__).resolve().parent / "entry.png"
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out_dir / "entry.png")
    for line in picture_refusals(src):
        print(line, file=sys.stderr)


if __name__ == "__main__":
    main()
