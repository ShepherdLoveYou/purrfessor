"""purrfessor/pictures.py: a picture from the config, by relative path or data: URI, becomes a canonical data: URI or a PictureError with a
short code. The type is decided from the bytes, the size from the header, a path never leaves the config's folder, nothing is fetched.
配置里的图片：相对路径或 data: URI，变成规范化的 data: URI，或者带短代码的 PictureError；类型看字节，尺寸看文件头，路径出不了配置文件夹。"""
from __future__ import annotations

import base64
import os
import re
import socket
import time

import pytest
from pics import gif, jpeg, png, png_header, svg, uri, webp

from purrfessor import pictures
from purrfessor.pictures import MAX_BYTES, Picture, PictureError, check, dimensions, display_cap, load, sniff

CANON = re.compile(r"data:image/(png|jpeg|webp|gif|svg\+xml);base64,[A-Za-z0-9+/]*=*")


def code(ref, base, limit=MAX_BYTES) -> str:
    with pytest.raises(PictureError) as e:
        load(ref, base, limit)
    return e.value.code


# ---------------------------------------------------------------- what is it

@pytest.mark.parametrize("data, kind", [(png(), "png"), (jpeg(), "jpeg"), (gif(), "gif"), (webp("VP8 "), "webp"), (webp("VP8L"), "webp"),
                                        (webp("VP8X"), "webp"), (svg(), "svg"), (b"\xef\xbb\xbf" + svg(), "svg")])
def test_the_type_comes_from_the_first_bytes(data, kind):
    assert sniff(data) == kind


@pytest.mark.parametrize("data", [b"", b"hello", b"\x89PNG", b"GIF8", b"RIFF\x00\x00\x00\x00WAVE", b"MZ\x90\x00", b"<html></html>", b"%PDF-1.7",
                                  b"\xff\xd8", b"RIFF"])
def test_what_is_not_a_picture_has_no_type(data):
    assert sniff(data) is None


def test_the_extension_is_never_read(tmp_path):
    (tmp_path / "photo.jpg").write_bytes(png())
    (tmp_path / "pic.png").write_bytes(jpeg())
    assert load("photo.jpg", tmp_path).kind == "png" and load("pic.png", tmp_path).kind == "jpeg"


@pytest.mark.parametrize("data, why", [
    (svg(extra="<script>alert(1)</script>"), "script"), (svg(extra='<foreignObject width="9" height="9"/>'), "foreignObject"),
    (svg(head='<!DOCTYPE svg [<!ENTITY x "y">]>'), "doctype with an internal subset"), (svg(head='<!ENTITY x "y">'), "entity"),
    (b"\xff\xfe<\x00s\x00v\x00g\x00>\x00", "not UTF-8"), (b"<html><svg></svg></html>", "not first"), (b"<svgx/>", "other element"),
    (b"<!-- <svg> --><p/>", "svg only in a comment"), (b"<svg", "no end")])
def test_an_svg_that_runs_or_loads_or_is_not_one_is_refused(data, why):
    assert sniff(data) is None, why


def test_an_svg_may_start_with_a_declaration_a_comment_and_a_plain_doctype():
    head = '<?xml version="1.0"?>\n<!-- made by hand -->\n<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "x.dtd">\n'
    assert sniff(svg(head=head)) == "svg"
    assert sniff(svg(head="\n  \t")) == "svg"


# ---------------------------------------------------------------- how big is it

