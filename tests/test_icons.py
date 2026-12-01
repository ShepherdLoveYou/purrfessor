"""Inline icons: the table in purrfessor/icons.py is what the code asks for, an unknown name fails at once, the page carries no
icon font, and scripts/gen_icons.py writes the table the way the tests expect. The generator runs here on a tiny made-up
package, so no network is needed. 内联图标：表里正好是代码用到的图标，写错名字立刻报错，页面里没有图标字体；生成脚本用一个小的假包测试，不需要网络。"""
from __future__ import annotations

import importlib.util
import io
import re
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from conftest import pt

from purrfessor.icons import ICONS
from purrfessor.render import icon

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("gen_icons", ROOT / "scripts" / "gen_icons.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)


def test_the_table_holds_exactly_the_icons_the_code_and_the_page_ask_for():
    """A missing one would be a KeyError at build time; an extra one is bytes in the repo for nothing. Both are found by reading
    the code, which is what scripts/gen_icons.py does: run it again after changing an icon."""
    used = gen.used_names()
    assert used - set(ICONS) == set(), "missing: run scripts/gen_icons.py"
    assert set(ICONS) - used == set(), "no longer used: run scripts/gen_icons.py"
    assert len(used) >= 30


def test_an_unknown_icon_name_fails_loudly():
    with pytest.raises(KeyError, match="no icon called 'chek'"):
        icon("chek")


def test_an_icon_is_an_inline_svg_that_the_page_css_sizes_and_colours():
    svg = icon("check", "me-1")
    assert svg == f'<svg class="ti ti-check me-1" viewBox="0 0 24 24" aria-hidden="true">{ICONS["check"]}</svg>'
    assert icon("check").startswith('<svg class="ti ti-check" ')           # no class given: no stray space
    ET.fromstring(svg)                                                       # well-formed
    css = (ROOT / "purrfessor" / "templates" / "page.html").read_text(encoding="utf-8")
    rule = re.search(r"svg\.ti \{([^}]*)\}", css).group(1)
    for part in ("width: 1em", "height: 1em", "stroke: currentColor", "stroke-width: 2", "fill: none"):
        assert part in rule, part


def test_the_table_has_only_plain_drawing_elements():
    """The data is put into the page as it is: shapes with their geometry, nothing that runs or points elsewhere."""
    for name, inner in ICONS.items():
        root = ET.fromstring(f"<g>{inner}</g>")
        assert len(root) and all(el.tag in gen.SHAPES for el in root), name
        assert all(set(el.attrib) <= {"d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "points", "x1", "x2", "y1", "y2"}
                   for el in root), name


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_built_page_has_no_icon_font_and_every_icon_is_inline(build, lang):
    page = build(pt("2026-10-09 12:00"), lang=lang)
    assert "tabler-icons" not in page.html and "icons-webfont" not in page.html
    assert not re.search(r"<i class=\"ti\b", page.html)
    assert len(re.findall(r'<svg class="ti ti-[a-z0-9-]+', page.html)) >= 20         # the nav, the stat cards, the headings…
    assert not re.search(r"\{\{icon:|\{icon\(", page.html)                           # every placeholder was filled


def test_the_page_script_and_markup_icons_are_in_the_table():
    """{{icon:name}} in the template and icon("name") in its script: the same scan finds both."""
    names, bad = gen.page_names()
    assert names <= set(ICONS) and not bad


# ---------------------------------------------------------------- the scan

def test_the_scan_finds_calls_with_a_literal_name_and_reports_the_others(tmp_path):
    py = tmp_path / "x.py"
    py.write_text('from r import icon\nA = icon("check")\nB = f"{icon(\'plus\', \'me-1\')}"\ndef icon(name): pass\n'
                  'name = "sun"\nC = icon(name)\nD = icon("a" + "b")\nE = icon()\n', encoding="utf-8")
    gen.ROOT = tmp_path                      # the report names files relative to the repository
    try:
        found, bad = gen.python_names(py)
    finally:
        gen.ROOT = ROOT
    assert found == {"check", "plus"} and [b.split(":")[1] for b in bad] == ["6", "7", "8"]


def test_the_scan_of_the_page_reads_the_script_and_the_placeholders_but_not_a_function_definition(tmp_path):
    html = tmp_path / "page.html"
    html.write_text('<i>{{icon:history}}</i><script>function icon(name, cls) {}\nvar a = icon("clock", "x") + icon(\'flag\');'
                    '\nvar b = icon(kind);</script>', encoding="utf-8")
    gen.ROOT = tmp_path
    try:
        found, bad = gen.page_names(html)
    finally:
        gen.ROOT = ROOT
    assert found == {"history", "clock", "flag"}       # either kind of quote
    assert len(bad) == 1 and "icon(kind)" in bad[0]


# ---------------------------------------------------------------- the generator, on a made-up package

SVG = """<svg
  xmlns="http://www.w3.org/2000/svg"
  width="24"
  height="24"
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="2"
  stroke-linecap="round"
  stroke-linejoin="round"
  class="icon icon-tabler icons-tabler-outline icon-tabler-{name}"
>
  <path stroke="none" d="M0 0h24v24H0z" fill="none" />
  {shapes}
</svg>
"""


def package(tmp_path: Path, icons: dict[str, str], version: str = None) -> Path:
    version = version or gen.VERSION
    files = {"LICENSE": "MIT License\n\nCopyright (c) Someone\n", "package.json": f'{{\n  "version": "{version}"\n}}'}
    files.update({f"icons/outline/{n}.svg": SVG.format(name=n, shapes=shapes) for n, shapes in icons.items()})
    path = tmp_path / "icons.tgz"
    with tarfile.open(path, "w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"package/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def test_the_generator_keeps_the_drawing_and_drops_the_invisible_box(tmp_path):
    tar = package(tmp_path, {"check": '<path d="M5 12l5 5l10 -10" />', "plus": '<path d="M12 5l0 14" />\n  <path d="M5 12l14 0" />'})
    text = gen.generate(tar, {"check", "plus"})
    scope: dict = {}
    exec(text, scope)                                                   # a module that imports
    assert scope["ICONS"] == {"check": '<path d="M5 12l5 5l10 -10"/>', "plus": '<path d="M12 5l0 14"/><path d="M5 12l14 0"/>'}
    assert scope["VERSION"] == gen.VERSION and "Copyright (c) Someone" in text            # the licence travels with the data
    assert list(scope["ICONS"]) == sorted(scope["ICONS"])                                 # a stable order: a small diff on upgrade


def test_the_generator_stops_on_an_icon_the_package_does_not_have(tmp_path):
    with pytest.raises(SystemExit, match="no outline icon called 'chek'"):
        gen.generate(package(tmp_path, {"check": "<path d='M0 0'/>"}), {"chek"})


def test_the_generator_stops_on_a_package_of_another_version(tmp_path):
    with pytest.raises(AssertionError, match="is not @tabler/icons"):
        gen.generate(package(tmp_path, {"check": "<path d='M0 0'/>"}, version="0.0.1"), {"check"})


@pytest.mark.parametrize("shapes, why", [("<script>alert(1)</script>", "unexpected elements"),
                                         ("<g><path d='M0 0'/></g>", "unexpected elements"), ("", "unexpected elements")])
def test_the_generator_refuses_anything_but_plain_shapes(tmp_path, shapes, why):
    with pytest.raises(AssertionError, match=why):
        gen.generate(package(tmp_path, {"check": shapes}), {"check"})


def test_the_generator_refuses_an_icon_whose_stroke_the_page_css_does_not_give(tmp_path):
    """The page CSS gives every icon stroke-width 2 and round caps; an icon drawn otherwise would look wrong, not fail."""
    tar = package(tmp_path, {"check": "<path d='M0 0'/>"})
    bad = tmp_path / "bad.tgz"
    with tarfile.open(tar) as src, tarfile.open(bad, "w:gz") as out:
        for m in src.getmembers():
            data = src.extractfile(m).read().replace(b'stroke-width="2"', b'stroke-width="1.5"')
            m.size = len(data)
            out.addfile(m, io.BytesIO(data))
    with pytest.raises(AssertionError, match='stroke-width="2"'):
        gen.generate(bad, {"check"})
