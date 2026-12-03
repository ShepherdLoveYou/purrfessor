"""The switch of two themes (themes.py: switch_markup, SWITCH_CSS, `[theme] picker_style`), as the build writes it and as the audit models it; no browser.
The page in a real browser (taps, keys, reload, another tab, contrast as Chrome draws it) is tests/test_theme_switch_browser.py.
两个主题的开关（themes.py 的 switch_markup、SWITCH_CSS 和 `[theme] picker_style`）：生成出来的页面和颜色检查的模型，不用浏览器；真浏览器里的点击、按键、刷新、
另一个标签页、实际对比度在 tests/test_theme_switch_browser.py。"""
from __future__ import annotations

import hashlib
import random
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FakeCanvas, item, pt
from test_english import CJK, everything
from test_meme_slot import ROOT, flat, keeps_own_readme
from test_theme_page import conf_tables, look_css, mine
from test_themes import DARK, LIGHT, MINE, ODD, prep, random_palette
from test_template import live_tags

from purrfessor import themes
from purrfessor.i18n import STRINGS, T
from purrfessor.themes import Drop, fit

NOW = pt("2026-10-09 12:00")
TWO = {"offer": ["default", "mine"], "custom": [MINE]}                 # the production shape: the page's own look and one theme of your own
BAR = re.compile(r'<div class="look-bar"><div id="look" class="look look-switch" role="radiogroup" aria-label="([^"]*)" hidden>(.*?)</div></div>', re.S)
NO_SCRIPT = "<noscript><style>.look-bar{display:none}</style></noscript>"
STYLE_ALERT = {"en": "picker_style has to be", "zh": "picker_style 只能写"}
SWITCH_ALERT = {"en": "needs exactly two themes", "zh": "需要恰好两个主题"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def alerts(look, lang) -> tuple[list, list]:
    """(the alerts about picker_style, the others) of a look."""
    own = [p for p in look.problems if "picker_style" in p]
    return own, [p for p in look.problems if p not in own]


# ---------------------------------------------------------------- when a picker is a switch

@pytest.mark.parametrize("offer, switch", [
    (["default", "mine"], True), (["default", "honey"], True), (["mine", "default"], True),                 # two: a switch (default is always first)
    (["default", "honey", "mine"], False), (["default", "honey", "mint", "mine"], False),                   # three and four: the swatch row
    (None, False)])                                                                                          # no offer: the built-in ones and yours (five here)
@pytest.mark.parametrize("lang", ["en", "zh"])
def test_auto_is_a_switch_for_exactly_two_themes_and_the_swatch_row_for_any_other_number(offer, switch, lang):
    for settings in ({}, {"picker_style": "auto"}):
        look = prep({"custom": [MINE], **({"offer": offer} if offer else {}), **settings}, lang)
        assert look.picker and look.switch is switch and look.problems == [], (offer, settings)
        assert ("look-bar" in look.picker_html) is switch and ("look-opt" in look.picker_html) is (not switch)


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_switch_with_two_themes_is_a_switch_and_with_any_other_number_the_swatch_row_and_one_alert(lang):
    assert prep({**TWO, "picker_style": "switch"}, lang).switch and prep({**TWO, "picker_style": "switch"}, lang).problems == []
    for offer in (["default", "honey", "mine"], ["default", "honey", "mint", "mine"], None):
        look = prep({"custom": [MINE], **({"offer": offer} if offer else {}), "picker_style": "switch"}, lang)
        own, other = alerts(look, lang)
        assert look.picker and not look.switch and "look-opt" in look.picker_html and "look-bar" not in look.picker_html
        assert other == [] and own == [T(lang)("warn_theme_switch")] and SWITCH_ALERT[lang] in own[0], look.problems
    assert prep({**TWO, "picker_style": "switch"}, lang).picker_html == prep(TWO, lang).picker_html      # the same switch as auto draws


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_swatches_keeps_the_swatch_row_even_with_two_themes_and_says_nothing(lang):
    look = prep({**TWO, "picker_style": "swatches"}, lang)
    assert look.picker and not look.switch and look.problems == [] and "look-opt" in look.picker_html and "look-bar" not in look.picker_html
    assert themes.NOSCRIPT not in themes.head(look) and "look-bar" not in look.css and themes.PICKER_CSS in look.css and themes.SWITCH_CSS not in look.css


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("junk", [5, 0, -1, 1.5, True, False, None, [], ["switch"], {}, {"style": "switch"}, "", " ", "Switch", "SWITCH", " switch", "switch ", "auto\n",
                                  "switches", "swatch", "radio", "toggle", "Zq9-private-name", "x" * 5000, "‮switch"])
def test_a_value_that_is_not_one_of_the_three_words_acts_as_auto_with_one_alert_that_never_shows_it(junk, lang):
    for settings, switch in ((TWO, True), ({"custom": [MINE]}, False)):                       # two themes: a switch; five: the swatch row
        look = prep({**settings, "picker_style": junk}, lang)
        own, other = alerts(look, lang)
        assert look.picker and look.switch is switch and other == [], look.problems
        assert own == [T(lang)("warn_theme_style")] and STYLE_ALERT[lang] in own[0], look.problems
        assert "Zq9" not in " ".join(look.problems) and "x" * 20 not in " ".join(look.problems)
        assert look.picker_html == prep(settings, lang).picker_html and look.css == prep(settings, lang).css


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_with_no_picker_at_all_a_style_has_nothing_to_say_but_a_wrong_word_is_still_one_alert(lang):
    for settings in ({"picker": False}, {"offer": ["default"]}):
        for style in ("switch", "swatches", "auto"):
            look = prep({"custom": [MINE], **settings, "picker_style": style}, lang)
            assert not look.picker and not look.switch and look.picker_html == "" and look.problems == [], (settings, style)
        look = prep({"custom": [MINE], **settings, "picker_style": 5}, lang)
        assert not look.picker and len(look.problems) == 1 and STYLE_ALERT[lang] in look.problems[0]
    off = prep({**TWO, "picker": False, "picker_style": "switch"}, lang)
    assert off.css == prep({**TWO, "picker": False}, lang).css and "look-bar" not in off.css and themes.head(off).count("noscript") == 0


def test_picker_style_is_a_key_of_theme_and_a_typo_of_it_gets_the_word_as_a_hint():
    for lang in ("en", "zh"):
        assert not any("picker_style" in p for p in prep({**TWO, "picker_style": "switch"}, lang).problems)
        for typo in ("pickerstyle", "picker_styel", "picker-style", "pickr_style"):
            look = prep({**TWO, typo: "switch"}, lang)
            text = " ".join(look.problems)
            assert len(look.problems) == 1 and ("did you mean \"picker_style\"" in text or "是不是想写“picker_style”" in text), (typo, look.problems)
            assert typo not in text.replace("picker_style", "")
            assert look.switch                                                                  # the typo was ignored: auto
    assert "picker" in prep({"pciker": False}).problems[0] and "did you mean \"picker\"" in prep({"pciker": False}).problems[0]     # the old hint still finds its word


def test_the_alerts_are_in_both_languages_and_the_english_ones_have_no_chinese():
    for key in ("warn_theme_style", "warn_theme_switch"):
        en, zh = STRINGS["en"][key], STRINGS["zh"][key]
        assert not CJK.search(en) and CJK.search(zh) and "{" not in en and "{" not in zh, key
        assert "[theme]" in en and "[theme]" in zh
    assert all(w in STRINGS["en"]["warn_theme_style"] for w in ('"auto"', '"switch"', '"swatches"'))
    assert all(w in STRINGS["zh"]["warn_theme_style"] for w in ('"auto"', '"switch"', '"swatches"'))
    assert "swatches" in STRINGS["en"]["warn_theme_switch"] and "色块" in STRINGS["zh"]["warn_theme_switch"]


# ---------------------------------------------------------------- three or more themes: the page it was

# the hash of what 0.6.0 (d3be243) wrote for the swatch row, measured there: the stylesheet, the script and, for the template's own four themes and
# for three themes with a name of the built-in one, the markup, the CSS, the script and the head, in both languages. 0.6.1 adds the transition (the
# first test below says which bytes) and nothing else: every pin here is of the page with that code taken out, and of the pages that have no picker
HEAD_SWATCHES = {"PICKER_CSS": "e16a3f9f83ec802d", "BOOT": "29d56b48f8858573",
                 ("en", "four"): ("73379de68dad5d53", "d3f63fde3046fb72", "502ed080f7cc0750", "13c4344e387f6d56"),
                 ("zh", "four"): ("a16bab434ad750b8", "d3f63fde3046fb72", "502ed080f7cc0750", "13c4344e387f6d56"),
                 ("en", "three"): ("dc386c6c23654e9c", "39072d87fcd9c8b9", "bec1a443fc0d2e90", "104623c66b977f5f"),
                 ("zh", "three"): ("998cd00e2e08f2b4", "39072d87fcd9c8b9", "bec1a443fc0d2e90", "104623c66b977f5f")}
# a page with no picker (the default look is fixed): what 0.6.0 wrote: (CSS, script, head); it carries nothing of the transition
HEAD_LOCKED = {"mine": ("f0a7db182fff65de", "540f760fbc04f54b", "290b63181df203ac"), "honey": ("7ccdcf3d2d42e7cc", "fd2bce4193c7c895", "47c0681d645111c5")}
FOUR, THREE = {}, {"offer": ["default", "honey", "mint"], "default_name": "Mine"}


def without_fade(text: str) -> str:
    """A part of the page of 0.6.1 as 0.6.0 wrote it: the transition's stylesheet, its function and the call of it taken out (the change handler said `apply`)."""
    return text.replace("\n" + themes.FADE_CSS, "", 1).replace(themes.FADE_JS, "", 1).replace("go(el.value)", "apply(el.value)")


def test_the_swatch_row_and_the_script_are_the_ones_of_0_6_0_to_the_byte_but_for_the_transition():
    assert sha(themes.PICKER_CSS) == HEAD_SWATCHES["PICKER_CSS"]
    assert sha(themes.BOOT.replace("__FADE__", "").replace("__GO__", "apply")) == HEAD_SWATCHES["BOOT"]          # the template of the script, with the transition left out
    for lang in ("en", "zh"):
        for name, cfg in (("four", FOUR), ("three", THREE)):
            look = prep(cfg, lang)
            assert look.picker and not look.switch and look.problems == []
            assert (sha(look.picker_html), sha(without_fade(look.css)), sha(without_fade(look.script)), sha(without_fade(themes.head(look)))) == HEAD_SWATCHES[(lang, name)], (lang, name)
            # and the bytes that are new are exactly these three: the stylesheet block, the function, and `go` where the handler said `apply`
            assert look.css.count(themes.FADE_CSS) == 1 and look.script.count(themes.FADE_JS) == 1 and look.script.count("go(el.value)") == 1 and "apply(el.value)" not in look.script


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_a_page_with_no_picker_is_the_page_of_0_6_0_to_the_byte(lang):
    for name, cfg in (("mine", {"default": "mine", "picker": False, "custom": [MINE]}), ("honey", {"default": "honey", "picker": False})):
        look = prep(cfg, lang)
        assert not look.picker and look.picker_html == ""
        assert (sha(look.css), sha(look.script), sha(themes.head(look))) == HEAD_LOCKED[name], name
        assert "go(" not in look.script and "startViewTransition" not in look.script and "look-fade" not in themes.head(look) and "view-transition" not in look.css


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_with_three_or_more_themes_every_style_but_the_wrong_ones_leaves_the_look_as_it_was(lang):
    plain = prep(FOUR, lang)
    for style in ("auto", "swatches"):
        look = prep({**FOUR, "picker_style": style}, lang)
        assert (look.css, look.script, look.picker_html, look.logos_html, look.problems, themes.head(look)) == \
               (plain.css, plain.script, plain.picker_html, plain.logos_html, plain.problems, themes.head(plain))
    look = prep({**FOUR, "picker_style": "switch"}, lang)                                       # a switch cannot hold four: the same page and one alert
    assert (look.css, look.script, look.picker_html, themes.head(look)) == (plain.css, plain.script, plain.picker_html, themes.head(plain))
    assert look.problems == [T(lang)("warn_theme_switch")]
    for part in (plain.css, plain.picker_html, themes.head(plain)):
        assert "look-bar" not in part and "look-switch" not in part and "noscript" not in part and ":has(" not in part


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_the_page_with_the_four_themes_is_the_same_page_with_or_without_a_style_of_auto_or_swatches_and_has_no_switch_in_it(build, lang):
    canvas = lambda: FakeCanvas(planner=[item(1, 1001, "Lab 5", pt("2026-10-10 23:59"))])      # noqa: E731
    page = build(NOW, canvas(), lang=lang)
    for style in ("auto", "swatches"):
        again = build(NOW, canvas(), lang=lang, config=conf_tables(f'picker_style = "{style}"'))
        assert again.html == page.html, style
    assert "look-bar" not in page.html and "look-switch" not in page.html and NO_SCRIPT not in page.html and page.html.count('id="look"') == 1
    assert re.search(r'</div>\n<footer', page.html) and page.html.index('id="look"') > page.html.index('class="page-header"')


# ---------------------------------------------------------------- the markup

def bar_of(html: str):
    found = BAR.search(html)
    assert found, "no switch in the page"
    return found


def sides_of(html: str) -> list[tuple[str, str, bool, str]]:
    """(id, value, checked, name) of the two sides, in the order of the DOM: the radios, then the name that goes with each."""
    box = bar_of(html).group(2)
    radios = re.findall(r'<input class="look-in look-in-([ab])" type="radio" name="theme" id="look-\1" value="([a-z0-9-]+)"( checked)?>', box)
    names = re.findall(r'<label class="look-lab look-lab-([ab])" for="look-\1"><span data-name="([^"]*)" class="look-name">([^<]*)</span></label>', box)
    assert [r[0] for r in radios] == ["a", "b"] and [n[0] for n in names] == ["a", "b"], box
    assert all(n[1] == n[2] for n in names)                                                   # the ghost twin says what the name says, escaped the same way
    return [(r[0], r[1], bool(r[2]), n[2]) for r, n in zip(radios, names)]


@pytest.mark.parametrize("lang, label, names", [("zh", "主题", ["默认", "蜂蜜黄"]), ("en", "Theme", ["Default", "Honey"])])
def test_the_switch_has_two_native_radios_and_the_names_of_the_two_themes_in_order(build, lang, label, names):
    page = build(NOW, lang=lang, config=conf_tables('offer = ["default", "honey"]'))
    assert bar_of(page.html).group(1) == label
    assert sides_of(page.html) == [("a", "default", True, names[0]), ("b", "honey", False, names[1])]


@pytest.mark.parametrize("lang, left, right", [("zh", "Purrfessor", "暖黄"), ("en", "Purrfessor", "Warm")])
def test_the_left_name_is_the_one_the_swatch_row_shows_for_the_built_in_theme_and_the_right_one_is_the_name_of_yours_in_the_page_language(build, lang, left, right):
    config = conf_tables('default = "mine"\noffer = ["default", "mine"]\ndefault_name = { zh = "Purrfessor", en = "Purrfessor" }',
                         mine(extra='name = { zh = "暖黄", en = "Warm" }'))
    page = build(NOW, lang=lang, config=config)
    assert sides_of(page.html) == [("a", "default", False, left), ("b", "mine", True, right)]             # the configured default is the checked one
    swatches = build(NOW, lang=lang, config=config.replace('offer =', 'picker_style = "swatches"\noffer ='))
    assert re.findall(r'class="look-name">([^<]*)</span>', swatches.html) == [left, right]               # the names are the ones of the swatch row, in the same order
    plain = build(NOW, lang=lang, config=conf_tables('offer = ["default", "mine"]', mine()))
    assert [s[2] for s in sides_of(plain.html)] == [True, False]                                          # no default configured: the built-in theme is checked


def test_the_english_page_never_shows_chinese_in_the_switch_and_a_name_it_cannot_show_is_the_id_with_one_alert(build):
    config = conf_tables('offer = ["default", "mine"]\ndefault_name = "喵教授"', mine(extra='name = "我的配色"'))
    en = build(NOW, lang="en", config=config)
    assert not CJK.search(everything(en.html)), CJK.findall(everything(en.html))[:5]
    assert [s[3] for s in sides_of(en.html)] == ["Default", "mine"]
    assert any("own look" in w for w in en.warnings) and any("no name" in w for w in en.warnings)
    zh = build(NOW, lang="zh", config=config)
    assert [s[3] for s in sides_of(zh.html)] == ["喵教授", "我的配色"]


def test_a_name_with_markup_is_text_in_the_label_and_in_the_attribute_and_nowhere_else():
    for name in ('<b>x</b> & "q"', "<img src=x onerror=alert(1)>", '" onmouseover="x', "</script><script>alert(1)</script>", "{{DATA}}", "a & b < c"):
        look = prep({**TWO, "custom": [{**MINE, "name": name}]})
        box = bar_of(look.picker_html).group(2)
        assert "<img" not in box and "<b>" not in box and "<script" not in box and "onmouseover=\"x" not in box.replace("&quot; onmouseover=&quot;x", "")
        tags = live_tags(look.picker_html)
        assert not [a for _, a in tags if any(k.startswith("on") for k in a)], name
        assert {t for t, _ in tags} <= {"div", "input", "label", "span"}, name
        assert [s[3] for s in sides_of(look.picker_html)][1] == themes.html_escape(themes.cut(name, 24))
        assert name not in look.css + look.script
    look = prep({**TWO, "default_name": "<i>Purr</i>"})
    assert "<i>" not in look.picker_html and "&lt;i&gt;Purr&lt;/i&gt;" in look.picker_html


def test_a_name_is_cut_at_24_characters_with_an_ellipsis_in_the_label_and_in_its_twin():
    look = prep({**TWO, "custom": [{**MINE, "name": "x" * 60}]})
    assert sides_of(look.picker_html)[1][3] == "x" * 23 + "…"
    assert f'data-name="{"x" * 23}…" class="look-name">{"x" * 23}…</span>' in look.picker_html
    exact = prep({**TWO, "custom": [{**MINE, "name": "y" * 24}]})
    assert sides_of(exact.picker_html)[1][3] == "y" * 24


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_bar_is_the_first_thing_of_the_page_content_directly_before_the_header_and_the_swatch_row_is_not_in_the_page(build, lang):
    page = build(NOW, lang=lang, archive=["2026-10-08"], config=conf_tables('offer = ["default", "honey"]'))
    html = page.html
    assert html.count('class="look-bar"') == 1 and html.count('id="look"') == 1 and 'class="look-opt"' not in html and 'class="look-sw"' not in html
    assert re.search(r'</div></div>\n<div class="page-header">', html) and html.index('id="snapshot-note"') < html.index('class="look-bar"') < html.index('class="page-header"')
    assert html.index('class="look-bar"') < html.index('id="greet"') < html.index('id="fresh"') < html.index("<footer")
    assert html.index('<div class="container-xl">') < html.index('class="look-bar"')
    assert "id=\"look\"" not in html.split('<div class="text-center small mt-4">')[1]            # nothing above the footer


def test_the_bar_is_laid_out_from_the_first_paint_and_only_the_control_is_invisible_until_the_script_shows_it():
    look = prep(TWO)
    css = look.css
    assert ".look-bar{display:flex;justify-content:flex-end;align-items:center;min-height:2.75rem}" in css        # the room is reserved in CSS, flush right
    assert ".look-switch[hidden]{display:flex !important;visibility:hidden}" in css                                # `hidden` = invisible, not gone: it keeps its box
    assert re.search(r'role="radiogroup" aria-label="Theme" hidden>', look.picker_html) and look.picker_html.startswith('<div class="look-bar"><div id="look"')
    assert "display:none" not in css.split(".look-switch[hidden]")[1].split("\n")[0]
    assert NO_SCRIPT in themes.head(look) and themes.head(look).count("<noscript>") == 1 and themes.head(look).endswith(NO_SCRIPT)
    assert themes.head(look).index("</script>") < themes.head(look).index("<noscript>")


def test_without_javascript_the_empty_bar_takes_no_room_and_only_a_page_with_a_switch_says_so(build):
    page = build(NOW, config=conf_tables('offer = ["default", "honey"]'))
    head = page.html.split("</head>")[0]
    assert head.count(NO_SCRIPT) == 1 and page.html.count("<noscript>") == 1
    for config in ("", 'offer = ["default", "honey", "mint"]', 'picker_style = "swatches"\noffer = ["default", "honey"]', "picker = false", 'offer = ["default"]'):
        other = build(NOW, config=conf_tables(config) if config else None)
        assert "<noscript>" not in other.html and "look-bar" not in other.html, config


def test_picker_false_removes_the_switch_the_bar_the_script_and_the_noscript_rule(build):
    page = build(NOW, config=conf_tables('offer = ["default", "honey"]\npicker = false'))
    assert 'id="look"' not in page.html and "look-bar" not in page.html and "<noscript>" not in page.html and 'type="radio"' not in page.html
    assert "var T = {" not in page.html and 'id="look-css"' not in page.html and "look-switch" not in page.html          # no theme code at all


def test_the_css_has_what_a_switch_needs_and_nothing_an_older_iphone_lacks():
    css = themes.SWITCH_CSS
    assert ":has(" not in css and "color-mix" not in css                                                             # sibling combinators only
    assert css.count("{") == css.count("}")
    for need in (".look-in{position:absolute;width:1px;height:1px;opacity:0;margin:0}",                           # visually hidden, still focusable
                 ".look-in-b:checked~.look-track .look-knob{transform:translateX(1.25rem)}",                        # the knob follows the checked radio
                 ".look-in:focus-visible~.look-track{outline:2px solid var(--ring);outline-offset:2px}",           # the focus ring is on the track
                 "width:3rem;height:1.75rem", ".look-lab{display:flex;align-items:center;min-width:1.5rem;min-height:2.75rem",     # 48 x 28 track, names 44 px high and 24 px wide at least
                 ".look-half{position:absolute;top:-.625rem;bottom:-.625rem", "content:attr(data-name)",
                 "@media (prefers-reduced-motion:reduce)"):
        assert need in css, need
    assert re.search(r"\.look-track\{[^}]*border:2px solid var\(--tick-line\)[^}]*background:var\(--tblr-bg-surface\)", css)        # the tick box's grey, the card's colour
    assert re.search(r"\.look-knob\{[^}]*background:var\(--ring\)", css)                                                              # the ring's colour: 3:1 on the card
    assert re.search(r"\.look-knob\{[^}]*pointer-events:none", css)                                    # a tap on the knob goes to the half of the track under it (found by a real tap)
    forced = css.split("@media (forced-colors:active)")[1]
    assert "CanvasText" in forced and "Highlight" in forced and "forced-color-adjust:none" in forced and "text-decoration:underline" in forced


def test_the_switch_css_is_written_once_for_a_switch_and_never_with_the_swatch_row():
    look = prep(TWO)
    assert look.css.count(themes.SWITCH_CSS) == 1 and themes.PICKER_CSS not in look.css and ".look-opt" not in look.css
    row = prep({"custom": [MINE]})
    assert themes.SWITCH_CSS not in row.css and row.css.count(themes.PICKER_CSS) == 1
    assert themes.PICKER_CSS.count(":has(") == 0


def test_the_ids_of_the_radios_are_unique_and_every_label_points_at_one_of_them(build):
    html = build(NOW, config=conf_tables('offer = ["default", "honey"]')).html
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert ids.count("look") == ids.count("look-a") == ids.count("look-b") == 1
    box = bar_of(html).group(2)
    fors = re.findall(r'<label class="[^"]*" for="([^"]+)"', box)
    assert sorted(fors) == ["look-a", "look-a", "look-b", "look-b"]                                           # a name and a half of the track for each side
    assert set(fors) <= set(ids)
    assert box.count('class="look-track" aria-hidden="true"') == 1 and box.count('class="look-knob"') == 1


def test_the_log_says_a_switch_and_still_only_counts():
    assert prep(TWO).log == "2 themes offered (1 yours), picker on (switch)"
    assert prep({**TWO, "picker_style": "swatches"}).log == "2 themes offered (1 yours), picker on"
    assert prep({"custom": [MINE]}).log == "5 themes offered (1 yours), picker on"
    assert "mine" not in prep(TWO).log


def test_the_ids_a_page_can_show_are_the_same_with_a_switch():
    assert prep(TWO).reachable == ["default", "mine"] and prep({**TWO, "picker": False}).reachable == ["default"]
    assert prep({**TWO, "default": "mine"}).default == "mine" and 'value="mine" checked' in prep({**TWO, "default": "mine"}).picker_html


# ---------------------------------------------------------------- junk next to a switch

def broken():
    """picker_style, valid and odd, beside every other [theme] setting valid and odd, and beside blocks that are broken."""
    base = {"default": "mine", "picker": True, "offer": ["default", "mine"], "picker_style": "switch",
            "custom": [{"id": "mine", "extends": "honey", "name": {"zh": "我", "en": "Me"}, "accent": "#17703f", "light": dict(LIGHT), "dark": dict(DARK)}]}
    for odd in ODD:
        yield {**base, "picker_style": odd}
        for key in ("default", "picker", "offer", "custom", "default_name"):
            for style in ("switch", "swatches", "auto", odd):
                yield {**base, "picker_style": style, key: odd}
        block = base["custom"][0]
        for key in block:
            yield {**base, "custom": [{**block, key: odd}]}
        yield {**base, "custom": [odd, block]}
    yield {"picker_style": "switch", "mystery": 1, "custom": [{"id": "mine", "mystery": 2}]}
    yield {"picker_style": ["switch"], "custom": "x", "offer": 5}


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_picker_style_beside_broken_theme_settings_never_raises_and_the_look_is_always_usable(lang, tmp_path):
    seen = 0
    for cfg in broken():
        look = themes.prepare(SimpleNamespace(theme=cfg, base=tmp_path), T(lang))
        assert isinstance(look, themes.Look) and look.ids[0] == "default" and look.default in look.ids
        assert all(isinstance(p, str) and p for p in look.problems)
        assert look.switch <= look.picker and (not look.switch or len(look.ids) == 2), cfg
        assert ("look-bar" in look.picker_html) is look.switch and ("noscript" in themes.head(look)) is look.switch
        assert look.picker_html == "" or look.picker_html.startswith(("<div class=\"look-bar\">", "<div id=\"look\""))
        assert sum("picker_style" in p for p in look.problems) <= 1, look.problems
        head = themes.head(look, "")
        assert head.count("<script") == head.count("</script>") <= 1 and "{{" not in head
        seen += 1
    assert seen > 300


@pytest.mark.parametrize("settings", ['picker_style = 5', 'picker_style = "nope"', 'picker_style = ["switch"]', 'picker_style = true', 'picker_style = { a = 1 }'])
def test_a_wrong_style_in_the_config_is_one_page_alert_and_not_a_failed_build(build, settings):
    for lang in ("en", "zh"):
        page = build(NOW, config=conf_tables(settings + '\noffer = ["default", "honey"]'), lang=lang)
        assert len([w for w in page.warnings if "picker_style" in w]) == 1 and "look-bar" in page.html
        assert "nope" not in " ".join(page.warnings)


def test_a_switch_asked_of_four_themes_is_an_alert_on_the_page_and_the_swatch_row(build):
    for lang, alert in (("en", SWITCH_ALERT["en"]), ("zh", SWITCH_ALERT["zh"])):
        page = build(NOW, config=conf_tables('picker_style = "switch"'), lang=lang)
        assert [w for w in page.warnings if alert in w] and "look-opt" in page.html and "look-bar" not in page.html


def test_a_switch_asked_of_a_broken_pair_falls_back_like_the_swatch_row_does(build):
    bad = mine("bad", light='page = "#fff3c6"\ncard = "#fffbe8"\ntext = "#fffbe8"\naccent = "#8f5400"')               # unreadable text: dropped
    page = build(NOW, config=conf_tables('picker_style = "switch"\noffer = ["default", "bad"]', bad), lang="en")
    assert not page.html.count('id="look"') and any("left out" in w for w in page.warnings)               # one theme is left: no picker, and no second alert
    assert not [w for w in page.warnings if SWITCH_ALERT["en"] in w]


# ---------------------------------------------------------------- the audit rows of the new pieces

ROWS = {"switch track on page": themes.UI, "switch track on card": themes.UI, "switch knob on track": themes.UI,
        "switch chosen name on page": themes.TEXT, "switch other name on page": themes.TEXT, "switch focus ring on page": themes.UI}


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("ident", ["honey", "mint", "slate"])
def test_the_audit_has_a_row_for_every_piece_of_the_switch_and_every_built_in_theme_passes_it_in_both_modes(ident, mode):
    f = themes.builtin_themes(themes.Notes(T("en")))[ident].fits[mode]
    rows = {name: (ratio, need) for name, ratio, need in themes.audit(mode, f)}
    assert {k: rows[k][1] for k in ROWS} == ROWS, "the needs are 3:1 for the pieces of the interface and 4.5:1 for the names"
    ring = themes.ring(mode, f.fill)
    assert rows["switch track on page"][0] == themes.contrast(f.muted, f.page) and rows["switch track on card"][0] == themes.contrast(f.muted, f.card)
    assert rows["switch knob on track"][0] == themes.contrast(ring, f.card) and rows["switch focus ring on page"][0] == themes.contrast(ring, f.page)
    assert rows["switch chosen name on page"][0] == themes.contrast(f.text, f.page) and rows["switch other name on page"][0] == themes.contrast(f.muted, f.page)
    assert all(rows[k][0] >= rows[k][1] for k in ROWS), {k: rows[k] for k in ROWS}


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_a_theme_of_your_own_and_the_default_look_pass_the_switch_rows_too(mode):
    mine_ = themes.parse_theme({"id": "mine", "light": LIGHT, "dark": DARK}, 1, {}, themes.Notes(T("en")))
    for f in (mine_.fits[mode], fit(mode, themes.TABLER[mode])):
        assert all(r[1] >= r[2] for r in themes.audit(mode, f) if r[0] in ROWS)


def test_a_failing_pair_of_the_switch_is_named_by_the_audit_so_a_change_of_the_css_has_a_row_to_fail_on():
    f = fit("light", {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"})
    pale = themes.Fit(**{**f.__dict__, "muted": f.page})                           # the track's edge in the colour of the page
    assert {r[0] for r in themes.failures("light", pale)} >= {"switch track on page", "switch other name on page"}
    flat = themes.Fit(**{**f.__dict__, "fill": f.card})                           # a knob in the colour of its track
    assert "switch knob on track" in {r[0] for r in themes.failures("light", flat)}


def test_every_palette_that_is_kept_passes_the_switch_rows_in_a_random_sweep():
    rng = random.Random(20261203)
    kept = 0
    for i in range(500):
        mode = ("light", "dark")[i % 2]
        slots = random_palette(rng, mode)
        try:
            f = fit(mode, slots)
        except Drop:
            continue
        kept += 1
        assert [r for r in themes.audit(mode, f) if r[0] in ROWS and r[1] < r[2]] == [], (mode, slots)
    assert kept >= 100


# ---------------------------------------------------------------- what the README, the example config and the release log say

def test_the_example_config_has_the_key_commented_out_in_both_languages_and_no_sentence_about_a_row_of_swatches_at_the_bottom():
    text = flat((ROOT / "purrfessor" / "templates" / "purrfessor.example.toml").read_text(encoding="utf-8"))
    for must in ('# picker_style = "auto"', "a switch for exactly two themes, swatches for three or more", '"switch" or "swatches" forces one', "恰好两个主题是开关，三个以上是色块",
                 "A switch at the top of the page (exactly two themes) or a row of swatches above the footer (three or more) switches them", "恰好两个主题时，页面最上方是一个开关"):
        assert must in text, must
    for gone in ("A row of swatches at the bottom of the page", "页面最下面有一排色块", "only the NAME of the swatch", "no swatches"):
        assert gone not in text, gone


@pytest.mark.template      # README.md is the one root file a copy keeps as its own (merge=ours): a rule about it belongs to the template
def test_the_readme_says_what_the_picker_is_in_both_languages_and_no_sentence_calls_it_a_row_of_swatches_at_the_bottom():
    if keeps_own_readme(ROOT):
        pytest.skip("this repo keeps a README of its own (merge=ours): the rules about the template's README are the template's")
    readme = flat((ROOT / "README.md").read_text(encoding="utf-8"))
    for must in ("**The picker.** `[theme] picker_style` says what it looks like", "**选择器。** `[theme] picker_style` 决定它的样子", '`"auto"` (the default) draws a **switch**',
                 "when exactly two themes are offered", "the **row of swatches** above the footer when three or more are offered", "A tap on a name or on either half of the switch chooses that side",
                 "the arrow keys work too", '`"switch"` asks for the switch', '`"swatches"` keeps the row even for two themes', "so nothing moves when the switch appears",
                 "without JavaScript it takes no room", "Changing the theme eases from one look to the other", "at once when the device asks for reduced motion",
                 "`[theme] picker = false` still removes any picker", 'picker_style = "auto"', "换主题时页面会从一个主题慢慢过渡到另一个", "设备开了“减少动态效果”时则立刻切换",
                 "A switch at the top of the page (two themes) or a row of swatches above the footer (three or more) switches the theme", "页面最上面的开关（两个主题）",
                 'add `picker_style = "swatches"` to keep the row', '想保留色块，加一行 `picker_style = "swatches"`', "`default_name` only renames the page's own look in the picker"):
        assert must in readme, must
    for gone in ("A row of swatches at the bottom of the page", "A row of swatches above the footer switches", "页面最下面一排色块", "页脚上面一排色块，点一下就换", "removes the swatches",
                 "去掉色块", "no swatches, everyone", "the swatch of the page's own look", "they sit in one row on a phone"):
        assert gone not in readme, gone


def test_release_0_6_1_is_the_version_of_the_page_and_has_a_new_entry_about_the_switch_and_a_tweak_about_the_easing_and_the_entries_of_0_6_0_are_as_they_were():
    import tomllib
    log = tomllib.loads((ROOT / "purrfessor" / "changelog.toml").read_text(encoding="utf-8"))["release"]
    assert [r["version"] for r in log][:3] == ["0.6.1", "0.6.0", "0.5.0"]
    newest = log[0]
    assert newest["date"] == "2026-12-02" and [e.get("tag") for e in newest["entry"]] == ["new", "tweak"]       # the switch, then how a change eases
    entry, eases = newest["entry"]
    assert "switch" in entry["en"]["title"] and "开关" in entry["zh"]["title"] and "two themes" in entry["en"]["title"]
    said = " ".join(entry["en"].values())
    assert not CJK.search(said) and "swatch row" in said and "on this device" in entry["en"]["body"] and "这台设备上" in entry["zh"]["body"]
    assert not re.search(r"picker_style|\[theme\]|changelog|release log|更新日志|Honey|Mint|Slate|蜂蜜|薄荷|石板", said + " ".join(entry["zh"].values()))       # plain words, no key, no log talk, no built-in name
    easing = " ".join(eases["en"].values())
    assert "ease" in eases["en"]["title"] and "过渡" in eases["zh"]["title"] and "reduce motion" in eases["en"]["body"] and "减少动态效果" in eases["zh"]["body"]
    assert not CJK.search(easing) and not re.search(r"View Transition|transition|picker|\[theme\]|changelog|release log|更新日志|Honey|Mint|Slate|蜂蜜|薄荷|石板", easing + " ".join(eases["zh"].values()), re.I)
    from purrfessor import __version__
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert __version__ == pyproject == newest["version"] == "0.6.1"
    assert [len(log[1]["entry"][i][lang][part]) for i in (0, 1) for lang in ("zh", "en") for part in ("title", "body")] == [7, 82, 25, 257, 13, 74, 43, 252]       # 0.6.0 was not touched