@pytest.mark.parametrize("data, kind, size", [
    (png(7, 9), "png", (7, 9)), (gif(11, 13), "gif", (11, 13)), (jpeg(40, 60), "jpeg", (40, 60)),
    (jpeg(40, 60, before=b"\xff\xe2" + (10).to_bytes(2, "big") + b"x" * 8), "jpeg", (40, 60)),         # a leading APPn segment
    (jpeg(40, 60, orientation=1), "jpeg", (40, 60)), (jpeg(40, 60, orientation=3), "jpeg", (40, 60)),
    (jpeg(40, 60, orientation=6), "jpeg", (60, 40)), (jpeg(40, 60, orientation=8), "jpeg", (60, 40)),
    (jpeg(40, 60, orientation=6, big=True), "jpeg", (60, 40)), (jpeg(40, 60, orientation=5), "jpeg", (60, 40)),
    (jpeg(40, 60, orientation=2), "jpeg", (40, 60)),
    (jpeg(40, 60, orientation=6, thumb=(8, 5)), "jpeg", (60, 40)),            # the thumbnail's own frame header comes first, and is not the picture's
    (jpeg(40, 60, thumb=(8, 5)), "jpeg", (40, 60)),
    (webp("VP8 ", 30, 50), "webp", (30, 50)), (webp("VP8L", 30, 50), "webp", (30, 50)), (webp("VP8X", 300, 500), "webp", (300, 500)),
    (svg(20, 30), "svg", (20, 30)), (svg("20px", "30px"), "svg", (20, 30)), (svg(None, None, box="0 0 64 48"), "svg", (64, 48)),
    (svg("50%", "30", box="0 0 64 48"), "svg", (64, 48)), (svg(None, None), "svg", (160, 160)), (svg("1em", "2em"), "svg", (160, 160)),
    (svg(None, None, box="0 0 0 0"), "svg", (160, 160)), (svg(None, None, box="nonsense"), "svg", (160, 160))])
def test_the_size_is_read_from_the_header(data, kind, size):
    assert dimensions(kind, data) == size


@pytest.mark.parametrize("make", [lambda: png(30, 40), lambda: jpeg(30, 40, orientation=6, thumb=(8, 5)), gif, lambda: webp("VP8 "),
                                  lambda: webp("VP8L"), lambda: webp("VP8X"), svg])
def test_every_prefix_of_a_picture_parses_or_is_refused_and_never_raises(make):
    data = make()
    for n in range(0, min(len(data), 400)):
        kind = sniff(data[:n])
        if kind:
            got = dimensions(kind, data[:n])
            assert got is None or all(isinstance(v, int) for v in got)


@pytest.mark.parametrize("data", [svg("9" * 400, 30), svg(30, "9" * 400), svg(None, None, box="0 0 1e999 1e999"), svg(None, None, box="0 0 1e400 5"),
                                  svg("1" + "0" * 330, "1" + "0" * 330)])
def test_an_svg_whose_size_is_infinity_is_a_picture_error_and_not_a_crash(data, tmp_path):
    """float() of a 400-digit width or of 1e999 is infinity, and round(inf) is an OverflowError: this module raises only PictureError."""
    assert dimensions("svg", data) is None
    with pytest.raises(PictureError) as e:
        check(data)
    assert e.value.code == "broken"
    assert code(uri(data, "image/svg+xml"), tmp_path) == "broken"


# a root tag as long as the SVG cap allows (30,000 bytes), written so that a regex which tries every letter of a run as a start is quadratic
SLOW_TAGS = {"one long word": b'<svg ' + b"x" * 29000 + b">", "an unclosed value": b'<svg a="' + b"x" * 29000 + b">",
             "a long name, then many spaces": b"<svg " + b"a" * 7000 + b"=" + b" " * 20000 + b">",
             "a width of spaces": b'<svg width="1' + b" " * 29000 + b'x" height="1">'}


@pytest.mark.parametrize("name", list(SLOW_TAGS))
def test_a_long_run_of_letters_or_spaces_in_the_root_tag_is_read_in_linear_time(name):
    """Quadratic before (29,000 bytes took about 5 seconds, and a config may hold eight logos): now a few milliseconds. The limit is
    a second, a fifth of the old time, so a loaded machine does not make it fail."""
    t = time.perf_counter()
    assert check(SLOW_TAGS[name], 30_000).kind == "svg"
    assert time.perf_counter() - t < 1.0


def test_the_attribute_scan_still_reads_the_same_names():
    """The scan now starts a name only where a run of name characters starts: the sizes and the viewBox are read as before."""
    assert dimensions("svg", b'<svg xmlns:x="u" data-width="5" width="20"height = "30">') == (20, 30)
    assert dimensions("svg", b"<svg awidth='9' height='8' viewBox='0 0 64 48'>") == (64, 48)
    assert dimensions("svg", b'<svg width="1 px" height="2 ">') == (1, 2)


