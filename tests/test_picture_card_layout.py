"""The picture card in a browser: below the cat on a phone and beside it as an equal half on a wide screen, every picture at most twice its own
pixels and 360 px tall whatever its shape, no sideways scrolling, an arrow that turns down when the card is narrow, the badges inside their
frames, dark mode dimming the picture only, and a card limited to some themes. The hermetic tests give the page a stand-in for the few Tabler
rules they need (the grid, the card), so they run in the deploy's gate; the ones marked needs_cdn use Tabler's real CSS.
浏览器里的图片卡片：手机上在猫猫下面、宽屏上和猫猫各占一半；每张图最多按原始像素的两倍显示、不高于 360 像素；不会左右滚动；卡片窄时箭头改成朝下；
角标在图片框里面；深色模式只压暗图片；以及只在某些主题下显示。不带 needs_cdn 的测试用几条自己写的样式代替 Tabler 的栅格和卡片，所以能在部署闸门里跑。"""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from browser import PLAIN, needs_cdn, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, item, pt
from pics import png, svg, uri
from test_dark_mode import FAKE_SCHEME
from test_picture_card import AFTER, BEFORE, FULL, conf, toml_of

NOW = pt("2026-10-09 12:00")
# The few Tabler rules these tests need, written out: the row and its full-width children, col-lg-6 from 992 px, and a card that can shrink
GRID = (".row{display:flex;flex-wrap:wrap;margin:0 -8px}.row>*{flex-shrink:0;width:100%;max-width:100%;padding:0 8px;margin-top:16px}"
        ".col-12{flex:0 0 auto;width:100%}@media (min-width:992px){.col-lg-6{flex:0 0 auto;width:50%}}"
        ".card{display:flex;flex-direction:column;min-width:0;border:1px solid #ddd;position:relative}.card-body{flex:1 1 auto;padding:20px}"
        "*,*::before,*::after{box-sizing:border-box}body{margin:0}")

RECTS = r"""(function () {
  function rect(el) { var b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }
  var cat = document.getElementById('meme') && document.getElementById('meme').closest('.card'), pc = document.getElementById('pcard'), col = document.getElementById('pcard-col');
  var catCol = cat && cat.parentElement;
  return { cat: cat && rect(cat), pc: pc && rect(pc), vw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth,
           adjacent: !!(catCol && col && catCol.nextElementSibling === col), pcDisplay: col && getComputedStyle(col).display, catWidth: catCol && catCol.getBoundingClientRect().width };
})()"""
IMGS = r"""[].map.call(document.querySelectorAll('.pc-img'), function (i) { var b = i.getBoundingClientRect(), f = i.parentElement.getBoundingClientRect();
  return { w: b.width, h: b.height, nw: +i.getAttribute('width'), nh: +i.getAttribute('height'), inside: b.left >= f.left - .5 && b.right <= f.right + .5 }; })"""


def page_of(build, card, lang="en", features="", config=None):
    return build(NOW, config=config or conf(card, features=features), lang=lang)


# ---------------------------------------------------------------- where it sits

@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_on_a_phone_the_card_is_directly_below_the_cat(build, tmp_path, lang):
    got = run_page(page_of(build, FULL, lang), tmp_path, NOW, RECTS, size=(360, 900), css=GRID)
    cat, pc = got["cat"], got["pc"]
    assert got["adjacent"] and abs(cat[0] - pc[0]) <= 1 and abs(cat[2] - pc[2]) <= 1                       # the same column, the next one
    assert pc[1] >= cat[3] - 0.5 and pc[1] - cat[3] <= 40, got                                              # under it, with only the gutter between
    assert got["sw"] == got["vw"]


@needs_chrome
@pytest.mark.parametrize("width", [992, 1100, 1280, 1600])
def test_on_a_wide_screen_the_two_cards_are_equal_halves_of_one_row(build, tmp_path, width):
    got = run_page(page_of(build, FULL), tmp_path, NOW, RECTS, size=(width, 900), css=GRID)
    cat, pc = got["cat"], got["pc"]
    assert abs((cat[2] - cat[0]) - (pc[2] - pc[0])) <= 1, got                                              # the same width
    assert abs(cat[1] - pc[1]) <= 1 and abs(cat[3] - pc[3]) <= 1, got                                      # the same top and the same bottom
    assert pc[0] >= cat[2] - 0.5                                                                           # on the right
    assert got["sw"] == got["vw"]


