"""One meme at a time, in a real browser: the wizard cat and the picture card share one place, and the theme chooses which is shown. A first visit
shows the card (the config's default theme), picking the built-in theme shows the cat and is remembered as a real choice, the swap needs no reload
and no flash (the head script sets the theme before the first paint and the two columns follow from CSS alone), exactly one meme is displayed in
every state (and only that one is in the accessibility tree), and everything else on the page stays in its place. The hermetic tests give the page a
stand-in for the few Tabler rules they need, so they run in the deploy's gate; the ones marked needs_cdn use Tabler's real CSS and grid.
一次只显示一个表情包，在真浏览器里：猫猫和对比图卡片共用一个位置，由主题决定显示哪一个。第一次访问显示卡片（配置里的默认主题），选内置主题就显示猫猫，
并且记成一次真正的选择；切换不用刷新、不闪（头部脚本在首次绘制前设好主题，两列只靠 CSS 跟着变）；任何状态下只有一个表情包可见（读屏软件也只看到它），
页面其余部分各在原位。不带 needs_cdn 的测试用自己写的几条样式代替 Tabler，所以能在部署闸门里跑；带 needs_cdn 的用 Tabler 真实的 CSS 和栅格。"""
from __future__ import annotations

import html as htmllib
import itertools
import json
import re
from datetime import timedelta
from types import SimpleNamespace

import pytest
from browser import PLAIN, needs_cdn, needs_chrome, run_page
from conftest import FakeCanvas, item, pt
from pics import png, uri
from test_meme_slot import E2E_TOML, HIDE_MINE, SHOW_MINE
from test_picture_card import toml_of
from test_picture_card_layout import GRID as GRID_ONLY
from test_theme_page import JUNK, OBSERVE, PICK, STORE, dark

from purrfessor import picture_card, themes
from purrfessor.i18n import T

NOW = pt("2026-10-09 12:00")
# The stand-in for Tabler also defines the one variable the page's own borders read: without it a theme (which defines it) would draw borders that the
# default look does not, a height difference that only exists when there is no Tabler.
GRID = GRID_ONLY + ":root{--tblr-border-color:#ddd}"
TALL, SQUARE = uri(png(108, 144)), uri(png(120, 120))
CARD = {"title": {"zh": "对比", "en": "Compare"}, "themes": ["mine"],
        "before": {"image": TALL, "caption": {"zh": "之前", "en": "Before"}, "badge": "Ac"},
        "arrow": {"title": {"zh": "练习", "en": "Practice"}, "note": {"zh": "每天两小时", "en": "two hours a day"}},
        "after": {"image": SQUARE, "caption": {"zh": "之后", "en": "After"}, "size": "large"},
        "footer": {"image": "before", "text": {"zh": "进步了", "en": "Quiz average 62 to 88"}}}
TASKS = [item(1, 1001, "First", NOW + timedelta(hours=2)), item(2, 1001, "Second", NOW + timedelta(hours=30)), item(3, 1001, "Third", NOW + timedelta(hours=50))]


def page_for(build, lang="en", card=CARD, theme_toml=E2E_TOML, features="", archive=("2026-10-08",), tasks=TASKS):
    config = PLAIN + (toml_of(card, "picture_card") if card is not None else "") + theme_toml + (f"\n[features]\n{features}" if features else "")
    return build(NOW, FakeCanvas(planner=list(tasks)), config=config, lang=lang, archive=list(archive) if archive else None)