def test_a_picture_whose_size_cannot_be_read_is_refused(tmp_path):
    assert code(uri(png()[:12]), tmp_path) == "broken"
    assert code(uri(jpeg()[:20], "image/jpeg"), tmp_path) == "broken"
    assert code(uri(b"\xff\xd8\xff\xd9", "image/jpeg"), tmp_path) == "broken"


@pytest.mark.parametrize("w, h, want", [(0, 5, "broken"), (5, 0, "broken"), (1, 1, None), (4096, 100, None), (4097, 10, "pixels"),
                                        (10, 4097, "pixels"), (2000, 2000, None), (2001, 2000, "pixels"), (4096, 976, None), (60000, 60000, "pixels")])
def test_a_size_the_header_claims_is_checked_before_anything_is_drawn(tmp_path, w, h, want):
    """A 1 KB PNG can declare a canvas of 60000 x 60000. MAX_PIXELS is 4,000,000, MAX_SIDE is 4096."""
    ref = uri(png_header(w, h))
    if want:
        assert code(ref, tmp_path) == want
    else:
        assert load(ref, tmp_path).width == w


def test_the_pixel_limits_are_exact():
    assert (pictures.MAX_SIDE, pictures.MAX_PIXELS) == (4096, 4_000_000)


# ---------------------------------------------------------------- data: URIs

def test_a_data_uri_comes_back_in_our_own_base64(tmp_path):
    data = png(8, 6)
    pic = load(uri(data), tmp_path)
    assert pic == Picture("png", data, 8, 6) and pic.uri == uri(data)
    assert base64.b64decode(pic.uri.split(",", 1)[1]) == data         # the page gets exactly the bytes of the file


def test_whitespace_and_line_continuations_in_a_data_uri_are_removed(tmp_path):
    ref = uri(png(8, 6))
    head, payload = ref.split(",", 1)
    wrapped = head + "," + "\n".join(payload[i:i + 76] for i in range(0, len(payload), 76))
    assert load(wrapped, tmp_path).uri == ref
    assert load("  " + ref.replace(",", ", \t") + "  \n", tmp_path).uri == ref


@pytest.mark.parametrize("ref, want", [
    ("data:image/png;base64,@@@@", "base64"), ("data:image/png;base64," + "A" * 5, "base64"), ("data:image/png,AAAA", "base64"),
    ("data:image/png;base64", "base64"), ("data:image/svg+xml,%3Csvg%20width%3D%2210%22%3E", "base64"),
    ("data:text/html;base64,PGh0bWw+", "mime"), ("data:application/octet-stream;base64,AAAA", "mime"), ("data:;base64,AAAA", "mime"),
    ("data:image/png;base64,", "empty"), ("data:image/png;base64,iVBORw0KGgo=", "broken")])
def test_a_data_uri_that_is_not_one_of_ours_is_refused_by_a_code(tmp_path, ref, want):
    assert code(ref, tmp_path) == want


def test_a_declared_type_that_lies_is_a_mime_error(tmp_path):
    assert code(uri(png(), "image/jpeg"), tmp_path) == "mime"
    assert code(uri(jpeg(), "image/png"), tmp_path) == "mime"
    assert load(uri(jpeg(), "image/jpg"), tmp_path).kind == "jpeg"           # the common misspelling is the same type
    assert load(uri(png(), "IMAGE/PNG"), tmp_path).kind == "png"
    assert code(uri(b"<html>" + b"x" * 20, "image/png"), tmp_path) == "type"


def test_the_length_of_the_payload_is_checked_before_it_is_decoded(tmp_path, monkeypatch):
    monkeypatch.setattr(pictures.base64, "b64decode", lambda *a, **k: (_ for _ in ()).throw(AssertionError("decoded")))
    assert code("data:image/png;base64," + "A" * 100_000, tmp_path) == "big"


@pytest.mark.parametrize("hostile", ['"onload="x', "'><script>", "a)b(c", "<>&", "\u202e", 'x"y', "javascript:alert(1)", "\x00"])
def test_nothing_hostile_survives_into_the_canonical_uri(tmp_path, hostile):
    """Whatever the config says (in the part that is ignored, or as junk the decoder skips), the page text is our base64 of the bytes."""
    data = png(4, 4)
    try:
        pic = load(uri(data) + hostile, tmp_path)
    except PictureError:
        return
    assert CANON.fullmatch(pic.uri) and pic.uri == uri(data)


