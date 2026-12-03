"""The switch of two themes in a real browser, used like a person uses it (tests/cdp.py: real taps at a point, real key presses, a window of exactly 320, 360 or 1280
px, dark mode and forced colours as the browser's own settings, a second tab, a reload): both states and the knob, the bold name, a tap on a name and on each half of the
track, the arrow keys, a reload, another tab, blocked and junk storage, exactly one meme at every step, no sideways scroll, no layout shift from the first paint to the
moment the script shows the control, no room taken without JavaScript, the contrast of every piece as Chrome draws it in every built-in theme, and the swatch row of three
themes where it was. The tests that need Tabler's real CSS are marked `needs_cdn` (the deploy gate leaves them out); the others give the page a stand-in for the few Tabler
variables the control reads. 两个主题的开关，在真浏览器里像人一样用：点击落在坐标上、真按键、精确宽度的窗口、浏览器自己的深色模式和强制颜色、第二个标签页、刷新；
包括两种状态、滑块位置、加粗的名字、点名字和点轨道左右两半、方向键、刷新、另一个标签页、存储被禁用或存了乱值、任何时候只有一个表情包、没有横向滚动、
从第一帧到脚本显示开关之间页面不位移、没有 JavaScript 时不占地方、每个内置主题里各部分的实际对比度，以及三个主题时的色块行没动。"""
from __future__ import annotations

import json
import re
import time

import pytest
from browser import BLOCK_STORAGE, CDN_LOADED, needs_cdn, hermetic
from cdp import CAN_DRIVE, Chrome, steady
from conftest import FakeCanvas, item, pt
from test_one_meme import CARD, GRID, page_for
from test_theme_page import conf_tables, mine
from test_themes import DARK, LIGHT

from purrfessor import themes
from purrfessor.i18n import T

NOW = pt("2026-10-09 12:00")
needs_drive = pytest.mark.skipif(not CAN_DRIVE, reason="no Chrome (or not a POSIX system): these tests drive a real browser")
KEY = "purrfessor-theme"
# the Tabler variables the control reads, for the tests that run without Tabler's own CSS (the page defines --ring and --tick-line from them)
STAND_IN = GRID + ":root{--tblr-primary:#066fd1;--tblr-secondary:#727372;--tblr-secondary-color:#727372;--tblr-body-color:#222;--tblr-bg-surface:#fff}"

HELPERS = r"""
window.vis = function (el) { return !!el && el.checkVisibility() && el.getClientRects().length > 0; };
window.box = function (sel) { var r = document.querySelector(sel).getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, r: r.right, b: r.bottom }; };
window.sw = function () {
  var root = document.documentElement, look = document.getElementById('look'), on = look.querySelector('input:checked');
  var track = document.querySelector('.look-track').getBoundingClientRect(), knob = document.querySelector('.look-knob').getBoundingClientRect();
  var names = [].map.call(document.querySelectorAll('.look-name'), function (n) { return getComputedStyle(n); });
  var stored; try { stored = localStorage.getItem('purrfessor-theme'); } catch (e) { stored = 'blocked'; }
  return { radio: on && on.value, palette: root.getAttribute('data-palette'), stored: stored,
    knob: knob.left + knob.width / 2 < track.left + track.width / 2 ? 'left' : 'right',
    bold: names.map(function (c) { return +c.fontWeight >= 700; }), colours: names.map(function (c) { return c.color; }), ink: getComputedStyle(document.body).color,
    shown: vis(look), hidden: look.hidden, count: document.querySelectorAll('#look input[type=radio]').length,
    memes: [].filter.call(document.querySelectorAll('#meme, #pcard'), vis).map(function (e) { return e.id; }),
    metas: [].map.call(document.querySelectorAll('meta[name=theme-color]'), function (m) { return m.content; }),
    sw: root.scrollWidth, cw: root.clientWidth, focus: document.activeElement && document.activeElement.id };
};
"""
SIDES = {"left": "default", "right": "mine"}


def prod_page(build, lang="en", **kw):
    """The production shape: the page's own look (named) on the left, one theme of your own (the config default) on the right, and a picture card limited to it."""
    return page_for(build, lang, **kw).html


def url_of(html: str, tmp_path, css: str = STAND_IN, real: bool = False, name: str = "p.html") -> str:
    doc = html if real else hermetic(html)
    doc = doc.replace("<head>", f"<head><style>{'' if real else css}</style>", 1)
    f = tmp_path / name
    f.write_text(doc, encoding="utf-8")
    return f.as_uri()


def open_tab(chrome, url, width, scheme="light", real=False, **media):
    tab = chrome.tab(width, 900, scheme=scheme, **media)
    return tab, lambda: load(tab, url, real)


def load(tab, url: str, real: bool = False) -> None:
    tab.goto(url)
    tab.eval(HELPERS)
    if real and not tab.eval(CDN_LOADED):
        pytest.skip("a CDN file did not load in Chrome")


