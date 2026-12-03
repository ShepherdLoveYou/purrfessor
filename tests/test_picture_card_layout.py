"""The picture card in a browser: a full row in the cat's place, every picture at most twice its own pixels and 360 px tall whatever its shape,
no sideways scrolling, an arrow that turns down when the card is narrow, the badges inside their frames, dark mode dimming the picture only, and
the swap with the cat in the themes it is limited to (the whole matrix of widths, schemes and languages is in test_one_meme.py). The hermetic
tests give the page a stand-in for the few Tabler rules they need (the grid, the card), so they run in the deploy's gate; the ones marked
needs_cdn use Tabler's real CSS.
浏览器里的图片卡片：在猫猫的位置上占一整行；每张图最多按原始像素的两倍显示、不高于 360 像素；不会左右滚动；卡片窄时箭头改成朝下；
角标在图片框里面；深色模式只压暗图片；以及在限定的主题里和猫猫交换（各种宽度、深浅色、语言的完整组合在 test_one_meme.py）。不带 needs_cdn 的测试用几条
自己写的样式代替 Tabler 的栅格和卡片，所以能在部署闸门里跑。"""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from browser import PLAIN, needs_cdn, needs_chrome, run_page
from conftest import FakeCanvas, item, pt
from pics import png, svg, uri
from test_dark_mode import FAKE_SCHEME
from test_picture_card import AFTER, BEFORE, FULL, conf, toml_of

NOW = pt("2026-10-09 12:00")
# The few Tabler rules these tests need, written out: the row and its full-width children, and a card that can shrink
GRID = (".row{display:flex;flex-wrap:wrap;margin:0 -8px}.row>*{flex-shrink:0;width:100%;max-width:100%;padding:0 8px;margin-top:16px}"
        ".col-12{flex:0 0 auto;width:100%}"
        ".card{display:flex;flex-direction:column;min-width:0;border:1px solid #ddd;position:relative}.card-body{flex:1 1 auto;padding:20px}"
        "*,*::before,*::after{box-sizing:border-box}body{margin:0}")

RECTS = r"""(function () {
  function rect(el) { var b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }
  var cat = document.getElementById('meme') && document.getElementById('meme').closest('.card'), pc = document.getElementById('pcard'), col = document.getElementById('pcard-col');
  var catCol = document.getElementById('meme') && document.getElementById('meme').closest('.col-12');
  return { cat: cat && rect(cat), pc: pc && rect(pc), vw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth,
           pcDisplay: col && getComputedStyle(col).display, catDisplay: catCol && getComputedStyle(catCol).display, catWidth: catCol && catCol.getBoundingClientRect().width,
           pcWidth: col && col.getBoundingClientRect().width, rowWidth: document.querySelector('.row-cards').getBoundingClientRect().width };
})()"""
IMGS = r"""[].map.call(document.querySelectorAll('.pc-img'), function (i) { var b = i.getBoundingClientRect(), f = i.parentElement.getBoundingClientRect();
  return { w: b.width, h: b.height, nw: +i.getAttribute('width'), nh: +i.getAttribute('height'), inside: b.left >= f.left - .5 && b.right <= f.right + .5 }; })"""


def page_of(build, card, lang="en", features="", config=None):
    return build(NOW, config=config or conf(card, features=features), lang=lang)


# ---------------------------------------------------------------- where it sits

@needs_chrome
@pytest.mark.parametrize("width", [360, 768, 1280])
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_card_for_every_theme_is_one_full_row_in_the_cats_place_and_there_is_no_cat(build, tmp_path, lang, width):
    got = run_page(page_of(build, FULL, lang), tmp_path, NOW, RECTS, size=(width, 900), css=GRID)
    assert got["cat"] is None and got["pcDisplay"] == "block" and abs(got["pcWidth"] - got["rowWidth"]) <= 1, got   # the whole row, like the cat's column
    assert got["sw"] == got["vw"]


@needs_chrome
def test_a_card_alone_is_a_whole_row_and_the_cat_alone_is_as_it_was(build, tmp_path):
    lone = run_page(page_of(build, FULL, features="meme = false"), tmp_path / "a", NOW, RECTS, size=(1280, 900), css=GRID)
    assert lone["cat"] is None and abs(lone["pcWidth"] - lone["rowWidth"]) <= 1
    cat = run_page(page_of(build, None), tmp_path / "b", NOW, RECTS, size=(1280, 900), css=GRID)
    assert cat["pc"] is None and abs(cat["catWidth"] - cat["rowWidth"]) <= 1


