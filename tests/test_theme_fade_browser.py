"""How a change of theme eases, in a real browser and in real time (a pretended clock does not drive a view transition): at load nothing eases (no class, no animation, no
transition on the body or a card); a change made by tapping or by keys uses the browser's own View Transitions API (one call, the new look applied inside it, the cross-fade
at the duration of the stylesheet, one meme at the end); without the API, or when it throws, the class on <html> for 400 ms; reduced motion (also turned on or off while the
page is open) neither; a page with a picture card (the cat and the card differ in height) never cross-fades, because the cross-fade would draw everything below that place twice: it
eases the colours with the class; two quick changes end in the last one with no unhandled rejection; a change from another tab is at once; the swatch row eases as the switch does.
The tests that need Tabler's real CSS are marked `needs_cdn`. 换主题时怎样过渡，在真浏览器里、用真实时间（假时钟驱动不了视图过渡）：加载时什么都不过渡（没有类、没有动画、
body 和卡片上没有 transition）；点击或按键引起的变化用浏览器自带的 View Transitions API（调用一次、新外观在回调里应用、淡入淡出的时长是样式表写的、最后只有一个表情包）；
没有这个 API 或调用出错时，给 <html> 加 400 毫秒的类；减少动效（包括页面打开时开关它）两样都不用；有对比图卡片的页面（卡片和猫猫高度不同）从不整页淡入淡出，否则那个位置下面的内容会画两遍，
改用类让颜色渐变；连续两次切换停在最后一次且没有未处理的拒绝；别的标签页引起的变化立刻生效；
色块行和开关一样会过渡。需要 Tabler 真实 CSS 的测试标了 `needs_cdn`。"""
from __future__ import annotations

import json
import time

import pytest
from browser import needs_cdn
from cdp import Chrome, steady
from test_one_meme import page_for
from test_theme_switch_browser import KEY, SIDES, expect, load, needs_drive, prod_page, reload_page, state, tap, until, url_of

# A watcher that runs before the page's own scripts: it counts the calls of startViewTransition (and what the palette was right after each update callback), records every
# change of the class of <html> and every unhandled rejection. WITH_API leaves the API there and counts its calls, NO_API removes it before the page looks for it, THROWS makes it throw.
WATCH = r"""
(function () {
  window.__vt = { calls: 0, palettes: [] }; window.__cls = []; window.__rej = [];
  window.addEventListener('unhandledrejection', function (e) { __rej.push(String(e.reason)); });
  new MutationObserver(function (list) { list.forEach(function (r) { if (r.target === document.documentElement) __cls.push(r.target.className); }); })
    .observe(document, { attributes: true, attributeFilter: ['class'], subtree: true });
  var orig = Document.prototype.startViewTransition;
  API
})();
"""
WITH_API = """if (!orig) return;
  Document.prototype.startViewTransition = function (cb) {
    __vt.calls++;
    return orig.call(this, function () { var r = cb.apply(this, arguments); __vt.palettes.push(document.documentElement.getAttribute('data-palette')); return r; });
  };"""
NO_API = "delete Document.prototype.startViewTransition;"
THROWS = "Document.prototype.startViewTransition = function () { __vt.calls++; throw new Error('not now'); };"


def watch(api: str = WITH_API) -> str:
    return WATCH.replace("API", api)


def plain_page(build, lang="en", **kw) -> str:
    """The production shape without the picture card: the cat is on both sides, so the page has the same height in both themes (a cross-fade can be used)."""
    return prod_page(build, lang, card=None, **kw)


def plain(s: dict, side: str, why: str = "") -> None:
    expect(s, side, why, memes=["meme"])


def until_plain(tab, side: str, why: str, seconds: float = 4.0) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end and state(tab)["radio"] != SIDES[side]:
        tab.sleep(.05)
    plain(state(tab), side, why)


