"""Pictures that come from the personal config: a relative path or a data: URI in, a canonical data: URI out. Standard library only.
来自个人配置的图片：相对路径或 data: URI 进去，规范化的 data: URI 出来。只用标准库。

The page never sees what the config wrote: the bytes are read here, the type is decided from them (magic bytes, never from a
file name or the declared type), the size is read from the header, and the page gets OUR base64 of the same bytes. Nothing from
the config can break out of an attribute that way, and no relative path or URL ever reaches the page (a snapshot page is one folder
deeper; nothing is fetched). Nothing here resizes a picture: Pillow is not available, and a page that resized would need a build
step. `purrfessor image` (cli.py) tells you how big a picture is and what it costs.
页面永远看不到配置里写的原文：字节在这里读出来，类型由字节本身决定（不看文件名，也不看声明的类型），尺寸从文件头读，页面拿到的是我们
自己编的 base64。所以配置里的内容没有办法逃出属性，页面里也不会有相对路径或网址（快照页比首页深一层；什么都不会下载）。这里不缩放图片。

A relative path is resolved against the folder of the config file and may not leave it (no "..", no absolute path, no symlink that
points out). Every failure is a PictureError with a short code that the callers turn into a fixed, generic sentence (a file name or
a path is never put in a warning: the build log of a public repository is public).
相对路径以配置文件所在的文件夹为起点，不能走出去（不能有 ".."、绝对路径，软链接指向外面也不行）。失败一律是带短代码的 PictureError，
调用的地方把它变成固定的、不含任何值的句子（公开仓库的构建日志是公开的，不能写文件名或路径）。
"""
from __future__ import annotations

import base64
import binascii
import re
import struct
from dataclasses import dataclass
from pathlib import Path

KINDS = ("png", "jpeg", "webp", "gif", "svg")
MIME = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif", "svg": "image/svg+xml"}
MIME_KIND = {**{v: k for k, v in MIME.items()}, "image/jpg": "jpeg"}      # what a data: URI may declare
MAX_BYTES = 60_000           # one picture
MAX_LOGO_BYTES = 30_000
MAX_SVG_BYTES = 30_000
MAX_SIDE = 4096              # a header can claim any size: a 1 KB PNG that says 60000 x 60000 is refused, not drawn
MAX_PIXELS = 4_000_000
PAGE_BUDGET = 120_000        # characters of picture data in one page (every <img> of the card and logos, copies counted)
SECRET_LIMIT = 48_000        # GitHub says "48 KB" and not whether that is 1,000 or 1,024: plan against the smaller
MAX_FACTOR = 2.0             # a picture is never shown above this multiple of its own pixels
MAX_HEIGHT = 360             # ... and never taller than this many CSS pixels
DEFAULT_SVG = (160, 160)     # an SVG that says nothing about its size

PNG, GIF, RIFF = b"\x89PNG\r\n\x1a\n", (b"GIF87a", b"GIF89a"), b"RIFF"
SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}     # not DHT (C4), JPG (C8), DAC (CC)


class PictureError(Exception):
    """A picture that cannot be used. `code` is one of: empty type mime base64 outside url missing big pixels broken."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Picture:
    kind: str
    data: bytes
    width: int
    height: int

    @property
    def uri(self) -> str:
        """The canonical data: URI: only [A-Za-z0-9+/=:;,-] ever appears in it, whatever the config said."""
        return f"data:{MIME[self.kind]};base64,{base64.b64encode(self.data).decode('ascii')}"


# ---------------------------------------------------------------- what is it

def svg_text(data: bytes) -> str | None:
    """The text of an SVG, or None when the bytes are not one we accept: strict UTF-8 (a BOM is fine), the first element is <svg>
    (after whitespace, an xml declaration, comments and a plain doctype), and nothing that runs or loads: no <script>, no
    <foreignObject>, no <!ENTITY>, no doctype with an internal subset. It is only ever shown through <img>, which runs no script
    either, but a file that has these in it is not a picture we know how to vouch for."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    low = text.lower()                  # every position below is a position in `low`: lower() can change a text's length
    if "<script" in low or "<foreignobject" in low or "<!entity" in low or "\x00" in low:
        return None
    pos = 0
    while True:
        while pos < len(low) and low[pos] in " \t\r\n":
            pos += 1
        if low.startswith("<?xml", pos):
            end, skip = low.find("?>", pos), 2
        elif low.startswith("<!--", pos):
            end, skip = low.find("-->", pos), 3
        elif low.startswith("<!doctype", pos):
            end, skip = low.find(">", pos), 1
            if end >= 0 and "[" in low[pos:end]:
                return None
        else:
            break
        if end < 0:
            return None
        pos = end + skip
    return text if re.match(r"<svg[\s>/]", low[pos:]) else None