@needs_chrome
def test_the_card_and_the_cat_keep_the_order_with_the_todo_and_the_next_deadline_working(build, tmp_path):
    canvas = FakeCanvas(planner=[item(1, 1001, "First", NOW + timedelta(hours=2)), item(2, 1001, "Second", NOW + timedelta(hours=30))])
    probe = ("({next: document.querySelector('#next-due .next-title').textContent, checked: document.querySelector('.tick').checked, order: [].map.call("
             "document.querySelectorAll('#next-due, #meme, #pcard, #todo'), function (e) { return e.id; }), counter: document.querySelector('[data-stat=due_3d]').textContent})")
    page = build(NOW, canvas, config=PLAIN + toml_of(FULL, "picture_card"), lang="en")                       # for every theme: no cat
    got = run_page(page, tmp_path / "a", NOW, probe, steps=[(1500, "document.querySelector('.tick').click()")], css=GRID)
    assert got == {"next": "Second", "checked": True, "order": ["next-due", "pcard", "todo"], "counter": "1"}
    page = build(NOW, canvas, config=PLAIN + toml_of({**FULL, "themes": ["honey"]}, "picture_card"), lang="en")     # limited: both are in the page, in this order
    got = run_page(page, tmp_path / "b", NOW, probe, steps=[(1500, "document.querySelector('.tick').click()")], css=GRID)
    assert got == {"next": "Second", "checked": True, "order": ["next-due", "meme", "pcard", "todo"], "counter": "1"}


# ---------------------------------------------------------------- the size of a picture

SHAPES = {"tall": uri(png(100, 150)), "tall 108": uri(png(108, 144)), "square": uri(png(120, 120)), "wide": uri(png(300, 100)), "very tall": uri(png(100, 400)), "one pixel": uri(png(1, 1)),
          "svg without a size": "data:image/svg+xml;base64," + __import__("base64").b64encode(svg(None, None)).decode()}


@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 360, 768, 1280])
@pytest.mark.parametrize("shape", list(SHAPES))
def test_a_picture_is_never_drawn_above_twice_its_pixels_or_360_px_tall_and_never_stretched(build, tmp_path, shape, width, lang):
    card = {"before": {"image": SHAPES[shape], "size": "large", "badge": "A"}, "after": {"image": SHAPES[shape], "size": "large"},
            "arrow": {"title": "Practice", "note": "n"}}
    for key in ("a", "b"):
        got = run_page(page_of(build, card, lang) if key == "a" else page_of(build, {"before": card["before"]}, lang),
                       tmp_path / key, NOW, IMGS, size=(width, 900), css=GRID)
        assert got, shape
        for i in got:
            assert i["w"] <= 2 * i["nw"] + .5 and i["h"] <= 360.5 + 2, (shape, width, i)                       # the cap is on the picture, not on its box
            assert i["inside"] and abs(i["w"] / i["h"] - i["nw"] / i["nh"]) / (i["nw"] / i["nh"]) < .01 or i["nw"] == 1, (shape, width, i)


@needs_chrome
@pytest.mark.parametrize("size, want", [("small", 100), ("normal", 150), ("large", 200)])
def test_a_100_px_picture_alone_in_a_wide_card_is_drawn_at_exactly_its_cap(build, tmp_path, size, want):
    """1x, 1.5x and 2x of its own pixels: a 1.9x or a 2.1x implementation fails here."""
    got = run_page(page_of(build, {"before": {"image": BEFORE, "size": size}}, features="meme = false"), tmp_path, NOW, IMGS, size=(1280, 900), css=GRID)
    assert len(got) == 1 and abs(got[0]["w"] - want) <= .5 and abs(got[0]["h"] - want * 1.5) <= .5, got


# ---------------------------------------------------------------- the card inside

LONG = {"title": "题" * 30 + " " + "A title of sixty characters that goes on and on and on", "before": {"image": BEFORE, "caption": "c" * 40 + "说" * 40, "badge": "A1"},
        "after": {"image": AFTER, "caption": "Unbroken" * 5}, "arrow": {"title": "Unbroken" * 7, "note": "n" * 40 + "\n" + "说" * 40}, "footer": {"image": "before", "text": "w" * 40 + "说" * 30}}


@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 360, 390, 768, 1280])
def test_nothing_makes_the_page_scroll_sideways_with_a_long_title_and_a_long_unbroken_word(build, tmp_path, width, lang):
    got = run_page(page_of(build, LONG, lang), tmp_path, NOW, RECTS, size=(width, 900), css=GRID)
    assert got["sw"] == got["vw"], got


