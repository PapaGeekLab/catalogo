"""Draws web/icons/icon-192.png and icon-512.png (same picture as icon.svg) with the standard library only.
Run: python tools/make_icons.py"""
import os
import struct
import zlib

SHAPES = [  # (kind, x, y, w, h, radius, colour) in a 512 x 512 space, drawn in order
    ("rect", 0, 0, 512, 512, 112, (11, 18, 48)),
    ("circle", 380, 130, 44, 0, 0, (217, 179, 95)),
    ("rect", 96, 380, 320, 28, 6, (217, 179, 95)),
    ("rect", 120, 190, 56, 190, 8, (156, 192, 234)),
    ("rect", 190, 230, 48, 150, 8, (217, 179, 95)),
    ("rect", 252, 170, 62, 210, 8, (200, 80, 75)),
    ("rect", 330, 250, 52, 130, 8, (108, 163, 109)),
]


def inside(kind, x, y, sx, sy, w, h, r):
    if kind == "circle":
        return (x - sx) ** 2 + (y - sy) ** 2 <= w * w
    if not (sx <= x <= sx + w and sy <= y <= sy + h):
        return False
    cx = min(max(x, sx + r), sx + w - r)
    cy = min(max(y, sy + r), sy + h - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def render(size, ss=3):
    scale = 512 / size
    rows = []
    for py in range(size):
        row = bytearray([0])
        for px in range(size):
            acc = [0, 0, 0, 0]
            for i in range(ss):
                for j in range(ss):
                    x, y = (px + (i + .5) / ss) * scale, (py + (j + .5) / ss) * scale
                    col = None
                    for kind, sx, sy, w, h, r, c in SHAPES:
                        if inside(kind, x, y, sx, sy, w, h, r):
                            col = c
                    if col:
                        acc[0] += col[0]; acc[1] += col[1]; acc[2] += col[2]; acc[3] += 255
            n = ss * ss
            a = acc[3] // n
            row += bytes([acc[0] // max(1, acc[3] // 255), acc[1] // max(1, acc[3] // 255), acc[2] // max(1, acc[3] // 255), a]) if a else bytes(4)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


if __name__ == "__main__":
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "icons")
    for s in (192, 512):
        with open(os.path.join(here, f"icon-{s}.png"), "wb") as fh:
            fh.write(render(s))
        print("icon", s, "ok")