def test_the_canonical_uri_has_only_safe_characters_for_every_kind(tmp_path):
    for data, mime in [(png(), "image/png"), (jpeg(), "image/jpeg"), (gif(), "image/gif"), (webp(), "image/webp"), (svg(), "image/svg+xml")]:
        assert CANON.fullmatch(load(uri(data, mime), tmp_path).uri)


def test_an_svg_is_loaded_but_one_with_a_script_is_not(tmp_path):
    assert load(uri(svg(), "image/svg+xml"), tmp_path).kind == "svg"
    assert code(uri(svg(extra="<script/>"), "image/svg+xml"), tmp_path) == "type"
    assert code(uri(svg() + b" " * 40_000, "image/svg+xml"), tmp_path) == "big"           # SVG text is capped at 30,000 bytes


# ---------------------------------------------------------------- paths

def test_an_absolute_path_is_outside_even_when_the_file_is_inside_the_config_folder(tmp_path):
    """Reproduced by mutation: making the leading-slash check legal still passed, because the later is_relative_to test answers "outside" for a path
    elsewhere; for a file that IS inside the folder only the early check says no."""
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "a.png").write_bytes(png(10, 10))
    assert load("pics/a.png", tmp_path).kind == "png"
    for ref in (str(tmp_path / "pics" / "a.png"), "/" + str(tmp_path / "pics" / "a.png").lstrip("/"), "~/" + "pics/a.png"):
        assert code(ref, tmp_path) == "outside", ref


def test_a_relative_path_is_read_from_the_folder_of_the_config(tmp_path, monkeypatch):
    conf = tmp_path / "conf"
    (conf / "pics").mkdir(parents=True)
    (conf / "pics" / "a.png").write_bytes(png(5, 6))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "pics").mkdir()
    (elsewhere / "pics" / "a.png").write_bytes(png(50, 60))
    monkeypatch.chdir(elsewhere)                                         # the working directory is not the base
    for ref in ("pics/a.png", "./pics/a.png", "pics\\a.png", "pics/./a.png", " pics/a.png "):
        assert (load(ref, conf).width, load(ref, conf).height) == (5, 6), ref


@pytest.mark.parametrize("ref, want", [
    ("../x.png", "outside"), ("a/../../b.png", "outside"), ("..", "outside"), ("..\\x.png", "outside"), ("/etc/hosts", "outside"),
    ("~/x.png", "outside"), ("~", "outside"),
    ("//host/x.png", "url"), ("\\\\host\\x.png", "url"), ("C:/x.png", "url"), ("C:\\x.png", "url"), ("file:///etc/hosts", "url"),
    ("http://x/y.png", "url"), ("https://x/y.png", "url"), ("ftp://x/y.png", "url"), ("a://b", "url"),
    ("", "empty"), ("   ", "empty"), ("a\x00b.png", "missing"), ("a\nb.png", "missing"), ("x" * 300 + ".png", "missing"),
    ("nope.png", "missing"), ("sub", "missing"), (5, "missing"), (None, "missing"), (["a.png"], "missing")])
def test_a_path_table(tmp_path, ref, want):
    (tmp_path / "sub").mkdir()
    assert code(ref, tmp_path) == want


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symlinks here")
def test_a_symlink_that_points_out_is_refused_and_one_that_stays_in_is_fine(tmp_path):
    base = tmp_path / "conf"
    base.mkdir()
    outside = tmp_path / "secret.png"
    outside.write_bytes(png(5, 5))
    (base / "inside.png").write_bytes(png(6, 6))
    try:
        os.symlink(outside, base / "out.png")
        os.symlink(tmp_path, base / "home")
        os.symlink("/etc/hosts", base / "hosts.png")
        os.symlink(base / "inside.png", base / "alias.png")
    except OSError:
        pytest.skip("no permission to make symlinks")
    assert code("out.png", base) == "outside"
    assert code("home/secret.png", base) == "outside"
    assert code("hosts.png", base) == "outside"
    assert load("alias.png", base).width == 6