ROW = r"""(function () {
  function rect(el) { var b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }
  var figs = [].map.call(document.querySelectorAll('.pc-fig'), rect), arrow = document.querySelector('.pc-arrow'), line = getComputedStyle(document.querySelector('.pc-arrow-line'));
  return { figs: figs, arrow: rect(arrow), dir: line.flexDirection, cols: getComputedStyle(document.querySelector('.pc-row')).gridTemplateColumns.split(' ').length,
           head: getComputedStyle(document.querySelector('.pc-head')).transform, remPx: parseFloat(getComputedStyle(document.documentElement).fontSize) };
})()"""


@needs_chrome
@pytest.mark.parametrize("width", [360, 390, 768, 1280])
def test_in_a_row_the_two_pictures_and_the_arrow_do_not_overlap_and_the_arrow_has_room(build, tmp_path, width):
    got = run_page(page_of(build, FULL), tmp_path, NOW, ROW, size=(width, 900), css=GRID)
    (a, b), arrow = got["figs"], got["arrow"]
    assert got["cols"] == 3 and got["dir"] == "row"
    assert a[2] <= arrow[0] + .5 and arrow[2] <= b[0] + .5, got                                             # left to right: picture, arrow, picture
    assert arrow[2] - arrow[0] >= 5 * got["remPx"] - .5, got                                                # at least 5rem for the arrow
    assert abs((a[1] + a[3]) / 2 - (arrow[1] + arrow[3]) / 2) < 120 and b[0] > a[2]


@needs_chrome
def test_a_card_under_15rem_wide_stacks_its_pictures_and_the_arrow_points_down(build, tmp_path):
    """The container query turns the row into a column when the card's content is under 15rem (240 px). The stand-in's card is the screen minus about
    81 px, so a 300 px screen gives 219 px and a 340 px one gives 259 px and keeps the row."""
    got = run_page(page_of(build, FULL, features="meme = false"), tmp_path, NOW, ROW, size=(300, 900), css=GRID)
    assert got["cols"] == 1 and got["dir"] == "column" and "matrix" in got["head"], got
    (a, b), arrow = got["figs"], got["arrow"]
    assert a[3] <= arrow[1] + .5 and arrow[3] <= b[1] + .5                                                  # top to bottom
    for width in (340, 700):
        wide = run_page(page_of(build, FULL, features="meme = false"), tmp_path / f"w{width}", NOW, ROW, size=(width, 900), css=GRID)
        assert wide["cols"] == 3 and wide["dir"] == "row", (width, wide)


@needs_chrome
def test_a_wide_picture_stacks_the_card_at_any_width(build, tmp_path):
    card = {"before": {"image": uri(png(300, 100))}, "after": {"image": AFTER}, "arrow": {"title": "x"}}
    got = run_page(page_of(build, card, features="meme = false"), tmp_path, NOW, ROW, size=(1280, 900), css=GRID)
    assert got["cols"] == 1 and got["dir"] == "column"


BADGES = r"""[].map.call(document.querySelectorAll('.pc-frame'), function (f) { var b = f.querySelector('.pc-badge'), fb = f.getBoundingClientRect();
  if (!b) return null; var r = b.getBoundingClientRect(); return { l: r.left >= fb.left, r: r.right <= fb.right, t: r.top >= fb.top, b: r.bottom <= fb.bottom, w: r.width, h: r.height,
  cx: (r.left + r.right) / 2 - (fb.left + fb.right) / 2, cy: (r.top + r.bottom) / 2 - (fb.top + fb.bottom) / 2 }; })"""


@needs_chrome
@pytest.mark.parametrize("corner, sx, sy", [("top-left", -1, -1), ("top-right", 1, -1), ("bottom-left", -1, 1), ("bottom-right", 1, 1)])
def test_a_badge_is_a_round_label_inside_its_frame_in_the_corner_it_was_given(build, tmp_path, corner, sx, sy):
    card = {"before": {"image": BEFORE, "badge": "A1", "corner": corner, "size": "large"}, "footer": {"image": "before", "text": "x"}}
    got = run_page(page_of(build, card, features="meme = false"), tmp_path, NOW, BADGES, size=(800, 900), css=GRID)
    assert len(got) == 2
    for b in got:
        assert b["l"] and b["r"] and b["t"] and b["b"], (corner, b)
        assert b["cx"] * sx > 0 and b["cy"] * sy > 0, (corner, b)
        assert b["h"] >= 14 and abs(b["w"] - b["h"]) < b["h"]                                              # a pill or a circle, not a stretched box


