"""Grey pictures as rows of bytes, and PNG files of them."""

import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def blank(width, height, shade=255):
    return [bytearray([shade]) * width for _ in range(height)]


def fill(picture, x, y, width, height, shade):
    for row in picture[y:y + height]:
        row[x:x + width] = bytes([shade]) * len(row[x:x + width])


def save(picture, path):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", len(picture[0]), len(picture), 8, 0, 0, 0, 0)
    dots = zlib.compress(b"".join(b"\0" + bytes(row) for row in picture), 9)
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", dots) + chunk(b"IEND", b""))


def load(path):
    """A picture that `save` wrote."""
    data, at, dots = path.read_bytes(), len(SIGNATURE), b""
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width = struct.unpack(">I", body[:4])[0]
        if kind == b"IDAT":
            dots += body
        at += size + 12
    dots = zlib.decompress(dots)
    return [bytearray(dots[i + 1:i + 1 + width]) for i in range(0, len(dots), width + 1)]