# What one state of the page is, as the tests read it. vis() is "has a box and is not hidden by any ancestor": display:none, visibility and
# content-visibility all count, so a hidden meme is hidden for a screen reader too.
SNAP = r"""
window.LOG = [];
window.vis = function (el) { return !!el && el.checkVisibility() && el.getClientRects().length > 0; };
window.snap = function (label) {
  var root = document.documentElement, row = document.querySelector('.row-cards'), meme = document.getElementById('meme');
  var cat = document.getElementById('meme-col') || (meme && meme.closest('.col-12')), card = document.getElementById('pcard-col');
  var shown = [].slice.call(row.children).filter(vis);
  function name(e) { return e.id || (e.querySelector('[id]') || {}).id || e.className; }
  var slot = vis(cat) ? cat : (vis(card) ? card : null), at = slot ? shown.indexOf(slot) : -1;
  function top(q) { var e = document.querySelector(q); return e ? Math.round(e.getBoundingClientRect().top * 10) / 10 : null; }
  var sb = slot && slot.getBoundingClientRect(), nxt = at >= 0 && shown[at + 1] && shown[at + 1].getBoundingClientRect();
  var look = document.getElementById('look'), lr = look && look.getBoundingClientRect(), checked = look && look.querySelector('input:checked');
  var stored; try { stored = localStorage.getItem('purrfessor-theme'); } catch (e) { stored = 'blocked'; }
  var rel = function (y) { return y === null || !sb ? null : Math.round((y - sb.bottom) * 10) / 10; };
  return { label: label, palette: root.getAttribute('data-palette'), stored: stored, radio: checked && checked.value, metas: [].map.call(document.querySelectorAll('meta[name=theme-color]'), function (m) { return m.content; }),
    catVisible: vis(cat), cardVisible: vis(card), catDisplay: cat && getComputedStyle(cat).display, cardDisplay: card && getComputedStyle(card).display,
    memes: [].filter.call(document.querySelectorAll('#meme, #pcard'), vis).length, roles: [].filter.call(document.querySelectorAll('[role=img], [role=group]'), vis).length,
    above: shown.slice(0, Math.max(at, 0)).map(name), after: shown.slice(at + 1).map(name), slotTop: sb && Math.round(sb.top * 10) / 10, slotLeft: sb && Math.round(sb.left * 10) / 10, slotWidth: sb && Math.round(sb.width * 10) / 10, rowWidth: Math.round(row.getBoundingClientRect().width * 10) / 10,
    gap: nxt && Math.round((nxt.top - sb.bottom) * 10) / 10, header: top('.page-header'), nextClass: top('#next-class'), nextDue: top('#next-due'),
    rel: { todo: rel(top('#todo')), history: rel(top('.text-center.small.mt-4')), look: rel(top('#look')), footer: rel(top('footer')) },
    sw: root.scrollWidth, cw: root.clientWidth, lookCentre: lr && Math.round((lr.left + lr.width / 2) * 10) / 10, mid: root.clientWidth / 2,
    lookTop: lr && Math.round(lr.top * 10) / 10, lookRight: lr && Math.round(lr.right * 10) / 10, headRight: Math.round(document.querySelector('.page-header').getBoundingClientRect().right * 10) / 10,
    next: document.querySelector('#next-due .next-title').textContent, due3: document.querySelector('[data-stat=due_3d]').textContent, ticked: document.querySelectorAll('.tick:checked').length };
};
"""
LOG = "LOG.push(snap(%s));"
TICK = "document.querySelectorAll('.tick')[%d].click();"


def init_js(scheme="light", extra=""):
    return SNAP + dark(scheme == "dark") + extra


def one_meme(s, card: bool):
    """Exactly one meme in the state: the card or the cat, never both and never neither; nothing sideways."""
    assert s["memes"] == 1 and s["roles"] == 1 and s["cardVisible"] is card and s["catVisible"] is (not card), s
    assert (s["cardDisplay"] != "none") is card and (s["catDisplay"] != "none") is (not card), s
    assert s["sw"] <= s["cw"], ("sideways scroll", s["label"], s["sw"], s["cw"])


def close(x, y):
    """Equal, or equal to a quarter of a pixel (layout rounds sub-pixel positions: 1971.2 and 1971.3 are the same place)."""
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(close(x[k], y[k]) for k in x)
    return abs(x - y) <= .25 if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) else x == y


def same_page(a, b):
    """Everything but the slot's own height is where it was: what is above, what is below and in which order, how far each is from the slot."""
    for key in ("above", "after", "slotTop", "slotLeft", "slotWidth", "gap", "header", "nextClass", "nextDue", "lookTop", "lookRight", "mid", "next", "due3", "ticked"):
        assert close(a[key], b[key]), (key, a["label"], a[key], b["label"], b[key])
    # below the slot: the to-do list is the same distance from it; the history row and the footer keep their distance from each other (the
    # calendar between them is as tall as FullCalendar has made it by then, which has nothing to do with the slot). The picker of two themes is a
    # switch at the top of the page: it is above the slot and does not move (lookTop, lookRight above); the swatch row is tests/test_theme_switch.py's
    chain = lambda s: {"todo": s["rel"]["todo"], "history to footer": s["rel"]["footer"] - s["rel"]["history"]}   # noqa: E731
    assert close(chain(a), chain(b)), (a["label"], chain(a), b["label"], chain(b))