DIM = r"""(function () { var s = function (q) { var e = document.querySelector(q); return e ? getComputedStyle(e) : { filter: null }; };
  var meme = document.querySelector('.meme'), box = meme && meme.getBoundingClientRect();
  return { img: s('.pc-img').filter, badge: s('.pc-badge').filter, cap: s('.pc-cap').filter, title: s('.pc-title').filter, cat: s('.meme').filter,
           ratio: box && box.width / box.height }; })()"""


@needs_chrome
@pytest.mark.parametrize("dark", [False, True])
def test_dark_mode_dims_the_picture_and_not_the_words_or_the_badge_and_the_cat_is_untouched(build, tmp_path, dark):
    init = FAKE_SCHEME.replace("__dark = false", f"__dark = {str(dark).lower()}")
    with_card = run_page(page_of(build, FULL), tmp_path / "a", NOW, DIM, size=(1280, 900), css=GRID, init=init)             # for every theme: the card, no cat
    assert (with_card["img"] != "none") == dark and with_card["badge"] == with_card["cap"] == with_card["title"] == "none" and with_card["cat"] is None
    assert ("brightness(0.85)" in with_card["img"]) == dark
    shared = run_page(page_of(build, {**FULL, "themes": ["honey"]}), tmp_path / "b", NOW, DIM, size=(1280, 900), css=GRID, init=init)   # the default theme: the cat
    without = run_page(page_of(build, None), tmp_path / "c", NOW, DIM, size=(1280, 900), css=GRID, init=init)
    assert shared["cat"] == without["cat"] and (shared["cat"] != "none") == dark                                              # the cat's own filter, as it was
    assert abs(shared["ratio"] - 1170 / 792) < .01 and abs(without["ratio"] - 1170 / 792) < .01                               # and its own shape
    assert (shared["img"] != "none") == dark                                                                                  # the hidden card has its own rule too


# ---------------------------------------------------------------- the card in its full row (the geometry of section 2 of the spec)

TALL, SQUARE, WIDE = uri(png(108, 144)), uri(png(120, 120)), uri(png(300, 100))
SHORT_TEXTS = {"title": "Study plan", "arrow": {"title": "Practice", "note": "two hours a day"}, "footer": {"image": "before", "text": "Quiz average 62 to 88"}}
LONG_TEXTS = {"title": "A title of eighty characters that goes on and on and on and on and on and on and on",
              "arrow": {"title": "Unbroken" * 7, "note": "n" * 40 + "\n" + "Consolidation" * 4}, "footer": {"image": "before", "text": "w" * 60 + " " + "x" * 90}}
VARIANTS = {
    "one tall": {"before": {"image": TALL, "caption": "Week 1", "badge": "A1"}, **SHORT_TEXTS},
    "one square, long texts": {"after": {"image": SQUARE, "caption": "c" * 100}, **LONG_TEXTS},
    "one wide": {"before": {"image": WIDE, "caption": "Week 1"}, **SHORT_TEXTS},
    "two tall": {"before": {"image": TALL, "caption": "Week 1", "badge": "A1"}, "after": {"image": TALL, "caption": "Week 10", "badge": "B2", "size": "large"}, **SHORT_TEXTS},
    "two tall, long texts": {"before": {"image": TALL, "caption": "c" * 60}, "after": {"image": TALL, "caption": "Unbroken" * 7}, **LONG_TEXTS},
    "two square": {"before": {"image": SQUARE}, "after": {"image": SQUARE, "caption": "Week 10"}, **SHORT_TEXTS},
    "tall and wide, long texts": {"before": {"image": TALL, "caption": "说" * 60}, "after": {"image": WIDE, "caption": "Week 10"}, **LONG_TEXTS},
}
GEO = r"""(function () {
  function rect(el) { var b = el.getBoundingClientRect(); return { l: b.left, t: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height }; }
  var root = parseFloat(getComputedStyle(document.documentElement).fontSize), pc = document.querySelector('.pc'), card = document.getElementById('pcard'), body = pc.parentElement;
  var bs = getComputedStyle(body), inner = { l: rect(body).l + parseFloat(bs.paddingLeft), r: rect(body).r - parseFloat(bs.paddingRight) };
  var imgs = [].map.call(document.querySelectorAll('.pc-fig .pc-img'), function (i) { var b = i.getBoundingClientRect(); return { w: b.width, h: b.height, nw: +i.getAttribute('width'), nh: +i.getAttribute('height') }; });
  var frames = [].map.call(document.querySelectorAll('.pc-frame'), function (f) { var c = getComputedStyle(f); return { radius: parseFloat(c.borderTopLeftRadius), overflow: c.overflow }; });
  var arrow = document.querySelector('.pc-arrow'), line = document.querySelector('.pc-arrow-line'), note = document.querySelector('.pc-arrow-note');
  var mini = document.querySelector('.pc-mini'), text = document.querySelector('.pc-foot-text'), foot = document.querySelector('.pc-foot');
  var word = note && note.textContent.trim() === 'Consolidation' ? (function () { var r = document.createRange(), n = note.firstChild;
    r.setStart(n, 0); r.setEnd(n, 13); return r.getClientRects().length; })() : null;
  var nat = note && note.textContent.trim() === 'Consolidation' ? (function () { var s = document.createElement('span'); s.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap';
    s.textContent = 'Consolidation'; note.appendChild(s); var w = s.getBoundingClientRect().width; note.removeChild(s); return w; })() : null;      // its width on one line, in this font
  return { vw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth, rem: root, pc: rect(pc), card: rect(card), inner: inner, imgs: imgs, frames: frames,
    arrow: arrow && rect(arrow), dir: line && getComputedStyle(line).flexDirection, noteLines: note ? Math.round(note.getBoundingClientRect().height / parseFloat(getComputedStyle(note).lineHeight)) : null, wordRects: word, natural: nat,
    mini: mini && rect(mini), text: text && rect(text), foot: foot && rect(foot) };
})()"""