def tab_of(chrome, url, width=360, scheme="light", api=WITH_API, stored=None, real=False, **media):
    """A tab that watches the page, with a stored choice (or none), the page loaded."""
    tab = chrome.tab(width, 900, scheme=scheme, **media)
    tab.before_load((f"try {{ localStorage.setItem('{KEY}', {json.dumps(stored)}); }} catch (e) {{}}" if stored is not None else "") + watch(api))
    load(tab, url, real)
    return tab


def seen(tab, ms: int = 1200):
    """Polls for `ms` for animations on the ::view-transition pseudo-elements; what the first one looked like (or None)."""
    return tab.eval("new Promise(function (r) { var t0 = performance.now(), found = null, iv = setInterval(function () {"
                    " var as = document.getAnimations().filter(function (a) { return a.effect && /view-transition/.test(a.effect.pseudoElement || ''); });"
                    " if (as.length && !found) found = { names: as.map(function (a) { return a.effect.pseudoElement; }), ms: as.map(function (a) { return a.effect.getTiming().duration; }),"
                    " css: getComputedStyle(document.documentElement, '::view-transition-old(root)').animationDuration };"
                    f" if (performance.now() - t0 > {ms}) {{ clearInterval(iv); r(found); }} }}, 8); }})")


def watched(tab) -> dict:
    return tab.eval("({ calls: __vt.calls, palettes: __vt.palettes, cls: __cls, rej: __rej, now: document.documentElement.className,"
                    " live: document.getAnimations().filter(function (a) { return a.effect && /view-transition/.test(a.effect.pseudoElement || ''); }).length })")


def durations(tab) -> dict:
    return tab.eval("(function () { var d = function (q) { var e = document.querySelector(q); return e ? getComputedStyle(e).transitionDuration : null; };"
                    " return { html: d('html'), body: d('body'), card: d('.card'), header: d('.page-header'), anim: document.getAnimations().length }; })()")


# ---------------------------------------------------------------- at load nothing eases

@needs_drive
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("stored", [None, "default", "mine", "junk"])
@steady
def test_at_load_nothing_eases_no_class_no_view_transition_no_transition_on_the_body_or_a_card(build, tmp_path, lang, stored):
    url = url_of(prod_page(build, lang), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, stored=stored)
        got = watched(tab)
        assert got["cls"] == [] and got["now"] == "" and got["calls"] == 0 and got["live"] == 0 and got["rej"] == [], got               # the class never was on, not even for a moment
        assert durations(tab) == {"html": "0s", "body": "0s", "card": "0s", "header": "0s", "anim": 0}
        expect(state(tab), "left" if stored == "default" else "right", f"stored {stored!r}")


@needs_drive
@needs_cdn
@steady
def test_at_load_with_tablers_real_css_the_page_has_the_same_transitions_with_the_easing_in_it_as_without(build, tmp_path):
    """Tabler gives some elements transitions of their own; the easing adds none: every duration is the one of the same page without a picker."""
    with_picker = page_for(build, "en", card=None, theme_toml='\n[theme]\noffer = ["default", "honey", "mint"]\n').html
    without = page_for(build, "en", card=None, theme_toml='\n[theme]\npicker = false\n').html
    got = []
    with Chrome(tmp_path) as chrome:
        for html, name in ((with_picker, "a.html"), (without, "b.html")):
            tab = tab_of(chrome, url_of(html, tmp_path, real=True, name=name), real=True)
            assert watched(tab)["cls"] == [] and watched(tab)["now"] == ""
            got.append({k: v for k, v in durations(tab).items() if k != "anim"})
    assert got[0] == got[1], got


# ---------------------------------------------------------------- with the API