# ---------------------------------------------------------------- the first paint and the first visit

@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_first_visit_shows_the_card_of_the_config_default_theme_and_never_the_cat_not_even_for_the_first_paint(build, tmp_path, lang):
    """Nothing stored, [theme] default = "mine": the head script sets the theme while <body> does not exist yet, so when each column is created its
    computed display is already final (the proxy for no flash): the cat's is none, the card's is block."""
    seen = ("window.__seen = {}; new MutationObserver(function () { ['meme-col', 'pcard-col'].forEach(function (id) { var e = document.getElementById(id);"
            " if (e && !(id in __seen)) __seen[id] = getComputedStyle(e).display; }); }).observe(document, { childList: true, subtree: true });")
    probe = "({seen: __seen, first: __first, snap: snap('first')})"
    got = run_page(page_for(build, lang), tmp_path, NOW, probe, init=init_js(extra=OBSERVE + seen), css=GRID, size=(390, 900))
    assert got["first"] == {"palette": "mine", "body": True}                                    # set while document.body is null
    assert got["seen"] == {"meme-col": "none", "pcard-col": "block"}, got["seen"]
    s = got["snap"]
    one_meme(s, card=True)
    assert s["palette"] == "mine" and s["radio"] == "mine" and s["stored"] is None and s["metas"] == ["#fff3c6", "#1b1606"]      # the swatch and the browser bar agree


@needs_chrome
def test_a_stored_choice_of_the_built_in_theme_shows_the_cat_for_the_first_paint(build, tmp_path):
    seen = ("window.__seen = {}; new MutationObserver(function () { ['meme-col', 'pcard-col'].forEach(function (id) { var e = document.getElementById(id);"
            " if (e && !(id in __seen)) __seen[id] = getComputedStyle(e).display; }); }).observe(document, { childList: true, subtree: true });")
    got = run_page(page_for(build), tmp_path, NOW, "({seen: __seen, first: __first, snap: snap('x')})", init=init_js(extra=OBSERVE + seen + STORE % '"default"'), css=GRID, size=(390, 900))
    assert got["first"] is None and got["seen"] == {"meme-col": "block", "pcard-col": "none"}      # no attribute is ever set: the page's own look
    one_meme(got["snap"], card=False)
    assert got["snap"]["palette"] is None and got["snap"]["radio"] == "default" and got["snap"]["metas"] == ["#fbfafb", "#161716"]


# ---------------------------------------------------------------- switching, remembering, reloading

@needs_chrome
def test_picking_the_built_in_theme_swaps_the_memes_at_once_and_stores_a_real_choice_and_the_next_visit_keeps_it(build, tmp_path):
    page = page_for(build)
    steps = [(900, LOG % "'first'"), (1100, PICK % "default" + LOG % "'cat'"), (1300, PICK % "mine" + LOG % "'card'"), (1500, PICK % "default" + LOG % "'cat again'")]
    log = run_page(page, tmp_path, NOW, "LOG", steps, init=init_js(), css=GRID, size=(390, 900))
    first, cat, card, again = log
    one_meme(first, True), one_meme(cat, False), one_meme(card, True), one_meme(again, False)               # the display is read in the same turn as the change event
    assert (first["palette"], first["stored"]) == ("mine", None) and cat["palette"] is None and cat["stored"] == "default" and cat["radio"] == "default"
    assert card["palette"] == "mine" and card["stored"] == "mine" and again["stored"] == "default"
    # the next visit: a stored "default" is a real choice and wins over the config default "mine"
    visit = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'next visit'")], init=init_js(), css=GRID, size=(390, 900))[0]
    one_meme(visit, False)
    assert visit["palette"] is None and visit["stored"] == "default" and visit["radio"] == "default" and visit["metas"] == ["#fbfafb", "#161716"]
    back = run_page(page, tmp_path, NOW, "LOG", [(900, PICK % "mine" + LOG % "'mine'")], init=init_js(), css=GRID, size=(390, 900))[0]
    one_meme(back, True)
    after = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'after'")], init=init_js(), css=GRID, size=(390, 900))[0]       # and a stored "mine" shows the card again
    one_meme(after, True)
    assert after["palette"] == "mine" and after["stored"] == "mine"