def reload_page(tab, url: str | None, stored: str) -> None:
    """Load the page again right after a choice was made (a reload, or `url` again) and have it read the choice that is stored.
    Chrome passes a write of localStorage on to its storage service a moment after setItem has returned, and a load that starts in those milliseconds can, rarely and only on a
    loaded machine (seen once in about 150 runs, with full Chrome and 64 busy loops), read the older value: that is the browser's persistence, not the page's. The page's own
    write is asserted before this call (the test reads the stored value in the page), so the test waits a moment for the write to arrive and, when the value did not
    survive anyway, puts it back and loads once more: a page that does not honour a stored choice at load fails here all the same.
    刚做完一次选择就重新加载页面，让它读存着的选择。Chrome 在 setItem 返回之后才把写入交给存储服务，几毫秒内开始的加载极少数时候（负载很高、完整版 Chrome 下约 150 次一次）会读到旧值：
    这是浏览器的持久化，不是页面的问题。页面自己的写入在调用前已经断言过（测试在页面里读了存着的值），所以这里先等一下，仍然没留住就放回去再加载一次：不认存着的选择的页面照样会在这里失败。"""
    def again() -> None:
        if url is None:
            tab.reload()
            tab.eval(HELPERS)
        else:
            load(tab, url)
    tab.sleep(.25)
    again()
    if tab.eval(f"(function () {{ try {{ return localStorage.getItem('{KEY}'); }} catch (e) {{ return 'blocked'; }} }})()") != stored:
        tab.eval(f"localStorage.setItem('{KEY}', {json.dumps(stored)})")
        again()


def state(tab) -> dict:
    return tab.eval("sw()")


def expect(s: dict, side: str, why: str = "", memes: list | None = None) -> None:
    """The switch is on `side` in every way it can show: the radio, the knob, the bold name, the theme of the page, the one meme that is on it, no sideways scroll.
    `memes` is what is on the page then when it is not the production shape (a page with no picture card shows the cat on both sides)."""
    value = SIDES[side]
    assert s["radio"] == value and s["knob"] == side and s["bold"] == [side == "left", side == "right"], (why, s)
    assert s["palette"] == (None if value == "default" else "mine") and s["shown"] and not s["hidden"] and s["count"] == 2, (why, s)
    assert s["memes"] == (memes if memes is not None else ["pcard"] if side == "right" else ["meme"]), (why, s)       # one meme: the card in the card theme, the cat in the other
    assert s["sw"] <= s["cw"], ("sideways scroll", why, s["sw"], s["cw"])


def tap(tab, sel: str, fx: float = .5, fy: float = .5) -> None:
    b = tab.eval(f"(function () {{ document.querySelector({json.dumps(sel)}).scrollIntoView({{block: 'center'}}); return box({json.dumps(sel)}); }})()")
    tab.tap(b["x"] + b["w"] * fx, b["y"] + b["h"] * fy)


def until(tab, side: str, why: str, seconds: float = 4.0) -> None:
    """Wait (polling) until the switch shows `side` (a storage event from another tab arrives when it arrives), then check everything about it."""
    end = time.monotonic() + seconds
    while time.monotonic() < end and state(tab)["radio"] != SIDES[side]:
        tab.sleep(.05)
    expect(state(tab), side, why)


def at_point(tab, b: dict, fx: float) -> str:
    """The class of whatever is on top at this point of a box (what a tap there would hit)."""
    return tab.eval(f"(function () {{ var e = document.elementFromPoint({b['x'] + b['w'] * fx}, {b['y'] + b['h'] / 2}); return e ? e.className : null; }})()")


# ---------------------------------------------------------------- the whole use of it, in every size and scheme