@needs_drive
@pytest.mark.parametrize("scheme", ["light", "dark"])
@steady
def test_a_tap_starts_one_view_transition_that_cross_fades_the_page_at_the_stylesheets_duration_slides_the_knob_and_ends_with_one_meme(build, tmp_path, scheme):
    """On a page with no picture card: the cat is on both sides, so the page has the same height in both themes. The knob has a name of its own: it slides from one
    side to the other instead of two knobs blending."""
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, scheme=scheme)
        assert tab.eval("typeof document.startViewTransition") == "function"
        plain(state(tab), "right", "first")
        tap(tab, ".look-half-a")                                                                  # a real tap on the left half
        found = seen(tab)
        assert found is not None, "no animation on a ::view-transition pseudo-element: the page did not cross-fade"
        fades = {n: d for n, d in zip(found["names"], found["ms"]) if n.endswith("-old(root)") or n.endswith("-new(root)")}       # (the group of the root has a duration of the browser's own)
        assert set(fades) == {"::view-transition-new(root)", "::view-transition-old(root)"} and set(fades.values()) == {350} and found["css"] == "0.35s", found
        assert "::view-transition-group(look-knob)" in found["names"], found["names"]               # the knob moves as a group of its own
        tab.sleep(.3)
        got = watched(tab)
        assert got["calls"] == 1 and got["palettes"] == [None] and got["cls"] == [] and got["rej"] == [] and got["now"] == "" and got["live"] == 0, got   # the new look was in place when the callback returned
        s = state(tab)
        plain(s, "left", "after the cross-fade")
        assert s["stored"] == "default" and s["metas"] == (["#fbfafb", "#161716"])
        tap(tab, ".look-half-b")                                                                  # and back, the other way
        assert seen(tab, 700) is not None
        tab.sleep(.3)
        plain(state(tab), "right", "and back")
        got = watched(tab)
        assert got["calls"] == 2 and got["palettes"] == [None, "mine"] and got["rej"] == [] and got["now"] == ""


@needs_drive
@pytest.mark.parametrize("scheme", ["light", "dark"])
@steady
def test_the_knob_is_a_group_of_the_transition_only_when_the_device_does_not_ask_for_reduced_motion(build, tmp_path, scheme):
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        for media, name in (({}, "look-knob"), ({"reduced": True}, "none")):
            tab = tab_of(chrome, url, scheme=scheme, **media)
            assert tab.eval("getComputedStyle(document.querySelector('.look-knob')).viewTransitionName") == name
            tab.close()


@needs_drive
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("api", [WITH_API, NO_API], ids=["api", "no-api"])
@steady
def test_on_a_page_with_a_picture_card_a_change_eases_the_colours_with_the_class_and_never_cross_fades_the_page(build, tmp_path, api, scheme):
    """The cat and the card differ in height: a cross-fade would blend two pictures of a page whose layout has already moved, and draw everything below the meme twice.
    So the page has no view transition at all, with the API there or not: the class eases the colours, the new meme is there at once, one meme at the end, both ways."""
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, scheme=scheme, api=api)
        expect(state(tab), "right", "first")
        for side, half, other in (("left", ".look-half-a", "the cat"), ("right", ".look-half-b", "the card")):
            tap(tab, half)
            right_after = tab.eval("({ cls: document.documentElement.className, palette: document.documentElement.getAttribute('data-palette'),"
                                   " body: getComputedStyle(document.body).transitionDuration })")
            assert right_after["cls"] == "look-fade" and right_after["palette"] == (None if side == "left" else "mine"), (other, right_after)
            assert right_after["body"].split(", ").count("0.3s") == 7, right_after
            assert seen(tab, 700) is None, f"{other}: a view transition played on a page whose layout moves"             # nothing is drawn twice: there is no picture of the old page
            tab.sleep(.1)
            expect(state(tab), side, other)
            got = watched(tab)
            assert got["calls"] == 0 and got["now"] == "" and got["rej"] == [], (other, got)                            # the API was never asked, and the class went
        assert watched(tab)["cls"] == ["look-fade", "", "look-fade", ""]


