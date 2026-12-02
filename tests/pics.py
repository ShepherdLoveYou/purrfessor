"""Synthetic pictures for the tests: neutral shapes (a diagonal gradient, a few bars), made with the standard library only. Never a
character, never a real file; the JPEG, GIF and WebP ones are tiny byte strings whose header says the size, because only the parsers
in purrfessor/pictures.py read them. 测试用的合成图片：中性的渐变和色条，只用标准库；JPEG / GIF / WebP 只有文件头，因为只有解析器会读它们。"""
from __future__ import annotations

import base64
import struct
import zlib


def png(width: int = 100, height: int = 150, tint: tuple[int, int, int] = (90, 140, 200)) -> bytes:
    """A real PNG (it opens in a browser): a diagonal gradient of one tint, with a lighter bar across the middle."""
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            k = (x + y) / max(width + height - 2, 1)
            bar = 40 if height // 3 <= y < 2 * height // 3 and width // 4 <= x < 3 * width // 4 else 0
            row += bytes(min(255, int(c * (.55 + .45 * k)) + bar) for c in tint)
        rows.append(bytes(row))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def png_header(width: int, height: int) -> bytes:
    """Only the header of a PNG that claims this size (a few dozen bytes, however big the claim)."""
    body = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + body + struct.pack(">I", zlib.crc32(b"IHDR" + body))


def gif(width: int = 10, height: int = 20) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00" + b";"


def sof(width: int, height: int) -> bytes:
    return b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"


def exif(orientation: int, thumb: bytes = b"", big: bool = False) -> bytes:
    """An APP1 segment with an EXIF block: one tag (orientation) in the first IFD; `thumb` is stored as a JPEG thumbnail in the second."""
    e = ">" if big else "<"
    head = (b"MM\x00*" if big else b"II*\x00") + struct.pack(e + "I", 8)
    ifd0 = struct.pack(e + "H", 1) + struct.pack(e + "HHIHH", 0x0112, 3, 1, orientation, 0) + struct.pack(e + "I", 8 + 2 + 12 + 4)
    ifd1 = struct.pack(e + "H", 0) + struct.pack(e + "I", 0)
    body = b"Exif\x00\x00" + head + ifd0 + ifd1 + thumb
    return b"\xff\xe1" + struct.pack(">H", len(body) + 2) + body


def jpeg(width: int = 10, height: int = 20, orientation: int = 0, thumb: tuple[int, int] | None = None, big: bool = False,
         before: bytes = b"") -> bytes:
    """SOI, optional APP0 / EXIF (with a thumbnail of its own size), a DHT segment, the frame header, EOI. `before` goes in front of the frame."""
    parts = [b"\xff\xd8", b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"]
    if orientation or thumb:
        inner = b"\xff\xd8" + sof(*thumb) + b"\xff\xd9" if thumb else b""
        parts.append(exif(orientation or 1, inner, big))
    parts += [before, b"\xff\xc4" + struct.pack(">H", 4) + b"\x00\x00", sof(width, height), b"\xff\xd9"]
    return b"".join(parts)


def webp(kind: str = "VP8 ", width: int = 10, height: int = 20) -> bytes:
    if kind == "VP8 ":
        body = b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", width, height) + b"\x00\x00"
    elif kind == "VP8L":
        body = b"\x2f" + struct.pack("<I", (width - 1) | ((height - 1) << 14)) + b"\x00"
    else:
        body = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    chunk = kind.encode() + struct.pack("<I", len(body)) + body
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def svg(width: int | None = 20, height: int | None = 30, box: str = "", extra: str = "", head: str = "") -> bytes:
    size = (f' width="{width}"' if width is not None else "") + (f' height="{height}"' if height is not None else "")
    view = f' viewBox="{box}"' if box else ""
    return (f'{head}<svg xmlns="http://www.w3.org/2000/svg"{size}{view}><rect width="10" height="10" fill="#789"/>{extra}</svg>').encode()


def uri(data: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"