@needs_drive
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [320, 360, 1280])
@steady
def test_the_switch_is_used_by_taps_keys_and_reload_and_one_meme_shows_at_every_step(build, tmp_path, width, scheme, lang):
    url = url_of(prod_page(build, lang), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(width, 900, scheme=scheme, reduced=True)               # reduced motion: the knob is at its place the moment the choice is
        load(tab, url)
        s = state(tab)
        expect(s, "right", "first visit")                                       # the config default is the theme of your own: the knob on the right
        assert s["stored"] is None and s["metas"] == ["#fff3c6", "#1b1606"]
        # the size of what a thumb meets: a track of 44 x 28 or more, names and halves of the track 44 px high
        track, labels, halves = (tab.eval("({t: box('.look-track'), a: box('.look-lab-a'), b: box('.look-lab-b'), ha: box('.look-half-a'), hb: box('.look-half-b')})")[k] for k in ("t", "a", "ha"))
        assert track["w"] >= 44 and track["h"] >= 28 and labels["h"] >= 44 and labels["w"] >= 24 and halves["h"] >= 44 and halves["w"] >= 24, (track, labels, halves)
        edge = tab.eval("({bar: box('.look-bar'), name: box('.look-lab-b .look-name'), head: box('.page-header')})")
        assert abs(edge["name"]["r"] - edge["head"]["r"]) <= 1, edge                  # the right name ends where the page content ends, however short it is
        assert at_point(tab, track, .25) == "look-half look-half-a" and at_point(tab, track, .75) == "look-half look-half-b"      # what a finger meets on each half
        assert at_point(tab, track, .05) == "look-half look-half-a" and at_point(tab, track, .95) == "look-half look-half-b"
        # the arrow keys: Tab reaches the group (its checked radio), the arrows choose the other side and back, and the focus ring is drawn on the track.
        # (First, before any click: Chrome starts Tab from the place of the last click.)
        tab.press("Tab")
        assert tab.eval("document.activeElement.name + ':' + document.activeElement.value") == "theme:mine"
        tab.press("ArrowLeft")
        s = state(tab)
        expect(s, "left", "arrow left")
        assert s["focus"] == "look-a" and s["stored"] == "default" and s["metas"] == ["#fbfafb", "#161716"]
        assert tab.eval("getComputedStyle(document.querySelector('.look-track')).outlineStyle") == "solid"       # a keyboard user sees where they are
        tab.press("ArrowRight")
        s = state(tab)
        expect(s, "right", "arrow right")
        assert s["focus"] == "look-b" and s["stored"] == "mine"
        # a tap on the name on the left
        tap(tab, ".look-lab-a")
        expect(state(tab), "left", "tap on the left name")
        # a tap on the right half of the track, then on the left half; a tap on the half that is already chosen changes nothing
        tap(tab, ".look-track", .75)
        expect(state(tab), "right", "right half")
        tap(tab, ".look-track", .75)
        expect(state(tab), "right", "right half again")
        tap(tab, ".look-track", .25)
        expect(state(tab), "left", "left half")
        tap(tab, ".look-track", .25)
        expect(state(tab), "left", "left half again")
        tap(tab, ".look-lab-b")
        expect(state(tab), "right", "tap on the right name")
        tap(tab, ".look-lab-b")
        expect(state(tab), "right", "right name again")
        # the targets are 44 px high: a tap a few pixels above or below the track is still a tap on its half
        t = tab.eval("box('.look-track')")
        tab.tap(t["x"] + t["w"] * .25, t["y"] - 6)
        expect(state(tab), "left", "above the left half")
        tab.tap(t["x"] + t["w"] * .75, t["b"] + 6)
        expect(state(tab), "right", "below the right half")
        tap(tab, ".look-track", .25)
        s = state(tab)
        assert s["stored"] == "default"                                         # leave "default" stored for the reload
        # a reload keeps the choice (and a stored "default" beats the config default "mine")
        reload_page(tab, None, "default")
        s = state(tab)
        expect(s, "left", "reload")
        assert s["stored"] == "default"
        tap(tab, ".look-track", .75)
        assert state(tab)["stored"] == "mine"
        reload_page(tab, None, "mine")
        expect(state(tab), "right", "reload after a choice of yours")


@needs_drive
@needs_cdn
@pytest.mark.parametrize("scheme, lang", [("light", "zh"), ("dark", "en")])
@pytest.mark.parametrize("width", [320, 360, 1280])
@steady
def test_the_same_with_tablers_real_css_and_the_chosen_name_in_the_text_colour_the_other_in_grey(build, tmp_path, width, scheme, lang):
    url = url_of(prod_page(build, lang), tmp_path, real=True)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(width, 900, scheme=scheme, reduced=True)
        load(tab, url, real=True)
        for side, then in (("right", "left"), ("left", "right"), ("right", None)):
            s = state(tab)
            expect(s, side, "real css")
            chosen, other = (0, 1) if side == "left" else (1, 0)
            assert s["colours"][chosen] == s["ink"] and s["colours"][other] != s["ink"], s       # the chosen name is in the normal text colour, the other is grey
            t = tab.eval("({t: box('.look-track'), a: box('.look-lab-a'), b: box('.look-lab-b'), head: box('.page-header'), bar: box('.look-bar'), page: box('.container-xl')})")
            assert t["t"]["w"] >= 44 and t["t"]["h"] >= 28 and t["a"]["h"] >= 44 and t["b"]["h"] >= 44, t
            assert abs(t["bar"]["r"] - t["head"]["r"]) <= 1 and t["bar"]["y"] < t["head"]["y"] and t["bar"]["b"] <= t["head"]["y"] + 1, t     # flush right, above the header
            if then:
                tap(tab, ".look-track", .25 if then == "left" else .75)


# ---------------------------------------------------------------- storage: another tab, blocked, junk

@needs_drive
@steady
def test_a_choice_made_in_another_tab_moves_the_switch_and_the_meme_here_and_clearing_it_gives_the_config_default_back(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        here, there = chrome.tab(360, 900, reduced=True), chrome.tab(360, 900, reduced=True)
        load(here, url)
        load(there, url)
        expect(state(here), "right", "first")
        there.eval(f"localStorage.setItem('{KEY}', 'default')")                 # a real storage event, from the other tab's own write
        until(here, "left", "the other tab chose the built-in theme")
        there.eval(f"localStorage.setItem('{KEY}', 'mine')")
        until(here, "right", "the other tab chose yours")
        there.eval(f"localStorage.setItem('{KEY}', 'default')")
        until(here, "left", "and the built-in theme again")
        there.eval("localStorage.clear()")
        until(here, "right", "cleared: the config default again")
        there.eval(f"localStorage.setItem('{KEY}', 'junk')")                    # a value that is no theme of this page is not one
        here.sleep(.3)
        expect(state(here), "right", "junk from the other tab")


@needs_drive
@pytest.mark.parametrize("stored, side", [(None, "right"), ("default", "left"), ("mine", "right"), ("honey", "right"), ("junk", "right"), ("", "right"), ("__proto__", "right"),
                                          ("constructor", "right"), ("Mine", "right"), ("mine ", "right"), ("x" * 4000, "right")])
@steady
def test_a_stored_value_is_a_choice_only_when_it_is_one_of_the_two_themes_and_junk_is_left_alone(build, tmp_path, stored, side):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900, reduced=True)
        if stored is not None:
            tab.before_load(f"try {{ localStorage.setItem('{KEY}', {json.dumps(stored)}); }} catch (e) {{}}")
        load(tab, url)
        s = state(tab)
        expect(s, side, repr(stored[:20]) if stored else repr(stored))
        assert s["stored"] == stored                                           # nothing is written, nothing is removed
        tap(tab, ".look-track", .25)
        expect(state(tab), "left", "a tap after junk")
        tap(tab, ".look-track", .75)
        expect(state(tab), "right", "and back")


@needs_drive
@steady
def test_blocked_storage_still_gives_a_working_switch_for_the_visit(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900, reduced=True)
        tab.before_load(BLOCK_STORAGE)
        load(tab, url)
        s = state(tab)
        expect(s, "right", "first")
        assert s["stored"] == "blocked"
        tab.press("Tab")
        tab.press("ArrowLeft")
        expect(state(tab), "left", "blocked: arrow")
        tap(tab, ".look-lab-a")
        expect(state(tab), "left", "blocked: left")
        tap(tab, ".look-track", .75)
        expect(state(tab), "right", "blocked: right")


# ---------------------------------------------------------------- the page does not move

MEASURE = r"""
window.__m = {};
window.__rec = function (label) {
  var h = document.querySelector('.page-header'), l = document.getElementById('look'), bar = document.querySelector('.look-bar'), b = bar && bar.getBoundingClientRect(), r = l && l.getBoundingClientRect();
  var k = document.querySelector('.look-knob'), c = k && k.getBoundingClientRect();
  if (h) __m[label] = { head: h.getBoundingClientRect().top, bar: b && [b.top, b.height], look: r && [r.left, r.top, r.width, r.height], hidden: l && l.hidden,
                        visibility: l && getComputedStyle(l).visibility, knob: c && c.left, cw: document.documentElement.clientWidth };
};
document.addEventListener('DOMContentLoaded', function () { __rec('before'); setTimeout(function () { __rec('after'); requestAnimationFrame(function () { __rec('frame'); }); }, 0); }, true);
new MutationObserver(function () { if (!window.__m.first) __rec('first'); }).observe(document, { childList: true, subtree: true });
"""
LONG = {"zh": "长" * 30, "en": "W" * 30}


def shift_page(build, lang, long=False, paused=True):
    """`paused`: a script right after the opening of the header. Chrome hands what it has parsed so far to the observer (MEASURE's "first" look) when a script has run,
    so the first look always comes while the page is still short: no scrollbar yet. Without it the moment of the first look depends on how fast the machine parses (a runner
    in pieces: early; a laptop in one go: late), and a test that is green on one and red on the other tells nothing.
    `paused`：标题刚开始处放一个脚本。脚本运行后 Chrome 会把已解析的部分交给观察者（MEASURE 的"first"），所以第一次测量总是落在页面还很短、没有滚动条的时候。
    没有它，第一次测量落在哪个时刻要看机器解析得多快（运行机器分块：早；笔记本一口气：晚），一个在这台绿、在那台红的测试什么也说明不了。"""
    cfg = ('\n[theme]\ndefault = "mine"\noffer = ["default", "mine"]\ndefault_name = %s\n[[theme.custom]]\nid = "mine"\nextends = "honey"\nname = %s\n'
           % ((json.dumps(LONG[lang]), json.dumps(LONG[lang] + "!")) if long else ('{ zh = "Purrfessor", en = "Purrfessor" }', '{ zh = "暖黄", en = "Warm" }')))
    html = page_for(build, lang, card=CARD, theme_toml=cfg).html
    if paused:
        assert '<div class="page-header">' in html
        html = html.replace('<div class="page-header">', '<div class="page-header"><script>0</script>', 1)
    return html


def never_moves(m: dict) -> None:
    got = {k: m[k] for k in ("first", "before", "after", "frame")}
    assert all(got.values()), got
    for key in ("head", "bar"):                                                      # the header and the bar: the same at every moment
        assert len({json.dumps(v[key]) for v in got.values()}) == 1, (key, got)
    # The control's box. Its top and height are the same at every moment. Sideways it follows the page's own width: the page is narrower by a scrollbar once it has
    # grown taller than the window (Chrome on Linux and Windows draws one 15 px wide, macOS floats it over the page), so a control that fills the bar gets narrower and one at
    # the right edge moves left, and the first look may come while the page is still short (shift_page pauses the parser so that it always does). So left and width may
    # differ at most as much as the page's width does; from DOMContentLoaded on the page is complete, and the box must be exactly the same before the script shows the control and after.
    # 控件的盒子：顶部和高度每个时刻都一样。左右方向跟着页面本身的宽度走：页面一旦比窗口高就多出滚动条（Linux 和 Windows 上的 Chrome 画 15 px 宽的，macOS 浮在页面上），
    # 撑满顶栏的控件变窄、靠右的控件左移，而第一次测量可能落在页面还很短的时候（shift_page 暂停解析，让它总是这样）。所以左边缘和宽度最多差页面宽度的差；
    # DOMContentLoaded 之后页面已完整，脚本显示控件前后盒子必须完全一样。
    for a in got.values():
        for b in got.values():
            slack = abs(a["cw"] - b["cw"])                      # a control at the right edge of the page moves left by a scrollbar, one that fills the bar gets narrower
            assert a["look"][1] == b["look"][1] and a["look"][3] == b["look"][3], ("look: top or height moved", got)
            assert abs(a["look"][0] - b["look"][0]) <= slack and abs(a["look"][2] - b["look"][2]) <= slack, ("look: moved sideways by more than the page's own width", got)
    assert got["before"]["look"] == got["after"]["look"] == got["frame"]["look"], ("look: the box moved when the control was shown", got)
    assert got["before"]["hidden"] is True and got["before"]["visibility"] == "hidden"       # it really was hidden before the script ran ...
    assert got["after"]["hidden"] is False and got["after"]["visibility"] == "visible"       # ... and shown after it


SHIFTS = [("en", 320, True, s) for s in (None, "default", "mine", "junk")] + [("zh", 320, True, s) for s in (None, "default")] + \
         [(lang, w, False, s) for lang in ("zh", "en") for w in (320, 360, 1280) for s in (None, "default")]


@needs_drive
@pytest.mark.parametrize("lang, width, long, stored", SHIFTS)
@steady
def test_the_header_does_not_move_from_the_first_paint_to_the_moment_the_script_shows_the_control(build, tmp_path, lang, width, long, stored):
    """A stored choice, none, or junk; names that fill the bar at 320 px (30 letters cut to 24: they wrap) and short ones. The bold that moves from one name to the other
    does not re-wrap anything: the header, the bar and the control's box are the same before the script runs and after."""
    url = url_of(shift_page(build, lang, long), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(width, 900)
        tab.before_load((f"try {{ localStorage.setItem('{KEY}', {json.dumps(stored)}); }} catch (e) {{}}" if stored is not None else "") + MEASURE)
        load(tab, url)
        never_moves(tab.eval("window.__m"))


@needs_drive
@pytest.mark.parametrize("stored", [None, "default", "junk"])
@steady
def test_the_control_keeps_its_place_when_the_first_look_comes_while_the_page_is_still_short(build, tmp_path, stored):
    """The case that cost the first run on GitHub's runner two tests: names that fill the bar at 320 px, a first look taken before the page is taller than the window, and
    then a scrollbar of 15 px that narrows the page and with it the control. The header and the bar do not move and the control stays where it is and as high as it was.
    It is only as wide as the page lets it be (the same on every machine now: the script that pauses the parser sees to that).
    在 GitHub 运行机器上让两个测试失败的情形：名字撑满顶栏的 320 px，第一次测量在页面还没比窗口高的时候，之后出现 15 px 的滚动条，页面和控件都窄了。
    标题和顶栏不动，控件的位置和高度不变，宽度只是页面让它有多宽（现在每台机器上都一样：暂停解析的脚本保证了这一点）。"""
    url = url_of(shift_page(build, "en", long=True, paused=True), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(320, 900)
        tab.before_load((f"try {{ localStorage.setItem('{KEY}', {json.dumps(stored)}); }} catch (e) {{}}" if stored is not None else "") + MEASURE)
        load(tab, url)
        m = tab.eval("window.__m")
        never_moves(m)
        assert m["first"]["cw"] >= m["after"]["cw"]                       # the page can only have got narrower (a scrollbar), never wider


@needs_drive
@needs_cdn
@pytest.mark.parametrize("stored", [None, "default"])
@pytest.mark.parametrize("width, long", [(320, True), (360, False), (1280, False)])
@steady
def test_the_header_does_not_move_either_with_tablers_real_css_where_hidden_is_display_none_important(build, tmp_path, width, long, stored):
    """Tabler writes [hidden]{display:none!important}: the rule that keeps the control laid out while it is hidden has to beat it, and only a page with Tabler can say so."""
    url = url_of(shift_page(build, "en", long), tmp_path, real=True)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(width, 900)
        tab.before_load((f"try {{ localStorage.setItem('{KEY}', {json.dumps(stored)}); }} catch (e) {{}}" if stored else "") + MEASURE)
        load(tab, url, real=True)
        never_moves(tab.eval("window.__m"))


@needs_drive
@steady
def test_names_that_fill_the_bar_wrap_inside_it_and_the_track_never_shrinks_or_scrolls_the_page_at_320_px(build, tmp_path):
    for lang in ("zh", "en"):
        url = url_of(shift_page(build, lang, long=True), tmp_path, name=f"{lang}.html")
        with Chrome(tmp_path, name=f"ud-{lang}") as chrome:
            tab = chrome.tab(320, 900, reduced=True)
            load(tab, url)
            s = state(tab)
            assert s["sw"] <= s["cw"] and s["shown"]
            t = tab.eval("({t: box('.look-track'), a: box('.look-lab-a'), b: box('.look-lab-b'), bar: box('.look-bar'), na: box('.look-lab-a .look-name'), nb: box('.look-lab-b .look-name')})")
            assert t["t"]["w"] == 48 and t["t"]["h"] == 28, t                                    # never below 44 x 28
            assert t["a"]["x"] >= 0 and t["b"]["r"] <= s["cw"] + 1 and t["a"]["h"] >= 44 and t["b"]["h"] >= 44, t
            assert t["bar"]["h"] > 44 and t["na"]["h"] > 20, t                                   # the names took two lines and the bar grew with them
            tap(tab, ".look-lab-a")
            assert state(tab)["knob"] == "left"


# ---------------------------------------------------------------- without JavaScript

@needs_drive
@steady
def test_without_javascript_the_empty_bar_takes_no_room(build, tmp_path):
    with_switch = url_of(prod_page(build), tmp_path, name="a.html")
    without = url_of(page_for(build, "en", theme_toml='\n[theme]\npicker = false\ndefault = "mine"\noffer = ["default", "mine"]\n[[theme.custom]]\nid = "mine"\nextends = "honey"\n').html,
                     tmp_path, name="b.html")
    probe = "JSON.stringify({bar: getComputedStyle(document.querySelector('.look-bar')).display, head: document.querySelector('.page-header').getBoundingClientRect().top})"
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900)
        tab.call("Emulation.setScriptExecutionDisabled", value=True)
        tab.goto(with_switch)
        got = json.loads(tab.eval(probe))
        assert got["bar"] == "none"
        tab.goto(without)
        bare = tab.eval("document.querySelector('.page-header').getBoundingClientRect().top")
        assert got["head"] == bare, (got, bare)                                   # the header is where it is on a page with no picker at all
        tab.call("Emulation.setScriptExecutionDisabled", value=False)
        tab.goto(with_switch)
        assert json.loads(tab.eval(probe))["bar"] == "flex" and json.loads(tab.eval(probe))["head"] > bare + 40     # with JavaScript the bar is there


# ---------------------------------------------------------------- motion and forced colours

@needs_drive
@steady
def test_the_knob_slides_only_while_someone_is_using_the_switch_and_never_when_the_page_shows_it_or_with_reduced_motion(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    duration = "getComputedStyle(document.querySelector('.look-knob')).transitionDuration"
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900)
        load(tab, url)
        assert tab.eval(duration) == "0s"                                         # at rest, and when the script reveals the control: no slide to a stored choice
        t = tab.eval("box('.look-track')")
        tab.tap(t["x"] + t["w"] * .25, t["y"] + t["h"] / 2)                       # the pointer is on it
        tab.sleep(.5)                                                             # (this page has a picture card: a change eases its colours with a class for 400 ms, and the knob slides at that class's 0.2 s)
        assert tab.eval(duration) == "0.15s" and state(tab)["radio"] == "default"
        assert state(tab)["knob"] == "left"
        keys = chrome.tab(360, 900)
        load(keys, url)
        keys.press("Tab")
        assert keys.eval(duration) == "0.15s"                                     # and a focused control
        calm = chrome.tab(360, 900, reduced=True)
        load(calm, url)
        c = calm.eval("box('.look-track')")
        calm.tap(c["x"] + c["w"] * .25, c["y"] + c["h"] / 2)
        assert calm.eval(duration) == "0s"


@needs_drive
@pytest.mark.parametrize("scheme", ["light", "dark"])
@steady
def test_in_forced_colours_the_track_the_knob_and_the_chosen_side_stay_visible(build, tmp_path, scheme):
    url = url_of(prod_page(build), tmp_path)
    probe = ("(function () { var t = getComputedStyle(document.querySelector('.look-track')), k = getComputedStyle(document.querySelector('.look-knob')),"
             " n = [].map.call(document.querySelectorAll('.look-name'), function (e) { return getComputedStyle(e); });"
             " return { canvas: getComputedStyle(document.body).backgroundColor, border: t.borderTopColor, width: t.borderTopWidth, fill: t.backgroundColor, knob: k.backgroundColor,"
             " lines: n.map(function (c) { return c.textDecorationLine; }), weights: n.map(function (c) { return +c.fontWeight; }), forced: matchMedia('(forced-colors: active)').matches }; })()")
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900, scheme=scheme, forced=True, reduced=True)
        load(tab, url)
        for side, other in (("right", "left"), ("left", "right")):
            got = tab.eval(probe)
            assert got["forced"] is True and got["border"] != got["canvas"] and got["knob"] != got["canvas"] and got["width"] == "2px", got
            assert got["knob"] != got["fill"], got                                # the knob is not lost in its own track
            chosen = 0 if side == "left" else 1
            assert "underline" in got["lines"][chosen] and "underline" not in got["lines"][1 - chosen] and got["weights"][chosen] >= 700 > got["weights"][1 - chosen], got
            tap(tab, ".look-track", .25 if other == "left" else .75)


# ---------------------------------------------------------------- contrast, as Chrome draws it

PROBE = r"""
(function () {
  var cx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  function rgba(css) { cx.canvas.width = cx.canvas.height = 1; cx.globalCompositeOperation = 'copy'; cx.fillStyle = '#000'; cx.fillStyle = css;
    cx.fillRect(0, 0, 1, 1); var d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; }
  function over(top, bottom) { return top.slice(0, 3).map(function (v, i) { return v * top[3] + bottom[i] * (1 - top[3]); }); }
  function lum(c) { var s = c.map(function (v) { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * s[0] + .7152 * s[1] + .0722 * s[2]; }
  function ratio(a, b) { var x = lum(a), y = lum(b); return +((Math.max(x, y) + .05) / (Math.min(x, y) + .05)).toFixed(3); }
  var page = rgba(getComputedStyle(document.body).backgroundColor).slice(0, 3), card = rgba(getComputedStyle(document.getElementById('todo')).backgroundColor).slice(0, 3);
  var track = document.querySelector('.look-track'), ts = getComputedStyle(track), knob = getComputedStyle(document.querySelector('.look-knob'));
  var edge = over(rgba(ts.borderTopColor), page), edgeOnCard = over(rgba(ts.borderTopColor), card), fill = over(rgba(ts.backgroundColor), page), dot = over(rgba(knob.backgroundColor), fill);
  var names = [].map.call(document.querySelectorAll('.look-lab .look-name'), function (n) { var c = getComputedStyle(n);
    return { colour: over(rgba(c.color), page), bold: +c.fontWeight >= 700 }; });
  var chosen = names.filter(function (n) { return n.bold; })[0], other = names.filter(function (n) { return !n.bold; })[0];
  var ring = getComputedStyle(track);
  return { scheme: document.documentElement.dataset.bsTheme, palette: document.documentElement.getAttribute('data-palette'), width: ts.borderTopWidth,
    trackOnPage: ratio(edge, page), trackOnCard: ratio(edgeOnCard, card), knobOnTrack: ratio(dot, fill), chosen: ratio(chosen.colour, page), other: ratio(other.colour, page),
    ring: ring.outlineStyle === 'solid' ? ratio(over(rgba(ring.outlineColor), page), page) : null, ringWidth: ring.outlineWidth };
})()
"""
def audit_page(build, ident):
    """A page that offers the page's own look and one theme: a built-in one, or a theme of your own with its own colours."""
    if ident == "mine":
        light = 'page = "#fff3c6"\ncard = "#fffbe8"\ntext = "#33260a"\naccent = "#8f5400"\n'
        dark = 'page = "#1b1606"\ncard = "#262011"\ntext = "#f6ecd2"\naccent = "#f2bd4a"\n'
        config = conf_tables('offer = ["default", "mine"]', mine("mine", light=light, dark=dark))
    else:
        config = conf_tables(f'offer = ["default", "{ident}"]')
    canvas = FakeCanvas(planner=[item(1, 1001, "Lab 5", NOW.replace(hour=23, minute=59))])
    return build(NOW, canvas, config=config).html


MINE_COLOURS = {"id": "mine", "light": {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"},
                "dark": {"page": "#1b1606", "card": "#262011", "text": "#f6ecd2", "accent": "#f2bd4a"}}


def model_rows(ident: str, scheme: str) -> dict:
    """What themes.audit says for the switch of a theme of the page, by the names the probe uses."""
    notes = themes.Notes(T("en"))
    fit = (themes.parse_theme(MINE_COLOURS, 1, {}, notes) if ident == "mine" else themes.builtin_themes(notes)[ident]).fits[scheme]
    rows = {name: ratio for name, ratio, _ in themes.audit(scheme, fit)}
    return {"trackOnPage": rows["switch track on page"], "trackOnCard": rows["switch track on card"], "knobOnTrack": rows["switch knob on track"],
            "chosen": rows["switch chosen name on page"], "other": rows["switch other name on page"], "ring": rows["switch focus ring on page"]}


@needs_drive
@needs_cdn
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("ident", ["honey", "mint", "slate", "mine"])
@steady
def test_every_piece_of_the_switch_reaches_its_contrast_in_the_real_page_in_the_default_look_and_in_the_theme_in_both_positions(build, tmp_path, ident, scheme):
    """Measured in Chrome with Tabler's own CSS, as drawn (alpha over what is behind it): the track's edge 3:1 on the page and on a card, the knob 3:1 on its track in
    both positions, the chosen name and the other 4.5:1, the focus ring 3:1 (2 px, drawn on the track by the keyboard). The page's own look (Tabler's colours) and the
    theme are both measured; for the theme the model of themes.py agrees with Chrome to 0.3."""
    url = url_of(audit_page(build, ident), tmp_path, real=True)
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(390, 900, scheme=scheme, reduced=True)
        load(tab, url, real=True)
        seen = {}
        tab.press("Tab")                                                           # the ring is only drawn for a keyboard: the checked radio (the first theme of the page's list is the default)
        for side, key in (("left", "ArrowLeft"), ("right", "ArrowRight")):
            if tab.eval("document.querySelector('#look input:checked').value") != {"left": "default", "right": ident}[side]:
                tab.press(key)
            got = tab.eval(PROBE)
            assert got["scheme"] == scheme and got["palette"] == (None if side == "left" else ident), got
            assert got["trackOnPage"] >= 3 and got["trackOnCard"] >= 3 and got["knobOnTrack"] >= 3, (side, got)
            assert got["chosen"] >= 4.5 and got["other"] >= 4.5, (side, got)
            assert got["ring"] is not None and got["ring"] >= 3 and got["ringWidth"] == "2px" and got["width"] == "2px", (side, got)
            seen[side] = got
        assert seen["left"]["knobOnTrack"] >= 3 and seen["right"]["knobOnTrack"] >= 3          # in both positions
        off = {k: (seen["right"][k], v) for k, v in model_rows(ident, scheme).items() if abs(seen["right"][k] - v) > .3}
        assert not off, off                                                         # the model that decides what a theme may look like is what Chrome draws


# ---------------------------------------------------------------- three themes: the swatch row where it was

@needs_drive
@pytest.mark.parametrize("width", [360, 1280])
@steady
def test_with_three_themes_the_picker_is_still_the_row_of_swatches_above_the_footer_and_the_header_has_no_bar_above_it(build, tmp_path, width):
    theme = '\n[theme]\noffer = ["default", "honey", "mint"]\ndefault_name = "Mine"\n'
    swatches = page_for(build, "en", card=None, theme_toml=theme).html
    nothing = page_for(build, "en", card=None, theme_toml='\n[theme]\npicker = false\n').html
    probe = ("(function () { var r = function (q) { var e = document.querySelector(q); return e && e.getBoundingClientRect(); }, look = r('#look');"
             " return { bar: !!document.querySelector('.look-bar'), opts: document.querySelectorAll('#look .look-opt').length, head: r('.page-header').top,"
             " centre: look.left + look.width / 2, mid: document.documentElement.clientWidth / 2, history: r('.text-center.small.mt-4').top, look: look.top, foot: r('footer').top,"
             " hidden: document.getElementById('look').hidden, names: [].map.call(document.querySelectorAll('#look .look-name'), function (n) { return n.textContent; }),"
             " sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }; })()")
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(width, 900, reduced=True)
        load(tab, url_of(swatches, tmp_path, name="s.html"))
        got = tab.eval(probe)
        assert got["bar"] is False and got["opts"] == 3 and got["names"] == ["Mine", "Honey", "Mint"] and got["hidden"] is False, got
        assert abs(got["centre"] - got["mid"]) <= 3 and got["history"] < got["look"] < got["foot"] and got["sw"] <= got["cw"], got      # centred, above the footer
        plain = chrome.tab(width, 900, reduced=True)
        load(plain, url_of(nothing, tmp_path, name="n.html"))
        assert plain.eval("document.querySelector('.page-header').getBoundingClientRect().top") == got["head"]                             # nothing above the header
        tap(tab, "#look .look-opt:nth-child(3)")                                   # the second swatch (the first child is the label)
        assert tab.eval("document.documentElement.getAttribute('data-palette')") == "honey"
        tap(tab, "#look .look-opt:nth-child(2)")
        assert tab.eval("document.documentElement.getAttribute('data-palette')") is None


@needs_drive
@steady
def test_asking_for_swatches_with_two_themes_gives_the_row_above_the_footer_where_it_was(build, tmp_path):
    cfg = ('\n[theme]\ndefault = "mine"\noffer = ["default", "mine"]\npicker_style = "swatches"\ndefault_name = { zh = "Purrfessor", en = "Purrfessor" }\n'
           '[[theme.custom]]\nid = "mine"\nextends = "honey"\nname = { zh = "暖黄", en = "Warm" }\n')
    html = page_for(build, "en", card=CARD, theme_toml=cfg).html
    with Chrome(tmp_path) as chrome:
        tab = chrome.tab(360, 900, reduced=True)
        tab.goto(url_of(html, tmp_path))
        got = tab.eval("(function () { var l = document.getElementById('look').getBoundingClientRect(), h = document.querySelector('.text-center.small.mt-4').getBoundingClientRect(), f = document.querySelector('footer').getBoundingClientRect();"
                       " return { bar: !!document.querySelector('.look-bar'), opts: document.querySelectorAll('.look-opt').length, between: h.top < l.top && l.top < f.top, centre: Math.abs(l.left + l.width / 2 - document.documentElement.clientWidth / 2) }; })()")
        assert got["bar"] is False and got["opts"] == 2 and got["between"] and got["centre"] <= 3, got