@needs_drive
@steady
def test_a_card_that_is_shown_only_in_some_themes_makes_the_height_change_with_no_cat_on_the_page_the_same_way(build, tmp_path):
    """With the cat turned off the card still appears and disappears (the whole card is the height that changes): the same class, no view transition."""
    url = url_of(prod_page(build, features="meme = false"), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url)
        assert state(tab)["memes"] == ["pcard"] and tab.eval("!!document.getElementById('meme-col')") is False
        tap(tab, ".look-half-a")
        assert tab.eval("document.documentElement.className") == "look-fade"
        assert seen(tab, 700) is None
        tab.sleep(.1)
        s = state(tab)
        expect(s, "left", "the card is gone", memes=[])
        assert watched(tab)["calls"] == 0 and watched(tab)["now"] == ""
        tap(tab, ".look-half-b")
        tab.sleep(.6)
        expect(state(tab), "right", "and back")
        assert watched(tab)["calls"] == 0 and watched(tab)["now"] == ""


@needs_drive
@steady
def test_the_first_choice_of_a_visit_with_nothing_stored_eases_and_is_stored(build, tmp_path):
    url = url_of(plain_page(build, "zh"), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url)
        tap(tab, ".look-lab-a")                                                                   # a tap on the name works as a tap on the half
        assert seen(tab) is not None
        until_plain(tab, "left", "the name of the built-in theme")
        assert watched(tab)["calls"] == 1 and state(tab)["stored"] == "default"
        reload_page(tab, url, "default")                                                          # and the next load shows it at once (the choice is stored)
        plain(state(tab), "left", "reload")
        assert watched(tab)["cls"] == [] and watched(tab)["calls"] == 0


# ---------------------------------------------------------------- without the API, or when it throws

@needs_drive
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("api", [NO_API, THROWS], ids=["no-api", "api-throws"])
@steady
def test_without_a_working_api_a_change_puts_a_class_on_the_page_for_about_400_ms_that_eases_the_colours(build, tmp_path, api, scheme):
    url = url_of(plain_page(build), tmp_path)                                                       # (a page with a card uses the class whatever the API does: that is the test above)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, scheme=scheme, api=api)
        if api == NO_API:
            assert tab.eval("typeof document.startViewTransition") == "undefined"
        assert watched(tab)["cls"] == [] and durations(tab)["body"] == "0s"
        tap(tab, ".look-half-a")
        right_after = tab.eval("({ cls: document.documentElement.className, palette: document.documentElement.getAttribute('data-palette'),"
                               " body: getComputedStyle(document.body).transitionDuration, card: getComputedStyle(document.querySelector('.card')).transitionProperty,"
                               " knob: getComputedStyle(document.querySelector('.look-knob')).transitionDuration })")
        assert right_after["cls"] == "look-fade" and right_after["palette"] is None, right_after                 # the new look and the class come in the same turn
        assert right_after["body"].split(", ").count("0.3s") == 7 and "background-color" in right_after["card"] and right_after["knob"].endswith("0.2s"), right_after
        tab.sleep(.2)
        assert tab.eval("document.documentElement.className") == "look-fade"                                   # still easing
        tab.sleep(.4)                                                                              # 600 ms after the tap
        got = watched(tab)
        assert got["cls"] == ["look-fade", ""] and got["now"] == "" and got["rej"] == [], got                    # on once, off once, never stuck
        assert durations(tab)["body"] == "0s"
        plain(state(tab), "left", "after the class went")
        assert got["calls"] == (1 if api == THROWS else 0)


@needs_drive
@steady
def test_the_class_is_pushed_back_by_a_second_change_and_is_never_left_on_the_page(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, api=NO_API)
        tap(tab, ".look-half-a")
        tab.sleep(.25)
        tap(tab, ".look-half-b")                                                                   # 250 ms later: the class has 400 ms from here
        tab.sleep(.3)                                                                              # 550 ms after the first tap: past its 400, inside the second's
        assert tab.eval("document.documentElement.className") == "look-fade"
        tab.sleep(.3)
        got = watched(tab)
        assert got["cls"] in (["look-fade", "look-fade", ""], ["look-fade", ""]) and got["now"] == ""                          # (the second add writes the attribute again: it is a mutation, not a change)
        expect(state(tab), "right", "the last choice")


# ---------------------------------------------------------------- reduced motion