@needs_chrome
def test_with_a_config_default_of_the_built_in_theme_a_stored_mine_shows_the_card(build, tmp_path):
    page = page_for(build, theme_toml=E2E_TOML.replace('default = "mine"\n', ""))
    first = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'first'")], init=init_js(), css=GRID, size=(390, 900))[0]
    one_meme(first, False)
    assert first["palette"] is None and first["radio"] == "default"
    picked = run_page(page, tmp_path, NOW, "LOG", [(900, PICK % "mine" + LOG % "'mine'")], init=init_js(), css=GRID, size=(390, 900))[0]
    one_meme(picked, True)
    again = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'again'")], init=init_js(), css=GRID, size=(390, 900))[0]
    one_meme(again, True)
    assert again["palette"] == "mine"


@needs_chrome
@pytest.mark.parametrize("junk", JUNK)
def test_a_stored_value_that_is_not_an_offered_id_gives_the_config_default_and_is_never_overwritten(build, tmp_path, junk):
    got = run_page(page_for(build), tmp_path, NOW, "LOG", [(900, LOG % "'junk'")], init=init_js(extra=STORE % junk), css=GRID, size=(390, 900))[0]
    if junk == '"default"':
        one_meme(got, False)                                                                     # a real choice of the built-in theme
        assert got["palette"] is None
    else:
        one_meme(got, True)
        assert got["palette"] == "mine" and got["radio"] == "mine"
    assert got["stored"] == (json.loads(junk) if "repeat" not in junk else "x" * 100000)


@needs_chrome
def test_blocked_storage_gives_the_config_default_for_the_visit_and_the_picker_still_swaps_both_ways(build, tmp_path):
    steps = [(900, LOG % "'first'"), (1100, PICK % "default" + LOG % "'cat'"), (1300, PICK % "mine" + LOG % "'card'")]
    first, cat, card = run_page(page_for(build), tmp_path, NOW, "LOG", steps, init=init_js(), css=GRID, size=(390, 900), blocked_storage=True)
    one_meme(first, True), one_meme(cat, False), one_meme(card, True)
    assert first["stored"] == "blocked" and first["palette"] == "mine" and cat["palette"] is None and card["palette"] == "mine"


@needs_chrome
def test_a_storage_event_from_another_tab_swaps_the_memes(build, tmp_path):
    ev = "localStorage.setItem('purrfessor-theme', '%s'); window.dispatchEvent(new StorageEvent('storage', {key: 'purrfessor-theme', newValue: '%s'}));"
    clear = "localStorage.removeItem('purrfessor-theme'); window.dispatchEvent(new StorageEvent('storage', {key: null}));"
    steps = [(900, ev % ("default", "default") + LOG % "'cat'"), (1100, ev % ("mine", "mine") + LOG % "'card'"), (1300, ev % ("default", "default") + clear + LOG % "'cleared'")]
    cat, card, cleared = run_page(page_for(build), tmp_path, NOW, "LOG", steps, init=init_js(), css=GRID, size=(390, 900))
    one_meme(cat, False), one_meme(card, True), one_meme(cleared, True)                           # a cleared store is the config default again
    assert cleared["palette"] == "mine" and cleared["radio"] == "mine"


# ---------------------------------------------------------------- the whole page, in every state

STATES = [(900, LOG % "'first'"), (1100, PICK % "default" + LOG % "'cat'"), (1300, PICK % "mine" + LOG % "'card'"),
          (1500, TICK % 0 + LOG % "'card, 1 ticked'"), (1700, PICK % "default" + LOG % "'cat, 1 ticked'"), (1900, TICK % 1 + LOG % "'cat, 2 ticked'"),
          (2100, PICK % "mine" + LOG % "'card, 2 ticked'"), (2300, PICK % "default")]                  # the last pick leaves "default" stored for the reload