def check_geometry(got, width, name=""):
    assert got["sw"] == got["vw"], (name, "sideways scroll", got["sw"], got["vw"])
    assert got["pc"]["w"] <= 560.5, (name, got["pc"])                                                           # the cat picture's own width
    assert abs((got["pc"]["l"] - got["inner"]["l"]) - (got["inner"]["r"] - got["pc"]["r"])) <= 1.5, (name, got["pc"], got["inner"])    # centred in the card
    for i in got["imgs"]:
        assert i["w"] <= 2 * i["nw"] + .5 and i["h"] <= 360.5, (name, i)                                       # never above twice its pixels, never above 360 px tall
        assert abs(i["w"] / i["h"] - i["nw"] / i["nh"]) / (i["nw"] / i["nh"]) < .01, (name, i)                  # never stretched
    assert got["frames"] and all(f["radius"] >= 8 and f["overflow"] == "hidden" for f in got["frames"]), got["frames"]      # rounded boxes


@needs_chrome
@pytest.mark.parametrize("width", [320, 360, 768, 1280])
@pytest.mark.parametrize("name", list(VARIANTS))
def test_the_card_is_at_most_560_px_centred_rounded_never_stretched_and_never_scrolls_sideways(build, tmp_path, name, width):
    got = run_page(page_of(build, VARIANTS[name]), tmp_path, NOW, GEO, size=(width, 900), css=GRID)
    check_geometry(got, width, name)
    two = name.startswith("two") or name.startswith("tall and")
    if two and width >= 768 and "wide" not in name:
        assert got["pc"]["w"] > 540 and got["card"]["w"] > 560, got                                              # the card box is the row; its content the cat's 560


@needs_chrome
@pytest.mark.parametrize("root_px", [16, 20])
@pytest.mark.parametrize("width", [320, 360])
def test_a_larger_root_font_size_does_not_make_the_page_scroll_sideways(build, tmp_path, width, root_px):
    got = run_page(page_of(build, VARIANTS["two tall, long texts"]), tmp_path, NOW, GEO, size=(width, 900), css=GRID,
                   steps=[(200, f"document.documentElement.style.fontSize = '{root_px}px'")])
    assert got["rem"] == root_px and got["sw"] == got["vw"], got


@needs_chrome
@pytest.mark.parametrize("width, down", [(300, True), (340, False), (360, False), (768, False), (1280, False)])
def test_the_arrow_turns_down_in_a_card_under_15rem_and_for_a_wide_picture_and_has_5rem_otherwise(build, tmp_path, width, down):
    got = run_page(page_of(build, VARIANTS["two tall"]), tmp_path, NOW, GEO, size=(width, 900), css=GRID + ".card-body{padding:20px}")
    assert (got["dir"] == "column") == down, got
    if not down:
        assert got["arrow"]["w"] >= 5 * got["rem"] - .5, got
        assert got["arrow"]["w"] <= 8.5 * got["rem"] + .5
    wide = run_page(page_of(build, VARIANTS["tall and wide, long texts"]), tmp_path / "w", NOW, GEO, size=(width, 900), css=GRID)
    assert wide["dir"] == "column"                                                                                # a wide picture stacks the card at every width