@needs_chrome
def test_the_columns_flip_at_992_px_and_not_before(build, tmp_path):
    page = page_of(build, FULL)
    below = run_page(page, tmp_path / "a", NOW, RECTS, size=(991, 900), css=GRID)
    beside = run_page(page, tmp_path / "b", NOW, RECTS, size=(992, 900), css=GRID)
    assert below["pc"][1] >= below["cat"][3] - 0.5 and abs(beside["cat"][1] - beside["pc"][1]) <= 1


@needs_chrome
def test_a_card_alone_is_a_whole_row_and_the_cat_alone_is_as_it_was(build, tmp_path):
    lone = run_page(page_of(build, FULL, features="meme = false"), tmp_path / "a", NOW, RECTS, size=(1280, 900), css=GRID)
    assert lone["cat"] is None and lone["pc"][2] - lone["pc"][0] > 1100
    cat = run_page(page_of(build, None), tmp_path / "b", NOW, RECTS, size=(1280, 900), css=GRID)
    assert cat["pc"] is None and cat["catWidth"] > 1100


@needs_chrome
def test_the_card_and_the_cat_keep_the_order_with_the_todo_and_the_next_deadline_working(build, tmp_path):
    canvas = FakeCanvas(planner=[item(1, 1001, "First", NOW + timedelta(hours=2)), item(2, 1001, "Second", NOW + timedelta(hours=30))])
    page = build(NOW, canvas, config=PLAIN + toml_of(FULL, "picture_card"), lang="en")
    probe = ("({next: document.querySelector('#next-due .next-title').textContent, checked: document.querySelector('.tick').checked, order: [].map.call("
             "document.querySelectorAll('#next-due, #meme, #pcard, #todo'), function (e) { return e.id; }), counter: document.querySelector('[data-stat=due_3d]').textContent})")
    got = run_page(page, tmp_path, NOW, probe, steps=[(1500, "document.querySelector('.tick').click()")], css=GRID)
    assert got == {"next": "Second", "checked": True, "order": ["next-due", "meme", "pcard", "todo"], "counter": "1"}


# ---------------------------------------------------------------- the size of a picture