def check_matrix(first, reload, width):
    by = {s["label"]: s for s in first}
    one_meme(by["first"], True), one_meme(by["cat"], False), one_meme(by["card"], True)
    one_meme(by["card, 1 ticked"], True), one_meme(by["cat, 1 ticked"], False), one_meme(by["cat, 2 ticked"], False), one_meme(by["card, 2 ticked"], True)
    same_page(by["first"], by["cat"]), same_page(by["card"], by["cat"]), same_page(by["card, 1 ticked"], by["cat, 1 ticked"]), same_page(by["card, 2 ticked"], by["cat, 2 ticked"])
    # ticking, the next-deadline card and the counters work in both states
    assert (by["first"]["ticked"], by["first"]["next"], by["first"]["due3"]) == (0, "First", "3")
    assert (by["card, 1 ticked"]["ticked"], by["card, 1 ticked"]["next"], by["card, 1 ticked"]["due3"]) == (1, "Second", "2")
    assert (by["cat, 2 ticked"]["ticked"], by["cat, 2 ticked"]["next"], by["cat, 2 ticked"]["due3"]) == (2, "Third", "1")
    for s in first:
        assert s["lookTop"] < s["header"] and abs(s["lookRight"] - s["headRight"]) <= 1, s             # the switch: above the header, flush with the right edge of the page content
        assert s["rel"]["history"] < s["rel"]["footer"], s
    visit, picked = reload
    one_meme(visit, False), one_meme(picked, True)
    assert visit["palette"] is None and visit["stored"] == "default" and picked["palette"] == "mine" and picked["stored"] == "mine"
    same_page({**visit, "ticked": 0, "next": "First", "due3": "3"}, {**picked, "ticked": 0, "next": "First", "due3": "3"})


@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [360, 1280])
def test_every_state_has_exactly_one_meme_and_the_rest_of_the_page_stays_where_it_was(build, tmp_path, width, scheme, lang):
    """One page load per (width, scheme, language) with the states as steps (first visit, switch, switch back, ticks), then the reload."""
    page = page_for(build, lang)
    first = run_page(page, tmp_path, NOW, "LOG", STATES, init=init_js(scheme), css=GRID, size=(width, 900))
    reload = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'visit'"), (1100, PICK % "mine" + LOG % "'picked'")], init=init_js(scheme), css=GRID, size=(width, 900))
    check_matrix(first, reload, width)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [360, 1280])
def test_the_same_with_tablers_real_css_and_grid(build, tmp_path, width, scheme, lang):
    page = page_for(build, lang)
    first = run_page(page, tmp_path, NOW, "LOG", STATES, init=init_js(scheme), cdn=True, size=(width, 900))
    reload = run_page(page, tmp_path, NOW, "LOG", [(900, LOG % "'visit'"), (1100, PICK % "mine" + LOG % "'picked'")], init=init_js(scheme), cdn=True, size=(width, 900))
    check_matrix(first, reload, width)
    by = {s["label"]: s for s in first}
    for label in ("first", "cat"):
        assert abs(by[label]["slotWidth"] - by[label]["rowWidth"]) <= 1, by[label]                                       # one full row, the cat's and the card's alike


# ---------------------------------------------------------------- the cat keeps counting while it is hidden

@needs_chrome
def test_the_cats_caption_stays_live_while_it_is_hidden_and_its_label_is_the_one_it_was_built_with(build, tmp_path):
    page = page_for(build)
    probe = ("({num: document.querySelector('.meme-num').textContent, elapsed: document.querySelector('.meme-elapsed').textContent, pct: document.querySelector('.meme-pct').textContent,"
             " label: document.getElementById('meme').getAttribute('aria-label'), snap: snap('x')})")
    before = run_page(page, tmp_path / "a", NOW, probe, init=init_js(), css=GRID, size=(390, 900))
    after = run_page(page, tmp_path / "b", NOW, probe, [(900, "jump(7 * 86400000);"), (2300, PICK % "default")], init=init_js(), css=GRID, size=(390, 900))
    one_meme(after["snap"], False)
    assert int(after["num"]) == int(before["num"]) + 1 and after["elapsed"] != before["elapsed"] and after["pct"] != before["pct"], (before, after)
    bare = build(NOW, config=PLAIN + E2E_TOML, lang="en")
    assert after["label"] == before["label"] == htmllib.unescape(re.search(r'id="meme" aria-label="([^"]*)"', bare.html).group(1))       # the page's own label, not touched by a theme


# ---------------------------------------------------------------- fail closed

def without(html: str, what: str) -> SimpleNamespace:
    if what == "script":
        out = re.sub(r'<script>\n\(function \(\) \{\n  var T = .*?</script>', "", html, count=1, flags=re.S)
    else:
        out = re.sub(r'<style id="look-css">.*?</style>', "", html, count=1, flags=re.S)
    assert out != html
    return SimpleNamespace(html=out)