@needs_drive
@steady
def test_with_reduced_motion_a_change_is_at_once_with_no_class_and_no_view_transition(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, reduced=True)
        assert tab.eval("matchMedia('(prefers-reduced-motion: reduce)').matches") is True
        tap(tab, ".look-half-a")
        expect(state(tab), "left", "at once, in the turn of the tap")                                # no waiting for a frame
        got = watched(tab)
        assert got["calls"] == 0 and got["cls"] == [] and got["now"] == "" and got["live"] == 0, got
        assert durations(tab)["body"] == "0s"
        tap(tab, ".look-half-b")
        expect(state(tab), "right", "and back")
        assert watched(tab)["calls"] == 0 and watched(tab)["cls"] == []


@needs_drive
@steady
def test_the_setting_is_asked_at_each_change_so_turning_it_off_and_on_while_the_page_is_open_counts(build, tmp_path):
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, reduced=True)
        tap(tab, ".look-half-a")
        plain(state(tab), "left", "reduced: at once")
        assert watched(tab)["calls"] == 0
        tab.emulate(reduced=False)                                                                 # the person turns "reduce motion" off while the page is open
        tap(tab, ".look-half-b")
        assert seen(tab, 700) is not None
        tab.sleep(.3)
        plain(state(tab), "right", "eased")
        assert watched(tab)["calls"] == 1
        tab.emulate(reduced=True)                                                                  # and on again
        tap(tab, ".look-half-a")
        plain(state(tab), "left", "at once again")
        got = watched(tab)
        assert got["calls"] == 1 and got["cls"] == [] and got["rej"] == []


@needs_drive
@steady
def test_with_reduced_motion_and_no_api_the_class_is_not_used_either(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, api=NO_API, reduced=True)
        tap(tab, ".look-half-a")
        expect(state(tab), "left", "at once")
        tab.sleep(.6)
        assert watched(tab)["cls"] == []


# ---------------------------------------------------------------- two quick changes

@needs_drive
@pytest.mark.parametrize("api", [WITH_API, NO_API], ids=["api", "no-api"])
@steady
def test_three_quick_key_presses_end_in_the_last_choice_with_the_switch_the_page_and_the_storage_agreeing(build, tmp_path, api):
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, api=api)
        tab.press("Tab")                                                                           # the checked radio (the right side) has the focus
        for key in ("ArrowLeft", "ArrowRight", "ArrowLeft"):
            tab.press(key)
        tab.sleep(.9)
        s = state(tab)
        plain(s, "left", "the last of three quick choices")
        assert s["stored"] == "default" and s["metas"] == ["#fbfafb", "#161716"]
        got = watched(tab)
        assert got["now"] == "" and got["rej"] == [] and got["calls"] == (3 if api == WITH_API else 0), got       # a skipped transition rejects its promises: nobody sees it
        tab.press("ArrowRight")
        tab.press("ArrowLeft")                                                                     # two: back where it was
        tab.sleep(.9)
        plain(state(tab), "left", "two quick changes end where they began")
        assert watched(tab)["rej"] == [] and watched(tab)["now"] == ""


@needs_drive
@pytest.mark.parametrize("api", [WITH_API, NO_API], ids=["api", "no-api"])
@steady
def test_two_changes_in_the_same_turn_end_in_the_last_one(build, tmp_path, api):
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url, api=api)
        tab.eval("document.getElementById('look-a').click(); document.getElementById('look-b').click(); document.getElementById('look-a').click();")
        tab.sleep(.9)
        s = state(tab)
        plain(s, "left", "click, click, click in one turn")
        assert s["stored"] == "default"
        got = watched(tab)
        assert got["now"] == "" and got["rej"] == [] and got["calls"] == (3 if api == WITH_API else 0)
        if api == WITH_API:
            assert got["palettes"][-1] is None                                                     # the last update callback left the page in the last choice