def sniff(data: bytes) -> str | None:
    """png | jpeg | gif | webp | svg, from the first bytes (the extension of a file and the type a data: URI declares are not read)."""
    if data.startswith(PNG):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(GIF):
        return "gif"
    if data[:4] == RIFF and data[8:12] == b"WEBP":
        return "webp"
    return "svg" if svg_text(data) is not None else None


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    pos, orient = 2, 1
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            return None
        while pos < len(data) and data[pos] == 0xFF:       # fill bytes
            pos += 1
        if pos >= len(data):
            return None
        marker = data[pos]
        pos += 1
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            continue
        if marker in (0xD9, 0xDA) or pos + 2 > len(data):    # end of image / start of scan: there was no frame header
            return None
        (size,) = struct.unpack(">H", data[pos:pos + 2])
        if size < 2:
            return None
        if marker in SOF:
            if pos + 7 > len(data):
                return None
            height, width = struct.unpack(">HH", data[pos + 3:pos + 7])
            return (height, width) if orient in (5, 6, 7, 8) else (width, height)
        if marker == 0xE1 and data[pos + 2:pos + 8] == b"Exif\x00\x00":
            orient = _exif_orientation(data[pos + 8:pos + size]) or orient
        pos += size
    return None


def _exif_orientation(tiff: bytes) -> int | None:
    """Tag 0x0112 of the first IFD of an EXIF block (the thumbnail's own IFD is the second one: never read)."""
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return None
    end = "<" if tiff[:2] == b"II" else ">"
    try:
        (ifd,) = struct.unpack(end + "I", tiff[4:8])
        (count,) = struct.unpack(end + "H", tiff[ifd:ifd + 2])
        for i in range(min(count, 64)):
            at = ifd + 2 + 12 * i
            tag, kind, n = struct.unpack(end + "HHI", tiff[at:at + 8])
            if tag == 0x0112 and kind == 3 and n == 1:
                (value,) = struct.unpack(end + "H", tiff[at + 8:at + 10])
                return value if 1 <= value <= 8 else None
    except struct.error:
        return None
    return None