@needs_chrome
@pytest.mark.parametrize("what", ["script", "style"])
def test_without_the_head_script_or_the_generated_style_the_cat_shows_and_the_card_does_not(build, tmp_path, what):
    page = without(page_for(build).html, what)
    got = run_page(page, tmp_path, NOW, "snap('x')", init=init_js(extra=STORE % '"mine"'), css=GRID, size=(390, 900))
    one_meme(got, False)                                                                          # the card column starts hidden: nothing can leave it showing by itself


@needs_chrome
def test_a_value_of_the_attribute_the_page_never_sets_shows_exactly_one_meme_and_it_is_the_cat(build, tmp_path):
    values = ["mine ", "MINE", "__proto__", "default", "", "Mine", "mine\n", "honey", "x" * 5000]
    steps = [(900 + 100 * i, "document.documentElement.setAttribute('data-palette', %s);" % json.dumps(v) + LOG % json.dumps(v[:12]) ) for i, v in enumerate(values)]
    steps += [(900 + 100 * len(values), "document.documentElement.setAttribute('data-palette', 'mine');" + LOG % "'mine'"),
              (1000 + 100 * len(values), "document.documentElement.removeAttribute('data-palette');" + LOG % "'removed'")]
    log = run_page(page_for(build), tmp_path, NOW, "LOG", steps, init=init_js(), css=GRID, size=(390, 900))
    for s in log[:len(values)]:
        one_meme(s, False)
    one_meme(log[len(values)], True)
    one_meme(log[len(values) + 1], False)


# ---------------------------------------------------------------- the other limits and the odd configs

def theme_toml(**settings) -> str:
    return E2E_TOML.replace('default = "mine"\n', "".join(f"{k} = {v}\n" for k, v in settings.items()))


@needs_chrome
@pytest.mark.parametrize("themes_value, expect", [
    ('["default"]', {None: False, "default": True, "mine": False}),                                # the card in the built-in theme only: the first visit is "mine", so the cat
    ('["default", "mine"]', {None: None, "default": None, "mine": None}),                          # every theme: the card for good, no cat at all
    ('["mine"]', {None: True, "default": False, "mine": True})])
def test_a_limit_to_the_built_in_theme_to_both_themes_and_to_the_other_one_in_both_directions(build, tmp_path, themes_value, expect):
    card = {**CARD, "themes": json.loads(themes_value)}
    page = page_for(build, card=card)
    probe = "({snap: snap('x'), cat: !!document.getElementById('meme'), errors: window.__errors})"
    errors = "window.__errors = []; window.addEventListener('error', function (e) { __errors.push(String(e.message)); });"
    for stored, card_shown in expect.items():
        init = init_js(extra=errors + ("" if stored is None else STORE % json.dumps(stored)))
        got = run_page(page, tmp_path / str(stored), NOW, probe, init=init, css=GRID, size=(390, 900))
        assert got["errors"] == []
        if card_shown is None:                                                                     # no cat on the page at all
            assert got["cat"] is False and got["snap"]["cardVisible"] and got["snap"]["memes"] == 1 and got["snap"]["sw"] <= got["snap"]["cw"]
        else:
            one_meme(got["snap"], card_shown)


@needs_chrome
@pytest.mark.parametrize("stored", [None, '"default"', '"mine"', '"honey"', '"junk"'])
def test_with_the_picker_off_everyone_sees_the_one_theme_and_one_meme_whatever_is_stored(build, tmp_path, stored):
    page = page_for(build, theme_toml=E2E_TOML.replace('offer =', "picker = false\noffer ="))        # locked to "mine", the card is limited to "mine"
    got = run_page(page, tmp_path, NOW, "({snap: snap('x'), cat: !!document.getElementById('meme'), picker: !!document.getElementById('look')})",
                   init=init_js(extra="" if stored is None else STORE % stored), css=GRID, size=(390, 900))
    assert got["picker"] is False and got["cat"] is False and got["snap"]["cardVisible"] and got["snap"]["memes"] == 1 and got["snap"]["palette"] == "mine"


@needs_chrome
@pytest.mark.parametrize("stored, shown", [(None, True), ('"default"', False), ('"mine"', True)])
def test_with_the_cat_switched_off_a_limited_card_shows_in_its_themes_and_nothing_shows_in_the_others(build, tmp_path, stored, shown):
    page = page_for(build, features="meme = false")
    got = run_page(page, tmp_path, NOW, "({snap: snap('x'), cat: !!document.getElementById('meme')})", init=init_js(extra="" if stored is None else STORE % stored), css=GRID, size=(390, 900))
    assert got["cat"] is False and got["snap"]["cardVisible"] is shown and got["snap"]["memes"] == int(shown) and got["snap"]["catVisible"] is False