# The stand-in page sets no font, so the word below was measured in the runner's default one: with Verdana or Courier ("Consolidation" is 88 px or
# 94 px at 12 px) it broke in two and the test failed, which would have stopped every scheduled deploy on a runner whose default is wide. Now the page
# names an Arial-metric stack (the word is 73 px) and the test says what is true in any font: the column is 5rem, and a word that fits it is not broken.
FONT = 'body{font-family:Arial,"Liberation Sans","Nimbus Sans","Helvetica Neue",Helvetica,sans-serif}'


def one_line_or_too_wide(got):
    assert got["dir"] == "row" and got["arrow"]["w"] >= 5 * got["rem"] - .5, got                                  # the layout promise, in any font
    assert got["wordRects"] == 1 and got["noteLines"] == 1 or got["natural"] > got["arrow"]["w"] - .5, got        # a word that fits the column is not broken


@needs_chrome
def test_a_word_of_13_letters_in_the_note_stays_on_one_line_at_360(build, tmp_path):
    card = {**VARIANTS["two tall"], "arrow": {"title": "Practice", "note": "Consolidation"}}
    got = run_page(page_of(build, card), tmp_path, NOW, GEO, size=(360, 900), css=GRID + FONT + ".card-body{padding:20px}")
    one_line_or_too_wide(got)


@needs_chrome
@pytest.mark.parametrize("font", ["Verdana", "Courier New", "Georgia"])
def test_the_word_test_does_not_depend_on_the_font_of_the_runner(build, tmp_path, font):
    """Reproduced: forcing Verdana or Courier made the old line-count assertion fail (2 lines, 2 rects). In any font a word that fits the 5rem column stays
    whole, and one that cannot fit (Verdana, Courier) is allowed to break."""
    card = {**VARIANTS["two tall"], "arrow": {"title": "Practice", "note": "Consolidation"}}
    got = run_page(page_of(build, card), tmp_path, NOW, GEO, size=(360, 900), css=GRID + f"body{{font-family:'{font}'}}" + ".card-body{padding:20px}")
    one_line_or_too_wide(got)


@needs_chrome
@pytest.mark.parametrize("width", [360, 1280])
def test_the_footers_small_picture_and_its_line_of_text_sit_next_to_each_other_in_the_middle(build, tmp_path, width):
    """Reproduced: .pc-mini inherited the frame's auto margins, so in the flex row the picture floated left and the text was pushed to the right edge."""
    card = {**VARIANTS["two tall"], "footer": {"image": "before", "text": "Quiz average"}}
    got = run_page(page_of(build, card), tmp_path, NOW, GEO, size=(width, 900), css=GRID)
    mini, text, foot = got["mini"], got["text"], got["foot"]
    assert abs((text["l"] - mini["r"]) - .625 * got["rem"]) <= 1.5, (mini, text)                                  # a gap of .625rem
    assert abs((mini["l"] - foot["l"]) - (foot["r"] - text["r"])) <= 2, (mini, text, foot)                        # the pair is centred in its row
    assert abs(mini["w"] - 58) <= 1.5                                                                             # 56 px of picture and its 1 px border


@needs_chrome
@pytest.mark.parametrize("name, badge_frames", [("one tall", 1), ("two tall", 2), ("one square, long texts", 0)])
def test_the_badges_are_inside_their_frames_and_none_is_drawn_on_a_frame_under_56_px(build, tmp_path, name, badge_frames):
    got = run_page(page_of(build, VARIANTS[name]), tmp_path, NOW, "[].map.call(document.querySelectorAll('.pc-badge'), function (b) { var f = b.parentElement.getBoundingClientRect(), r = b.getBoundingClientRect();"
                   " return { inside: r.left >= f.left && r.right <= f.right && r.top >= f.top && r.bottom <= f.bottom, fw: f.width, w: r.width, h: r.height, mini: b.classList.contains('pc-mini-badge'), fs: getComputedStyle(b).fontSize }; })",
                   size=(1280, 900), css=GRID)
    assert len([b for b in got if not b["mini"]]) == badge_frames, got
    assert all(b["inside"] for b in got), got
    for b in got:
        if b["mini"]:
            assert b["fs"] == "10px" and b["h"] >= 18 - .5 and b["fw"] >= 40                                       # 10 px in an 18 px circle (it was 8 px in 14)


BADGE_IN = ("[].map.call(document.querySelectorAll('.pc-badge'), function (b) { var f = b.parentElement.getBoundingClientRect(), r = b.getBoundingClientRect();"
            " return { inside: r.left >= f.left - .5 && r.right <= f.right + .5 && r.top >= f.top - .5 && r.bottom <= f.bottom + .5, mini: b.classList.contains('pc-mini-badge'), fh: f.height }; })")