def _webp_size(data: bytes) -> tuple[int, int] | None:
    chunk, body = data[12:16], data[20:]
    if chunk == b"VP8 " and len(body) >= 10 and body[3:6] == b"\x9d\x01\x2a":
        w, h = struct.unpack("<HH", body[6:10])
        return w & 0x3FFF, h & 0x3FFF
    if chunk == b"VP8L" and len(body) >= 5 and body[0] == 0x2F:
        bits = int.from_bytes(body[1:5], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8X" and len(body) >= 10:
        return int.from_bytes(body[4:7], "little") + 1, int.from_bytes(body[7:10], "little") + 1
    return None


def _length(value: str | None) -> float | None:
    """'120' · '120px' · '120.5' → a number of pixels; anything else (em, %, mm, a missing value) → None."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)(?:\s*px)?\s*", value or "")      # one \s* in a row: two next to each other split a long run of spaces N ways
    return float(m.group(1)) if m else None


def _svg_size(data: bytes) -> tuple[int, int]:
    text = svg_text(data) or ""
    tag = re.search(r"<svg\b[^>]*>", text, re.I | re.S)
    # (?<![\w:-]): a name starts where its run of letters starts. Without it every letter of a long run is tried as a start and the scan
    # is quadratic: a 29 KB tag that is one long word took 5 seconds to read.
    attrs = dict(re.findall(r'(?<![\w:-])([\w:-]+)\s*=\s*["\']([^"\']*)["\']', tag.group(0))) if tag else {}
    w, h = _length(attrs.get("width")), _length(attrs.get("height"))
    if w and h:
        return max(round(w), 1), max(round(h), 1)
    box = re.fullmatch(r"\s*[-\d.eE]+[\s,]+[-\d.eE]+[\s,]+([\d.eE]+)[\s,]+([\d.eE]+)\s*", attrs.get("viewBox", ""))
    try:
        if box and float(box.group(1)) > 0 and float(box.group(2)) > 0:
            return max(round(float(box.group(1))), 1), max(round(float(box.group(2))), 1)
    except ValueError:
        pass
    return DEFAULT_SVG


def dimensions(kind: str, data: bytes) -> tuple[int, int] | None:
    """(width, height) in pixels, read from the header alone (nothing is decoded); None when the header does not say.
    An EXIF orientation of 5-8 on a JPEG swaps them: that is how the browser draws it."""
    try:
        if kind == "png":
            return struct.unpack(">II", data[16:24]) if len(data) >= 24 and data[12:16] == b"IHDR" else None
        if kind == "gif":
            return struct.unpack("<HH", data[6:10]) if len(data) >= 10 else None
        if kind == "jpeg":
            return _jpeg_size(data)
        if kind == "webp":
            return _webp_size(data)
        if kind == "svg":
            return _svg_size(data)
    except (struct.error, ValueError, IndexError, OverflowError):      # OverflowError: round() of an SVG size such as 1e999 (float infinity)
        return None
    return None


def check(data: bytes, limit: int = MAX_BYTES, declared: str = "") -> Picture:
    """Bytes in, a Picture out (or a PictureError). `declared` is the type a data: URI said, "" for a file."""
    if not data:
        raise PictureError("empty")
    kind = sniff(data)
    if kind is None:
        raise PictureError("type")
    if declared and MIME_KIND.get(declared) != kind:
        raise PictureError("mime")
    if len(data) > (min(limit, MAX_SVG_BYTES) if kind == "svg" else limit):
        raise PictureError("big")
    size = dimensions(kind, data)
    if not size or min(size) < 1:
        raise PictureError("broken")
    if max(size) > MAX_SIDE or size[0] * size[1] > MAX_PIXELS:
        raise PictureError("pixels")
    return Picture(kind, data, size[0], size[1])


# ---------------------------------------------------------------- where does it come from

def from_data_uri(ref: str, limit: int = MAX_BYTES) -> Picture:
    head, comma, payload = ref[5:].partition(",")
    if not comma:
        raise PictureError("base64")
    parts = [x.strip().lower() for x in head.split(";")]
    if parts[0] not in MIME_KIND:
        raise PictureError("mime")
    if "base64" not in parts[1:]:                      # percent-encoded and plain-text data: URIs (an SVG written as text) are not read
        raise PictureError("base64")
    payload = re.sub(r"[ \t\r\n\f\v]+", "", payload)    # a TOML line-continuation block, or an editor that wrapped the line
    if len(payload) > (limit * 4) // 3 + 8:     # long before it is decoded
        raise PictureError("big")
    try:
        data = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise PictureError("base64") from None
    return check(data, limit, parts[0])


def from_path(ref: str, base: Path, limit: int = MAX_BYTES) -> Picture:
    s = ref.replace("\\", "/")                          # a path typed on Windows
    if not s or len(s) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise PictureError("missing")
    if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", s) or s.startswith("//") or "://" in s:      # http: file: C:/ and the like
        raise PictureError("url")
    if s.startswith(("/", "~")) or ".." in s.split("/"):
        raise PictureError("outside")
    try:
        root = Path(base).resolve()
        real = (root / s).resolve(strict=True)
        if not real.is_file():
            raise PictureError("missing")
        if not real.is_relative_to(root):               # after resolve(): a symlink that points out is out
            raise PictureError("outside")
        if real.stat().st_size > limit:                  # the size is asked before one byte is read
            raise PictureError("big")
        with open(real, "rb") as f:
            data = f.read(limit + 1)
    except (OSError, ValueError, RuntimeError):            # a missing file, no permission, a symlink loop, a NUL in the name
        raise PictureError("missing") from None
    return check(data, limit)


def load(ref, base: Path, limit: int = MAX_BYTES) -> Picture:
    """The picture a config value names: a relative path (from `base`, the config's folder) or a data:image/...;base64 URI. Raises
    only PictureError. No network, ever."""
    if not isinstance(ref, str):
        raise PictureError("missing")
    ref = ref.strip()
    if not ref:
        raise PictureError("empty")
    if ref[:5].lower() == "data:":
        return from_data_uri(ref, limit)
    return from_path(ref, base, limit)


# ---------------------------------------------------------------- how big is it drawn

def display_cap(pic: Picture, factor: float, max_w: int | None = None, max_h: int = MAX_HEIGHT) -> int:
    """The widest the page may draw this picture, in CSS pixels: `factor` times its own pixels (never above MAX_FACTOR: a picture
    of 100 pixels is not made 400 pixels wide, it would be a blur) and never taller than `max_h`. A frame that is wider than this
    is only a box around a picture of exactly this width."""
    scale = min(min(float(factor), MAX_FACTOR), max_h / max(pic.height, 1))
    cap = max(1, round(pic.width * scale))
    return min(cap, max_w) if max_w else cap