@needs_chrome
def test_everything_inside_the_hidden_meme_is_out_of_the_page_and_so_out_of_the_accessibility_tree(build, tmp_path):
    probe = ("(function () { function inside(id) { var col = document.getElementById(id); return [].map.call(col.querySelectorAll('*'), function (e) { return (e instanceof SVGElement || e.offsetParent === null) && !vis(e); }); }"
             " return { cat: inside('meme-col'), cardHidden: !vis(document.getElementById('pcard-col')), focusable: [].filter.call(document.querySelectorAll('#meme-col a, #meme-col button, #meme-col input, #meme-col [tabindex]'), vis).length }; })()")
    got = run_page(page_for(build), tmp_path, NOW, probe, init=init_js(), css=GRID, size=(390, 900))                    # first visit: the cat is the hidden one
    assert got["cat"] and all(got["cat"]) and got["cardHidden"] is False and got["focusable"] == 0
    probe = probe.replace("inside('meme-col')", "inside('pcard-col')").replace("cardHidden: !vis(document.getElementById('pcard-col'))", "cardHidden: !vis(document.getElementById('meme-col'))")
    got = run_page(page_for(build), tmp_path / "b", NOW, probe, init=init_js(extra=STORE % '"default"'), css=GRID, size=(390, 900))     # the card is the hidden one
    assert got["cat"] and all(got["cat"]) and got["cardHidden"] is False


# ---------------------------------------------------------------- the script only ever sets a theme the page can show

@needs_chrome
@pytest.mark.parametrize("settings", [{}, {"picker": "false"}, {"default": '"default"'}, {"default": '"default"', "picker": "false"}, {"offer": '["default"]'}])
@pytest.mark.parametrize("stored", [None, '"default"', '"mine"', '"honey"', '"nope"'])
def test_the_theme_the_script_sets_is_always_in_look_reachable(build, tmp_path, settings, stored):
    toml = E2E_TOML.replace('default = "mine"\n', "").replace('offer = ["default", "mine"]\n', "")
    toml = toml.replace("[theme]\n", "[theme]\n" + "".join(f"{k} = {v}\n" for k, v in {"default": '"mine"', "offer": '["default", "mine"]', **settings}.items()), 1)
    page = page_for(build, theme_toml=toml)
    cfg = {"default": json.loads(settings.get("default", '"mine"')), "offer": json.loads(settings.get("offer", '["default", "mine"]')),
           "picker": settings.get("picker") != "false", "custom": [{"id": "mine", "extends": "honey"}]}
    look = themes.prepare(SimpleNamespace(theme=cfg, base=None), T("en"))
    got = run_page(page, tmp_path, NOW, "document.documentElement.getAttribute('data-palette')", init=init_js(extra="" if stored is None else STORE % stored), css=GRID, size=(390, 900))
    assert (got or "default") in look.reachable, (got, look.reachable)


# ---------------------------------------------------------------- the two rules, for every set of themes, in the browser