@needs_chrome
@pytest.mark.parametrize("width", [320, 360, 768, 1280])
@pytest.mark.parametrize("w, h, main_badge, mini_badge", [(300, 100, 1, 0), (400, 100, 1, 0), (500, 100, 0, 0), (120, 120, 1, 1)])
def test_a_label_on_a_flat_picture_is_inside_its_frame_or_not_drawn_at_all(build, tmp_path, width, w, h, main_badge, mini_badge):
    """Reproduced at 360 px: the footer copy of a 300 x 100 picture was 58 x 21 px with an 18 px label that stuck out and was cut off."""
    card = {"before": {"image": uri(png(w, h)), "caption": "Wide", "badge": "Ac"}, "after": {"image": SQUARE, "caption": "After"},
            "footer": {"image": "before", "text": "Footer text"}}
    got = run_page(page_of(build, card), tmp_path, NOW, BADGE_IN, size=(width, 900), css=GRID)
    assert all(b["inside"] for b in got), got
    assert [b["mini"] for b in got].count(False) == main_badge and [b["mini"] for b in got].count(True) == mini_badge, got


@needs_chrome
@pytest.mark.parametrize("size", ["small", "large"])
def test_a_tiny_picture_gets_no_label_and_loses_nothing_else(build, tmp_path, size):
    """A 16 px picture: its frame is 16 or 32 px wide plus a 2 px border, under the 56 px a label needs."""
    card = {"before": {"image": uri(png(16, 16)), "badge": "A1", "size": size, "caption": "tiny"}, "footer": {"image": "before", "badge": "Z", "text": "x"}}
    got = run_page(page_of(build, card), tmp_path, NOW, "({badges: document.querySelectorAll('.pc-badge').length, overflow: [].filter.call(document.querySelectorAll('.pc-frame'), "
                   "function (f) { return f.scrollWidth > f.clientWidth; }).length})", size=(360, 900), css=GRID)
    assert got == {"badges": 0, "overflow": 0}


# ---------------------------------------------------------------- limited to some themes

@needs_chrome
@pytest.mark.parametrize("stored, card_shown", [(None, False), ("honey", True), ("mint", False), ("default", False)])
def test_a_card_for_one_theme_takes_the_cats_place_in_that_theme_and_the_cat_has_it_in_the_others(build, tmp_path, stored, card_shown):
    page = page_of(build, {"before": {"image": BEFORE}, "themes": ["honey"]})
    init = "" if stored is None else f"localStorage.setItem('purrfessor-theme', {json.dumps(stored)});"
    got = run_page(page, tmp_path, NOW, RECTS, size=(1280, 900), css=GRID, init=init)
    assert (got["pcDisplay"] != "none") == card_shown and (got["catDisplay"] != "none") == (not card_shown), got      # exactly one of the two
    assert abs((got["pcWidth"] if card_shown else got["catWidth"]) - got["rowWidth"]) <= 1, got                      # whichever it is, a whole row


@needs_chrome
@pytest.mark.parametrize("stored, card_shown", [(None, True), ("honey", False), ("default", True)])
def test_a_card_for_the_default_theme_shows_when_no_theme_is_chosen_and_in_the_default(build, tmp_path, stored, card_shown):
    page = page_of(build, {"before": {"image": BEFORE}, "themes": ["default"]})
    init = "" if stored is None else f"localStorage.setItem('purrfessor-theme', {json.dumps(stored)});"
    got = run_page(page, tmp_path, NOW, RECTS, size=(1280, 900), css=GRID, init=init)
    assert (got["pcDisplay"] != "none") == card_shown and (got["catDisplay"] != "none") == (not card_shown), got


# ---------------------------------------------------------------- with Tabler's real CSS

@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_with_tablers_real_grid_the_card_is_a_full_row_where_the_cat_would_be_on_a_phone_and_on_a_wide_screen(build, tmp_path, lang):
    page = page_of(build, FULL, lang)
    for width in (360, 1280):
        got = run_page(page, tmp_path / str(width), NOW, RECTS, size=(width, 900), cdn=True)
        assert got["cat"] is None and got["pcDisplay"] != "none" and abs(got["pcWidth"] - got["rowWidth"]) <= 1 and got["sw"] == got["vw"], got


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("width, lo, hi", [(360, 85, 120), (1280, 130, 200)])
def test_with_tablers_real_css_the_100_by_150_pictures_are_about_the_size_the_design_says(build, tmp_path, width, lo, hi):
    got = run_page(page_of(build, {"before": {"image": BEFORE}, "after": {"image": AFTER}, "arrow": {"title": "Practice", "note": "n"}}), tmp_path, NOW, IMGS, size=(width, 900), cdn=True)
    assert len(got) == 2 and all(lo <= i["w"] <= hi and i["w"] <= 2 * i["nw"] + .5 for i in got), got