def test_a_prefix_of_the_folder_is_not_the_folder(tmp_path):
    """is_relative_to after resolve(), not a string prefix: /tmp/conf-evil is not inside /tmp/conf."""
    (tmp_path / "conf").mkdir()
    (tmp_path / "conf-evil").mkdir()
    (tmp_path / "conf-evil" / "x.png").write_bytes(png())
    try:
        os.symlink(tmp_path / "conf-evil", tmp_path / "conf" / "link")
    except (OSError, AttributeError):
        pytest.skip("no symlinks")
    assert code("link/x.png", tmp_path / "conf") == "outside"


def test_the_size_of_a_file_is_asked_before_one_byte_is_read(tmp_path, monkeypatch):
    (tmp_path / "ok.png").write_bytes(png(40, 40).ljust(MAX_BYTES, b"\0"))
    (tmp_path / "big.png").write_bytes(png(40, 40).ljust(MAX_BYTES + 1, b"\0"))
    assert load("ok.png", tmp_path).width == 40                          # exactly MAX_BYTES is fine
    real_open = open

    def no_read(path, *a, **k):
        if str(path).endswith("big.png"):
            raise AssertionError("the file was opened")
        return real_open(path, *a, **k)
    monkeypatch.setattr("builtins.open", no_read)
    assert code("big.png", tmp_path) == "big"


def test_a_file_is_never_read_whole(tmp_path):
    """A 30 MB file is refused by its size; one that grows after the stat is cut at limit + 1 bytes."""
    path = tmp_path / "huge.png"
    with open(path, "wb") as f:
        f.truncate(30_000_000)                                           # sparse: costs no disk
    assert code("huge.png", tmp_path) == "big"


def test_the_limit_is_the_callers(tmp_path):
    (tmp_path / "a.png").write_bytes(png(30, 30))
    n = len((tmp_path / "a.png").read_bytes())
    assert load("a.png", tmp_path, limit=n).width == 30
    assert code("a.png", tmp_path, limit=n - 1) == "big"
    assert code(uri(png(30, 30)), tmp_path, limit=n - 1) == "big"


def test_nothing_touches_the_network(tmp_path, monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the network was used")
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    for ref in ("http://example.com/a.png", "https://example.com/a.png", "//example.com/a.png", "file:///etc/hosts", "a.png"):
        with pytest.raises(PictureError):
            load(ref, tmp_path)
    assert load(uri(png()), tmp_path).kind == "png"


# ---------------------------------------------------------------- how big is it drawn

@pytest.mark.parametrize("w, h, factor, want", [
    (100, 150, 1.0, 100), (100, 150, 1.5, 150), (100, 150, 2.0, 200),                 # a 100 x 150 picture: 100 / 150 / 200
    (100, 150, 3.0, 200), (100, 150, 99, 200),                                          # never above twice its pixels
    (100, 400, 2.0, 90), (50, 400, 2.0, 45), (100, 400, 1.0, 90),                       # nothing taller than 360
    (400, 100, 2.0, 800), (300, 100, 1.0, 300), (64, 64, 2.0, 128), (120, 120, 1.0, 120), (1, 1, 2.0, 2), (1, 1, 1.0, 1), (160, 160, 2.0, 320)])
def test_the_widest_a_picture_is_drawn(w, h, factor, want):
    assert display_cap(Picture("png", b"", w, h), factor) == want


def test_a_picture_is_never_more_than_twice_its_size_for_any_size_and_factor():
    for w in (1, 7, 64, 100, 333, 1000, 4000):
        for h in (1, 9, 64, 150, 360, 361, 2000):
            for factor in (0.5, 1.0, 1.5, 2.0, 2.5, 10):
                cap = display_cap(Picture("png", b"", w, h), factor)
                assert cap <= 2 * w + 0.5 and cap == 1 or (cap - .5) * h / w <= 360, (w, h, factor, cap)       # a width is at least one pixel and is rounded to a whole one: that is the slack


def test_max_width_can_cut_it_further():
    assert display_cap(Picture("png", b"", 100, 150), 2.0, max_w=120) == 120