@needs_chrome
def test_for_every_set_of_themes_and_every_value_of_the_attribute_exactly_one_of_the_two_columns_has_a_box(build, tmp_path):
    """One static page with an iframe for each of the 7 non-empty sets of {default, a, b}: the generated rules and the two columns (the cat's is
    absent when the card is for every theme), the attribute looped over what a page could ever carry. The page is the one the build writes, in miniature."""
    custom = [{"id": i, "light": {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"}} for i in ("a", "b")]
    theme = {"custom": custom, "offer": ["default", "a", "b"]}
    from test_picture_card import prep
    frames, expected = [], []
    for n in range(1, 4):
        for subset in itertools.combinations(["default", "a", "b"], n):
            card, _ = prep({"before": {"image": TALL}, "themes": list(subset)}, theme=theme)
            cat = '<div class="col-12" id="meme-col">cat</div>' if card.show else ""
            hidden = ' style="display:none"' if card.show else ""
            doc = ("<!doctype html><style>.col-12{width:100px;height:10px}" + card.css(bool(cat)) + "</style>" + cat
                   + '<div class="col-12" id="pcard-col"' + hidden + ">card</div>")
            frames.append(doc)
            expected.append({a: ("card" if (card.show == "" or (a is None and "default" in subset) or (a in subset and a != "default")) else "cat")
                             for a in (None, "default", "a", "b", "junk", "A")})
    html = ("<!doctype html><html><head></head><body>"
            + "".join(f'<iframe id="f{i}" style="width:120px;height:60px" srcdoc="{doc.replace(chr(34), "&quot;")}"></iframe>' for i, doc in enumerate(frames))
            + "</body></html>")
    probe = ("(function () { var out = []; [].forEach.call(document.querySelectorAll('iframe'), function (f) { var d = f.contentDocument, res = {};"
             " [null, 'default', 'a', 'b', 'junk', 'A'].forEach(function (a) { if (a === null) d.documentElement.removeAttribute('data-palette'); else d.documentElement.setAttribute('data-palette', a);"
             " var shown = ['meme-col', 'pcard-col'].filter(function (id) { var e = d.getElementById(id); return e && e.getClientRects().length > 0; });"
             " res[a === null ? 'null' : a] = shown.join('+'); }); out.push(res); }); return out; })()")
    got = run_page(html, tmp_path, NOW, probe)
    assert len(got) == len(expected) == 7
    for i, (res, want) in enumerate(zip(got, expected)):
        for attr, which in want.items():
            assert res["null" if attr is None else attr] == ("pcard-col" if which == "card" else "meme-col"), (i, attr, res, want)


@needs_chrome
def test_the_generated_rules_are_in_the_page_the_browser_loads(build, tmp_path):
    probe = ("(function () { var css = document.getElementById('look-css').textContent; return { show: css.indexOf(%s) >= 0, hide: css.indexOf(%s) >= 0,"
             " inline: document.getElementById('pcard-col').getAttribute('style') }; })()") % (json.dumps(SHOW_MINE), json.dumps(HIDE_MINE))
    assert run_page(page_for(build), tmp_path, NOW, probe, init=init_js(), css=GRID, size=(390, 900)) == {"show": True, "hide": True, "inline": "display:none"}
    assert picture_card.sel("mine") in SHOW_MINE


@needs_chrome
def test_a_theme_with_no_colours_switches_the_memes_like_any_other(build, tmp_path):
    from test_meme_slot import PLAIN_TOML
    page = page_for(build, theme_toml=PLAIN_TOML, card={**CARD, "themes": ["plain"]})
    steps = [(900, LOG % "'first'"), (1100, PICK % "default" + LOG % "'cat'"), (1300, PICK % "plain" + LOG % "'card'")]
    first, cat, card = run_page(page, tmp_path, NOW, "LOG", steps, init=init_js(), css=GRID, size=(390, 900))
    one_meme(first, True), one_meme(cat, False), one_meme(card, True)
    assert first["palette"] == "plain" and cat["palette"] is None and card["palette"] == "plain"
    same_page(first, cat)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_every_text_of_the_rich_page_with_the_card_shown_reaches_4_5_in_the_real_page(build, tmp_path, scheme, lang):
    """The contrast sweep of test_theme_page.py over the whole rich page while the card theme is active: its title, captions, arrow texts, footer
    text and round label count too (a ticked task and the data-is-old line included)."""
    from test_contrast import TICK_TWO
    from test_theme_page import PROBE, SCAN, dark_init, rich_page
    probe = PROBE.replace(json.dumps(SCAN), json.dumps(SCAN + ", #pcard"))
    assert "#pcard" in probe
    page = rich_page(build, lang, PLAIN + toml_of(CARD, "picture_card") + E2E_TOML)
    got = run_page(page, tmp_path, NOW, probe, steps=[(1200, TICK_TWO + " jump(10 * 3600 * 1000);")], size=(390, 900), cdn=True, init=dark_init("mine", scheme))
    assert got["palette"] == "mine" and got["scheme"] == scheme and len(got["texts"]) > 150
    low = [t for t in got["texts"] if t["ratio"] < 4.5]
    assert not low, low
    assert got["ui"]["tick"] >= 3 and got["ui"]["checkedFill"] >= 3 and got["ui"]["mark"] >= 3
    words = [t["text"] for t in got["texts"]]
    assert any(w in words for w in ("Compare", "对比")) and any(w in words for w in ("Before", "之前"))      # the card's own texts were in the sweep