SHAPES = {"tall": uri(png(100, 150)), "square": uri(png(120, 120)), "wide": uri(png(300, 100)), "very tall": uri(png(100, 400)), "one pixel": uri(png(1, 1)),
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
    assert arrow[2] - arrow[0] >= 4.5 * got["remPx"] - .5, got                                              # at least 4.5rem for the arrow
    assert abs((a[1] + a[3]) / 2 - (arrow[1] + arrow[3]) / 2) < 120 and b[0] > a[2]


@needs_chrome
def test_a_narrow_card_stacks_its_pictures_and_the_arrow_points_down(build, tmp_path):
    """A 320 px phone has a card about 262 px wide inside: under 17rem, so the container query turns the row into a column."""
    got = run_page(page_of(build, FULL, features="meme = false"), tmp_path, NOW, ROW, size=(320, 900), css=GRID + ".card-body{padding:28px}")
    assert got["cols"] == 1 and got["dir"] == "column" and "matrix" in got["head"], got
    (a, b), arrow = got["figs"], got["arrow"]
    assert a[3] <= arrow[1] + .5 and arrow[3] <= b[1] + .5                                                  # top to bottom
    wide = run_page(page_of(build, FULL, features="meme = false"), tmp_path / "w", NOW, ROW, size=(700, 900), css=GRID)
    assert wide["cols"] == 3 and wide["dir"] == "row"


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
  return { img: s('.pc-img').filter, badge: s('.pc-badge').filter, cap: s('.pc-cap').filter, title: s('.pc-title').filter, cat: s('.meme').filter,
           ratio: document.querySelector('.meme').getBoundingClientRect().width / document.querySelector('.meme').getBoundingClientRect().height }; })()"""


@needs_chrome
@pytest.mark.parametrize("dark", [False, True])
def test_dark_mode_dims_the_picture_and_not_the_words_or_the_badge_and_the_cat_is_untouched(build, tmp_path, dark):
    init = FAKE_SCHEME.replace("__dark = false", f"__dark = {str(dark).lower()}")
    with_card = run_page(page_of(build, FULL), tmp_path / "a", NOW, DIM, size=(1280, 900), css=GRID, init=init)
    without = run_page(page_of(build, None), tmp_path / "b", NOW, DIM, size=(1280, 900), css=GRID, init=init)
    assert (with_card["img"] != "none") == dark and with_card["badge"] == with_card["cap"] == with_card["title"] == "none"
    assert ("brightness(0.85)" in with_card["img"]) == dark
    assert with_card["cat"] == without["cat"] and (with_card["cat"] != "none") == dark                      # the cat's own filter, as it was
    assert abs(with_card["ratio"] - 1170 / 792) < .01 and abs(without["ratio"] - 1170 / 792) < .01          # and its own shape


# ---------------------------------------------------------------- limited to some themes

@needs_chrome
@pytest.mark.parametrize("stored, shown", [(None, False), ("honey", True), ("mint", False), ("default", False)])
def test_a_card_for_one_theme_is_hidden_in_the_others_and_the_cat_gets_the_whole_row_back(build, tmp_path, stored, shown):
    page = page_of(build, {"before": {"image": BEFORE}, "themes": ["honey"]})
    init = "" if stored is None else f"localStorage.setItem('purrfessor-theme', {json.dumps(stored)});"
    got = run_page(page, tmp_path, NOW, RECTS, size=(1280, 900), css=GRID, init=init)
    assert (got["pcDisplay"] != "none") == shown, got
    if shown:
        assert abs(got["catWidth"] - 640) < 20
    else:
        assert got["catWidth"] > 1100, got                                                                # the whole row


@needs_chrome
@pytest.mark.parametrize("stored, shown", [(None, True), ("honey", False), ("default", True)])
def test_a_card_for_the_default_theme_shows_when_no_theme_is_chosen_and_in_the_default(build, tmp_path, stored, shown):
    page = page_of(build, {"before": {"image": BEFORE}, "themes": ["default"]})
    init = "" if stored is None else f"localStorage.setItem('purrfessor-theme', {json.dumps(stored)});"
    assert (run_page(page, tmp_path, NOW, RECTS, size=(1280, 900), css=GRID, init=init)["pcDisplay"] != "none") == shown


# ---------------------------------------------------------------- with Tabler's real CSS

@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_with_tablers_real_grid_the_card_is_below_the_cat_on_a_phone_and_beside_it_on_a_wide_screen(build, tmp_path, lang):
    page = page_of(build, FULL, lang)
    phone = run_page(page, tmp_path / "p", NOW, RECTS, size=(360, 900), cdn=True)
    assert phone["adjacent"] and abs(phone["cat"][0] - phone["pc"][0]) <= 1 and 0 <= phone["pc"][1] - phone["cat"][3] <= 40 and phone["sw"] == phone["vw"], phone
    wide = run_page(page, tmp_path / "w", NOW, RECTS, size=(1280, 900), cdn=True)
    assert abs((wide["cat"][2] - wide["cat"][0]) - (wide["pc"][2] - wide["pc"][0])) <= 1 and abs(wide["cat"][1] - wide["pc"][1]) <= 1 and abs(wide["cat"][3] - wide["pc"][3]) <= 1, wide
    assert wide["pc"][0] >= wide["cat"][2] - .5 and wide["sw"] == wide["vw"]


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("width, lo, hi", [(360, 85, 120), (1280, 130, 200)])
def test_with_tablers_real_css_the_100_by_150_pictures_are_about_the_size_the_design_says(build, tmp_path, width, lo, hi):
    got = run_page(page_of(build, {"before": {"image": BEFORE}, "after": {"image": AFTER}, "arrow": {"title": "Practice", "note": "n"}}), tmp_path, NOW, IMGS, size=(width, 900), cdn=True)
    assert len(got) == 2 and all(lo <= i["w"] <= hi and i["w"] <= 2 * i["nw"] + .5 for i in got), got