@needs_drive
@steady
def test_a_second_tap_while_the_page_cross_fades_is_taken_or_ignored_and_either_way_the_switch_the_page_and_the_storage_agree(build, tmp_path):
    """The browser keeps taps away from the page while a view transition shows its pictures (about 0.35 s; `pointer-events:none` on its pseudo-elements does not change that
    in Chrome): the second tap of a quick pair may be lost. Nothing may be half done."""
    url = url_of(plain_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        for gap in (0, .03, .12, .3, .6):
            tab = tab_of(chrome, url)
            tap(tab, ".look-half-a")
            time.sleep(gap)
            tap(tab, ".look-half-b")
            tab.sleep(1)
            s = state(tab)
            side = "left" if s["radio"] == "default" else "right"
            plain(s, side, f"gap {gap}")
            assert s["stored"] == s["radio"], (gap, s)
            assert watched(tab)["now"] == "" and watched(tab)["rej"] == []
            tab.close()


@needs_drive
@steady
def test_on_a_page_with_a_picture_card_a_second_tap_is_never_lost_because_nothing_covers_the_page(build, tmp_path):
    """The class eases the real page, so a tap lands on the label under the finger at every moment: the last of two taps always wins."""
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        for gap in (0, .03, .12, .3, .6):
            tab = tab_of(chrome, url)
            tap(tab, ".look-half-a")
            time.sleep(gap)
            tap(tab, ".look-half-b")
            tab.sleep(.7)
            s = state(tab)
            expect(s, "right", f"gap {gap}")
            assert s["stored"] == "mine"
            assert watched(tab)["now"] == "" and watched(tab)["rej"] == [] and watched(tab)["calls"] == 0
            tab.close()


# ---------------------------------------------------------------- another tab, the swatch row

@needs_drive
@steady
def test_a_change_from_another_tab_is_at_once_with_no_class_and_no_view_transition(build, tmp_path):
    url = url_of(prod_page(build), tmp_path)
    with Chrome(tmp_path) as chrome:
        here, there = tab_of(chrome, url), tab_of(chrome, url)
        there.eval(f"localStorage.setItem('{KEY}', 'default')")
        until(here, "left", "the other tab chose the built-in theme")
        got = watched(here)
        assert got["calls"] == 0 and got["cls"] == [] and got["now"] == "" and got["live"] == 0, got
        there.eval("localStorage.clear()")
        until(here, "right", "cleared")
        assert watched(here)["calls"] == 0 and watched(here)["cls"] == []


THREE = '\n[theme]\noffer = ["default", "honey", "mint"]\ndefault_name = "Mine"\n'


@needs_drive
@pytest.mark.parametrize("api", [WITH_API, NO_API], ids=["api", "no-api"])
@pytest.mark.parametrize("width", [360, 1280])
@steady
def test_the_swatch_row_eases_as_the_switch_does_and_the_page_without_a_choice_stays_instant_at_load(build, tmp_path, api, width):
    html = page_for(build, "en", card=None, theme_toml=THREE).html
    with Chrome(tmp_path) as chrome:
        tab = tab_of(chrome, url_of(html, tmp_path), width=width, api=api)
        assert tab.eval("!!document.querySelector('.look-bar') + ':' + document.querySelectorAll('#look .look-opt').length") == "false:3"
        assert watched(tab)["cls"] == [] and durations(tab)["body"] == "0s"
        tap(tab, "#look .look-opt:nth-child(3)")
        if api == NO_API:
            assert tab.eval("document.documentElement.className + ':' + document.documentElement.getAttribute('data-palette')") == "look-fade:honey"
        else:
            assert seen(tab, 700) is not None
        tab.sleep(.6)
        got = watched(tab)
        assert tab.eval("document.documentElement.getAttribute('data-palette')") == "honey" and got["now"] == "" and got["rej"] == []
        assert got["calls"] == (1 if api == WITH_API else 0) and got["cls"] == ([] if api == WITH_API else ["look-fade", ""])
        tap(tab, "#look .look-opt:nth-child(2)")
        tab.sleep(.9)
        assert tab.eval("document.documentElement.getAttribute('data-palette')") is None and watched(tab)["now"] == ""