CLIFF = r"""(function () { var c = document.getElementById('pcard'), im = [].map.call(document.querySelectorAll('.pc-fig .pc-img'), function (i) { return i.getBoundingClientRect().width; });
  return { h: c.getBoundingClientRect().height, imgs: im, dir: getComputedStyle(document.querySelector('.pc-arrow-line')).flexDirection,
           sw: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth }; })()"""


@needs_chrome
@needs_cdn
def test_with_tablers_real_css_a_320_px_phone_keeps_the_row_so_there_is_no_cliff_between_320_and_360(build, tmp_path):
    """Reproduced with the 17rem threshold: at 320 px the card's content is 247 px, so the card stacked (pictures 162 and 216 px, 863 px tall) and
    at 360 px (287 px) it was a row (pictures 80 and 107 px, 344 px tall): the smaller phone got a card 2.5 times as tall. With 15rem (240 px) every
    ordinary phone width is the row, the pictures only get bigger with the screen, and a card under 240 px (a folded phone) stacks."""
    card = {"before": {"image": BEFORE}, "after": {"image": AFTER}, "arrow": {"title": "Practice", "note": "two hours a day"}}
    seen = {w: run_page(page_of(build, card), tmp_path / str(w), NOW, CLIFF, size=(w, 900), cdn=True) for w in (300, 320, 340, 360, 390)}
    for w in (320, 340, 360, 390):
        assert seen[w]["dir"] == "row" and seen[w]["sw"] == seen[w]["vw"], (w, seen[w])
    heights, firsts = [seen[w]["h"] for w in (320, 340, 360, 390)], [seen[w]["imgs"][0] for w in (320, 340, 360, 390)]
    assert heights == sorted(heights) and firsts == sorted(firsts) and heights[0] < 400 and firsts[0] >= 50, (heights, firsts)
    assert seen[300]["dir"] == "column" and seen[300]["h"] > 1.5 * heights[0] and seen[300]["sw"] == seen[300]["vw"], seen[300]       # narrower than 15rem of card: stacked


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [360, 1280])
def test_with_tablers_real_css_the_two_tall_pictures_are_at_most_560_px_centred_in_a_card_as_wide_as_the_cats(build, tmp_path, width, scheme, lang):
    init = FAKE_SCHEME.replace("__dark = false", f"__dark = {str(scheme == 'dark').lower()}")
    got = run_page(page_of(build, VARIANTS["two tall, long texts"], lang), tmp_path / "a", NOW, GEO, size=(width, 900), cdn=True, init=init)
    check_geometry(got, width, f"{scheme} {lang}")
    assert got["dir"] == "row" if width >= 360 else True
    if width == 1280:
        assert got["pc"]["w"] > 540 and got["card"]["w"] > 1000, got
    shared = page_of(build, {**VARIANTS["two tall"], "themes": ["honey"]}, lang)                                  # the cat and the card in one page: two themes
    cat = run_page(shared, tmp_path / "c", NOW, RECTS, size=(width, 900), cdn=True, init=init)
    card = run_page(shared, tmp_path / "d", NOW, RECTS, size=(width, 900), cdn=True, init=init + "localStorage.setItem('purrfessor-theme', 'honey');")
    assert cat["cat"] is not None and card["pc"] is not None and cat["pc"] is not None
    assert abs(cat["catWidth"] - card["pcWidth"]) <= 1 and abs(cat["cat"][2] - cat["cat"][0] - (card["pc"][2] - card["pc"][0])) <= 1, (cat, card)   # the card box is as wide as the cat's


@needs_chrome
@needs_cdn
def test_with_tablers_fonts_a_word_of_13_letters_in_the_note_stays_on_one_line_at_360(build, tmp_path):
    card = {**VARIANTS["two tall"], "arrow": {"title": "Practice", "note": "Consolidation"}}
    got = run_page(page_of(build, card), tmp_path, NOW, GEO, size=(360, 900), cdn=True)
    one_line_or_too_wide(got)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("name", ["one tall", "one square, long texts", "tall and wide, long texts"])
@pytest.mark.parametrize("width", [320, 768])
def test_with_tablers_real_css_one_picture_or_a_wide_one_is_as_clean(build, tmp_path, name, width):
    check_geometry(run_page(page_of(build, VARIANTS[name]), tmp_path, NOW, GEO, size=(width, 900), cdn=True), width, name)
