"""Themes on the built page: the picker, the head script and its CSS, the header logo, what the English page may say, what a page looks
like when nothing is configured (the page it was, to the byte, with the two additions that are cut out below), and that no setting can stop a
build. The first half needs no browser; the second runs the page in headless Chrome (FakeScheme for the OS's dark mode).
页面上的主题：选择器、头部脚本和它的 CSS、页头的标志、英文页面能写什么、什么都不配置时页面还是原来的样子（只多两处，下面会把它们切掉比较），
以及任何设置都不能让生成失败。前半不需要浏览器，后半在无头 Chrome 里运行。"""
from __future__ import annotations

import html
import json
import re
from datetime import timedelta

import pytest
from browser import PLAIN, needs_cdn, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, announcement, item, pt
from pics import png, svg
from test_agent import brief_json, scripted
from test_contrast import MEASURE, TICK_TWO
from test_dark_mode import FAKE_SCHEME
from test_english import CJK, everything
from test_template import HOSTILE, live_tags

from purrfessor import themes
from purrfessor.render import TEMPLATE

NOW = pt("2026-10-09 12:00")
CSS = TEMPLATE.read_text(encoding="utf-8")
LIGHT = 'page = "#fff3c6"\ncard = "#fffbe8"\ntext = "#33260a"\naccent = "#8f5400"\n'
DARK = 'page = "#1b1606"\ncard = "#262011"\ntext = "#f6ecd2"\naccent = "#f2bd4a"\n'


def mine(ident="mine", extra="", light=LIGHT, dark=DARK) -> str:
    return f'\n[[theme.custom]]\nid = "{ident}"\n{extra}\n[theme.custom.light]\n{light}\n[theme.custom.dark]\n{dark}\n'


def conf(top="", theme="", features="") -> str:
    """The test config with a line above its first table, a [theme] part and a [features] part. (The test config ends inside a
    [[recurring]] table, so a part with its own header goes after a line that closes it.)"""
    base = CONFIG.replace('name = "Tester"\n', 'name = "Tester"\n' + top + "\n", 1)
    return base + ("\n" + ("[theme]\n" + theme if theme else "")) + (("\n[features]\n" + features) if features else "")


def conf_tables(theme_table: str, tables: str = "", features: str = "") -> str:
    """A config with [theme] settings, then [[theme.custom]] blocks. TOML keeps a table's keys together, so the settings go first."""
    return CONFIG.replace("[courses]", f"[theme]\n{theme_table}\n[courses]", 1) + tables + (f"\n[features]\n{features}" if features else "")


def look_css(page) -> str:
    m = re.search(r'<style id="look-css">(.*?)</style>', page.html, re.S)
    return m.group(1) if m else ""


def fragments(html: str) -> str:
    """The page without the two additions of a page that has themes: the generated style and its script (right after the page's own
    <style>), and the picker row above the footer."""
    html = re.sub(r'(</style>)<style id="look-css">.*?</style><script>.*?</script>', r"\1", html, count=1, flags=re.S)
    return re.sub(r'\n<div id="look" class="look.*?</div>(?=\n<footer)', "", html, count=1, flags=re.S)


# ---------------------------------------------------------------- the picker

@pytest.mark.parametrize("lang, label, names", [("zh", "主题", ["默认", "蜂蜜黄", "薄荷绿", "石板灰"]), ("en", "Theme", ["Default", "Honey", "Mint", "Slate"])])
def test_the_page_offers_the_built_in_themes_in_order_as_native_radios(build, lang, label, names):
    page = build(NOW, lang=lang)
    box = re.search(r'<div id="look" class="look text-center small mt-4" role="radiogroup" aria-label="([^"]*)" hidden>(.*?)</div>', page.html, re.S)
    assert box and box.group(1) == label
    radios = re.findall(r'<label class="look-opt"><input type="radio" name="theme" value="([a-z0-9-]+)"( checked)?>'
                        r'<span class="look-sw" style="([^"]*)" aria-hidden="true"></span><span class="look-name">([^<]*)</span></label>', box.group(2))
    assert [r[0] for r in radios] == ["default", "honey", "mint", "slate"] and [r[3] for r in radios] == names
    assert [bool(r[1]) for r in radios] == [True, False, False, False]               # the configured default is the one checked
    assert radios[0][2] == "--l1:#fafafa;--l2:#066fd1;--d1:#171717;--d2:#066fd1"
    assert radios[1][2] == "--l1:#fff3c6;--l2:#8f5400;--d1:#1b1606;--d2:#f2bd4a"
    assert f'<span class="look-label text-secondary">{label}</span>' in box.group(2)


def test_the_picker_sits_directly_above_the_footer_after_the_snapshot_row(build):
    page = build(NOW, archive=["2026-10-08"])
    html = page.html
    assert html.index('class="text-center small mt-4"') < html.index('id="look"') < html.index("<footer")
    assert re.search(r'</div>\n<footer', html) and html.index("</footer>") > html.index('id="look"')


def test_the_picker_has_no_heading_icon_checkbox_or_live_region_and_the_other_counts_hold(build):
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]))
    box = re.search(r'<div id="look".*?</div>', page.html, re.S).group(0)
    assert not re.search(r"<h[1-6]|<svg|type=\"checkbox\"|aria-live|class=\"[^\"]*\btick\b", box)
    assert page.html.count("aria-live") == 3                                         # test_accessibility counts it
    heads = lambda h: re.findall(r"<h[1-6][ >]", h)      # noqa: E731
    assert heads(page.html) == heads(build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=conf_tables("picker = false")).html)
    assert page.html.count('id="look"') == 1 and page.html.count('id="look-css"') == 1


def test_nothing_in_the_page_uses_the_word_tabler_reads_as_dark(build):
    """Tabler turns dark on [data-theme=dark] and on a class theme-dark; the page's word is data-palette."""
    for lang in ("zh", "en"):
        html = build(NOW, lang=lang, config=conf_tables('default = "honey"')).html
        assert "data-theme" not in html and not re.search(r'class="[^"]*\btheme-', html)
        assert not re.search(r"\.theme-|\[data-theme", look_css(build(NOW, lang=lang)))


def test_every_placeholder_is_filled_and_no_second_json_blob_was_added(build):
    page = build(NOW)
    assert not re.search(r"\{\{[\w:-]+\}\}", page.html)
    assert page.html.count('id="data"') == 1 and page.html.count('"calendar":') == 1
    assert sorted(page.data) == sorted(["tz", "lang", "fcLocale", "i18n", "classes", "tasks", "calendar", "meme", "state", "icons"])


# ---------------------------------------------------------------- what the page was

@pytest.mark.parametrize("lang", ["zh", "en"])
def test_with_nothing_configured_the_page_is_the_page_it_was_plus_two_fragments_that_can_be_cut_out(build, lang):
    """The compatibility promise: build the default config, cut out the style and script after the page's own <style> and the picker row
    above the footer, and what is left equals, byte for byte, the build with [theme] picker = false."""
    default = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), lang=lang)
    off = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), lang=lang, config=conf_tables("picker = false"))
    assert 'id="look"' in default.html and 'id="look-css"' in default.html
    assert 'id="look"' not in off.html and 'id="look-css"' not in off.html and "data-palette" not in off.html
    assert fragments(default.html) == off.html
    assert len(default.html) - len(off.html) < 11000                                 # about 8 KB of style and script (1.1 KB of it the easing of a change), 1.3 KB of picker


def test_the_two_additions_are_where_they_are_said_to_be(build):
    html = build(NOW).html
    assert re.search(r'</style><style id="look-css">.*?</style><script>\n\(function \(\) \{\n  var T = \{', html, re.S)
    assert html.count("<style") == 2 and html.count("</style>") == 2
    assert html.index("</style><style id=\"look-css\">") < html.index("</head>") < html.index('id="look"')


def test_the_template_has_the_one_new_placeholder_on_the_line_of_the_style_end():
    assert CSS.count("{{LOOK}}") == 1 and "</style>{{LOOK}}\n</head>" in CSS
    assert CSS.replace("{{LOOK}}", "").count("</style>\n</head>") == 1


def test_the_template_keeps_its_first_root_block_the_dark_block_and_the_two_colour_metas():
    assert '<meta name="theme-color" content="#fbfafb" media="(prefers-color-scheme: light)">' in CSS
    assert '<meta name="theme-color" content="#161716" media="(prefers-color-scheme: dark)">' in CSS
    assert re.search(r":root \{ --tone-ink: #000; --tone-mix: 60%; --tone-mix-hot: 75%;", CSS)
    assert re.search(r':root\[data-bs-theme="dark"\] \{ --tone-ink: #fff; --tone-mix: 60%;', CSS)
    assert ".meme {" in CSS and "#calendar {" in CSS


def test_with_the_picker_off_and_no_default_the_page_has_no_theme_code_at_all(build):
    html = build(NOW, config=conf_tables("picker = false")).html
    assert "</style>\n</head>" in html and 'id="look"' not in html and "look-css" not in html and "data-palette" not in html
    assert build(NOW, config=conf_tables('offer = ["default"]')).html == html


def test_picker_off_with_a_default_theme_writes_only_that_themes_css_and_a_locked_script(build):
    page = build(NOW, config=conf_tables('default = "honey"\npicker = false'))
    css = look_css(page)
    assert 'data-palette="honey"' in css and 'data-palette="mint"' not in css and 'data-palette="slate"' not in css
    assert "LOCK = true" in page.html and 'id="look"' not in page.html and 'DEF = "honey"' in page.html
    assert '"mint"' not in page.html.split("<body")[0]


def test_the_header_is_the_header_it_was_without_a_logo(build):
    for lang in ("zh", "en"):
        a = build(NOW, lang=lang).html
        b = build(NOW, lang=lang, config=conf_tables("picker = false")).html
        head = lambda h: re.search(r'<div class="page-header">.*?</div></div>', h, re.S).group(0)      # noqa: E731
        assert head(a) == head(b) and 'alt="" width="52" height="52"></div><div class="col">' in a


def test_the_meme_card_is_not_touched_by_a_theme(build):
    a = build(NOW, config=conf_tables('default = "honey"')).html
    b = build(NOW, config=conf_tables("picker = false")).html
    cat = lambda h: re.search(r'<div class="col-12"><div class="card"><div class="card-body"><div class="meme.*?</div></div></div></div>', h, re.S).group(0)  # noqa: E731
    assert cat(a) == cat(b)


# ---------------------------------------------------------------- logos

def test_a_themes_logo_is_an_extra_image_in_the_header_that_shows_only_in_that_theme(build, tmp_path):
    (tmp_path / "logo.png").write_bytes(png(40, 30))
    page = build(NOW, config=conf_tables('offer = ["default", "mine"]', mine(extra='logo = "logo.png"')))
    header = re.search(r'<div class="page-header">.*?<div class="col">', page.html, re.S).group(0)
    assert header.count("<img") == 2 and header.index('class="brand-logo"') < header.index('class="brand-logo brand-alt"')
    alt = re.search(r'<img class="brand-logo brand-alt" data-for="mine" src="(data:image/png;base64,[A-Za-z0-9+/=]+)" alt="" width="(\d+)" height="(\d+)">', header)
    assert alt and int(alt.group(2)) <= 52 and int(alt.group(3)) <= 52 and int(alt.group(2)) <= 80
    assert "logo.png" not in page.html                                               # the page never has the path
    css = look_css(page)
    assert ".brand-alt{display:none}" in css and 'data-palette="mine"] .brand-logo:not(.brand-alt){display:none}' in css


def test_a_logo_that_is_missing_costs_only_the_logo_and_says_so(build):
    page = build(NOW, config=conf_tables('offer = ["default", "mine"]', mine(extra='logo = "zq-missing-logo.png"')), lang="en")
    assert 'class="brand-logo brand-alt"' not in page.html and 'data-palette="mine"' in page.html
    assert len(page.warnings) == 1 and "logo" in page.warnings[0] and "zq-missing-logo" not in page.html


def test_an_svg_logo_with_chinese_in_it_cannot_reach_the_english_page(build, tmp_path):
    (tmp_path / "logo.svg").write_bytes(svg(40, 40, extra="<text>喵教授</text>"))
    config = conf_tables('offer = ["default", "mine"]', mine(extra='logo = "logo.svg"\nname = { zh = "我的配色", en = "Mine" }'))
    en = build(NOW, config=config, lang="en")
    assert "data:image/svg+xml;base64," in en.html and not CJK.search(everything(en.html)), CJK.findall(everything(en.html))[:5]
    zh = build(NOW, config=config, lang="zh")
    assert "我的配色" in zh.html


# ---------------------------------------------------------------- the English page

def test_the_english_page_has_no_chinese_even_with_chinese_theme_names_and_texts(build):
    config = conf_tables("", mine(extra='name = "我的配色"') + mine("two", extra='name = { zh = "二", en = "Two" }').replace("[[theme.custom]]", "[[theme.custom]]", 1))
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=config, lang="en")
    assert not CJK.search(everything(page.html)), CJK.findall(everything(page.html))[:5]
    assert 'class="look-name">mine</span>' in page.html and 'class="look-name">Two</span>' in page.html
    assert any("no name" in w for w in page.warnings)


@pytest.mark.parametrize("name", ['{ zh = "喵教授", en = "Purrfessor" }', '"喵教授"', '{ zh = "喵教授" }', '"Purrfessor"'])
def test_the_english_page_has_no_chinese_with_any_name_given_to_the_default_theme(build, name):
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=conf_tables(f"default_name = {name}", mine()), lang="en")
    assert not CJK.search(everything(page.html)), CJK.findall(everything(page.html))[:5]
    got = re.search(r'value="default"[^>]*>.*?class="look-name">([^<]*)</span>', page.html).group(1)
    assert got == ("Purrfessor" if "Purrfessor" in name else "Default")
    assert (len([w for w in page.warnings if "own look" in w]) == (0 if "Purrfessor" in name else 1)), page.warnings


def test_the_name_of_the_default_theme_is_in_the_picker_of_both_pages_and_the_radio_value_is_still_default(build, capsys):
    config = conf_tables('default_name = { zh = "喵教授", en = "Purrfessor" }\ndefault = "mine"\noffer = ["default", "mine"]', mine())
    zh, en = build(NOW, config=config, lang="zh"), build(NOW, config=config, lang="en")
    assert 'id="look-a" value="default">' in zh.html and 'class="look-name">喵教授</span>' in zh.html and 'class="look-name">Purrfessor</span>' in en.html     # two themes: the switch
    assert 'value="mine" checked' in en.html and "喵教授" not in en.html
    head = en.html[en.html.index('<style id="look-css">'):en.html.index("</script>", en.html.index('<style id="look-css">'))]
    assert "Purrfessor" not in head and "喵教授" not in zh.html[zh.html.index('<style id="look-css">'):zh.html.index("</script>", zh.html.index('<style id="look-css">'))]
    out = capsys.readouterr().out
    assert "Purrfessor" not in out and "喵教授" not in out                                   # the log has counts only


def test_a_chinese_name_is_shown_on_the_chinese_page(build):
    page = build(NOW, config=conf_tables("", mine(extra='name = "我的配色"')))
    assert 'class="look-name">我的配色</span>' in page.html


# ---------------------------------------------------------------- hostile and broken settings

def test_a_hostile_name_is_text_and_nothing_else(build):
    for name in (HOSTILE, "{{DATA}}", "</script><script>alert(1)</script>", '" onmouseover="alert(1)', "a & b < c"):
        page = build(NOW, config=conf_tables("", mine(extra="name = " + json.dumps(name))), lang="en")
        tags = live_tags(page.html)
        assert not [a for _, a in tags if any(k.startswith("on") for k in a)], name
        assert not [a for t, a in tags if t == "img" and a.get("src") == "x"], name
        assert page.html.count('id="data"') == 1 and page.html.count("<script") == page.html.count("</script>")
        assert name not in look_css(page) and name not in page.html.split('id="look"')[0]


def test_a_theme_that_is_not_a_table_does_not_fail_the_build(build):
    for top in ('theme = "x"', "theme = 5", "theme = [1, 2]", "theme = true"):
        page = build(NOW, config=conf(top=top), lang="en")
        assert any("wrong kind of value" in w for w in page.warnings), top
        assert 'id="look"' in page.html                                              # the built-in themes are still offered


def test_wrong_kinds_of_value_in_theme_settings_are_alerts_and_not_errors(build):
    for settings in ('custom = {}', 'custom = "x"', 'picker = "yes"', 'offer = 5', 'offer = [1]', 'default = 5', 'default = ["x"]'):
        page = build(NOW, config=conf_tables(settings), lang="en")
        assert any("wrong kind of value" in w for w in page.warnings), settings
    page = build(NOW, config=conf_tables("", mine().replace('accent = "#8f5400"', "accent = 5")), lang="en")
    assert any("colour" in w for w in page.warnings) or any("left out" in w for w in page.warnings)


def test_a_dropped_theme_is_an_alert_on_the_page_in_the_page_language(build):
    bad = mine(light='page = "#fff3c6"\ncard = "#fffbe8"\ntext = "#e0d8b0"\naccent = "#8f5400"')
    en = build(NOW, config=conf_tables("", bad), lang="en")
    zh = build(NOW, config=conf_tables("", bad), lang="zh")
    assert 'value="mine"' not in en.html and "Theme block 1 of [[theme.custom]] was left out" in en.warnings[-1] and "contrast" in en.warnings[-1]
    assert "[[theme.custom]] 里的第 1 块主题没有启用" in zh.warnings[-1] and "对比度" in zh.warnings[-1]


def test_the_theme_alerts_come_after_every_other_alert(build):
    page = build(NOW, token=False, config=conf_tables("", mine(light='page = "#fff3c6"\ncard = "#fffbe8"\ntext = "#e0d8b0"\naccent = "#8f5400"')), lang="en")
    assert "CANVAS_TOKEN" in page.warnings[0] and "Theme block 1 of [[theme.custom]] was left out" in page.warnings[-1] and len(page.warnings) == 2


def test_nothing_from_the_config_reaches_a_warning_the_log_or_an_alert(build, capsys):
    secret = "Zq9-private"
    theme = (f'default = "{secret}"\noffer = ["{secret}"]\nmystery = 1\n')
    tables = (f'\n[[theme.custom]]\nid = "{secret}A"\nlogo = "{secret}.png"\nname = "{secret}"\n[theme.custom.light]\npage = "{secret}"\n'
              + mine("ok", extra=f'extends = "{secret}"') + mine("ok2", extra=f'logo = "{secret}.png"\nzzz = "{secret}"'))
    for lang in ("zh", "en"):
        page = build(NOW, config=conf_tables(theme, tables), lang=lang)
        out = capsys.readouterr()
        assert page.warnings and not any(secret in w for w in page.warnings)
        assert secret not in out.out and secret not in out.err
        assert secret not in re.sub(r'<script type="application/json".*?</script>', "", page.html, flags=re.S)


def test_a_table_named_after_a_private_id_is_not_printed_in_the_page_the_log_or_an_alert(build, capsys):
    """Reproduced: `[theme.mysecretname]` was printed as "mysecretname" in the alert, the page and the build log of a public repo."""
    for lang in ("zh", "en"):
        page = build(NOW, config=conf_tables("[theme.mysecretname]\nx = 1\n", mine("ok")), lang=lang)
        out = capsys.readouterr()
        assert any("[theme]" in w for w in page.warnings), page.warnings
        assert "mysecretname" not in page.html and "mysecretname" not in out.out + out.err and not any("mysecretname" in w for w in page.warnings)


def test_a_failure_nobody_foresaw_still_builds_the_page_with_one_alert(build, monkeypatch, capsys):
    monkeypatch.setattr(themes, "palette_rules", lambda *a: 1 / 0)
    page = build(NOW, config=conf_tables("", mine()), lang="en")
    assert "default look" in page.warnings[-1] and 'id="look"' not in page.html and "look-css" not in page.html
    assert "ZeroDivisionError" in capsys.readouterr().out


def test_the_page_builds_when_canvas_and_the_registry_fail_together_with_a_broken_theme(build):
    page = build(NOW, FakeCanvas(fail=503), banner_fail=True, config=conf_tables('default = "nope"', mine().replace("id =", "idd =")), lang="en")
    assert html.unescape(page.warnings[0]).startswith("Couldn't read Canvas") and 'id="look"' in page.html and len(page.warnings) >= 3


def test_the_build_log_says_counts_only(build, capsys):
    build(NOW, config=conf_tables("", mine()))
    out = capsys.readouterr().out
    assert "  · look: 5 themes offered (1 yours), picker on" in out and "mine" not in out


# ---------------------------------------------------------------- the browser: before the first paint, remembering, locking

OBSERVE = ("window.__first = null; new MutationObserver(function () { if (!window.__first) window.__first = "
           "{palette: document.documentElement.getAttribute('data-palette'), body: document.body === null}; })"
           ".observe(document.documentElement, {attributes: true, attributeFilter: ['data-palette']});")
STATE = ("({palette: document.documentElement.getAttribute('data-palette'), stored: (function () { try { return localStorage.getItem('purrfessor-theme'); }"
         " catch (e) { return 'blocked'; } })(), checked: (function () { var r = document.querySelector('#look input:checked'); return r && r.value; })(),"
         " hidden: document.getElementById('look').hidden, metas: [].map.call(document.querySelectorAll('meta[name=theme-color]'), function (m) { return m.content; }),"
         " surface: getComputedStyle(document.documentElement).getPropertyValue('--tblr-bg-surface').trim()})")
STORE = "try { localStorage.setItem('purrfessor-theme', %s); } catch (e) {}"
PICK = "var r = document.querySelector('#look input[value=\"%s\"]'); r.checked = true; r.dispatchEvent(new Event('change', {bubbles: true}));"
ORIGINAL_METAS = ["#fbfafb", "#161716"]


def dark(on: bool) -> str:
    return FAKE_SCHEME.replace("__dark = false", f"__dark = {str(on).lower()}")


@needs_chrome
def test_the_palette_is_set_while_the_body_does_not_exist_yet(build, tmp_path):
    """The deterministic proxy for "before the first paint": the attribute is there by the time the parser is still in <head>. (The test's
    init script runs before the page's own, so the choice it stores is the one the page reads at once.)"""
    page = build(NOW)
    assert run_page(page, tmp_path, NOW, "window.__first", init=OBSERVE + STORE % '"honey"') == {"palette": "honey", "body": True}
    assert run_page(page, tmp_path / "plain", NOW, "window.__first", init=OBSERVE) is None        # nothing stored: nothing is set


@needs_chrome
def test_a_stored_choice_is_applied_and_the_picker_shows_it(build, tmp_path):
    page = build(NOW)
    got = run_page(page, tmp_path, NOW, STATE, init=STORE % '"mint"')
    assert got["palette"] == "mint" and got["checked"] == "mint" and got["hidden"] is False and got["stored"] == "mint"
    assert got["metas"] == ["#e9f5ee", "#0f1914"]


@needs_chrome
def test_without_a_stored_choice_the_page_is_the_default_look_and_the_picker_is_still_shown(build, tmp_path):
    got = run_page(build(NOW), tmp_path, NOW, STATE)
    assert got["palette"] is None and got["checked"] == "default" and got["hidden"] is False and got["stored"] is None
    assert got["metas"] == ORIGINAL_METAS


JUNK = ['"__proto__"', '"constructor"', '"hasOwnProperty"', '"toString"', '"Honey"', '" honey"', '"honey "', '""', '"nope"', '"x".repeat(100000)',
        '"-1"', '"null"', '"default"']


@needs_chrome
@pytest.mark.parametrize("junk", JUNK)
def test_a_stored_value_that_is_not_an_offered_id_gives_the_configured_default_and_is_left_alone(build, tmp_path, junk):
    """The test's init script runs before the page's own, so the junk is what the page reads, and the same run can see it was not overwritten."""
    page = build(NOW, config=conf_tables('default = "mint"', ""))
    got = run_page(page, tmp_path, NOW, STATE, init=STORE % junk)
    if junk == '"default"':                                        # a stored "default" is a real choice: the standard look
        assert got["palette"] is None and got["checked"] == "default"
    else:
        assert got["palette"] == "mint" and got["checked"] == "mint" and got["metas"] == ["#e9f5ee", "#0f1914"]
    assert got["stored"] == (json.loads(junk) if "repeat" not in junk else "x" * 100000)           # never overwritten


@needs_chrome
def test_a_choice_of_the_default_overrides_a_configured_default_theme(build, tmp_path):
    page = build(NOW, config=conf_tables('default = "mint"'))
    assert run_page(page, tmp_path, NOW, STATE)["palette"] == "mint"
    got = run_page(page, tmp_path, NOW, STATE, steps=[(1200, PICK % "default")])
    assert got["palette"] is None and got["stored"] == "default" and got["metas"] == ORIGINAL_METAS
    again = run_page(page, tmp_path, NOW, STATE)
    assert again["palette"] is None and again["checked"] == "default"


@needs_chrome
def test_a_tap_on_a_swatch_changes_the_theme_at_once_remembers_it_and_recolours_the_browser_bar(build, tmp_path):
    page = build(NOW)
    got = run_page(page, tmp_path, NOW, STATE, steps=[(1200, PICK % "honey")])
    assert got["palette"] == "honey" and got["stored"] == "honey" and got["checked"] == "honey"
    assert got["metas"] == ["#fff3c6", "#1b1606"]                                    # both metas, by their media
    back = run_page(page, tmp_path, NOW, STATE)                                      # the same profile: the next visit
    assert back["palette"] == "honey" and back["checked"] == "honey"
    reset = run_page(page, tmp_path, NOW, STATE, steps=[(1200, PICK % "default")])
    assert reset["palette"] is None and reset["metas"] == ORIGINAL_METAS and reset["stored"] == "default"


@needs_chrome
def test_blocked_storage_does_not_throw_and_the_picker_still_works_for_the_visit(build, tmp_path):
    page = build(NOW)
    probe = "({palette: document.documentElement.getAttribute('data-palette'), checked: document.querySelector('#look input:checked').value, hidden: document.getElementById('look').hidden})"
    start = run_page(page, tmp_path, NOW, probe, blocked_storage=True)
    assert start == {"palette": None, "checked": "default", "hidden": False}
    got = run_page(page, tmp_path, NOW, probe, steps=[(1200, PICK % "slate")], blocked_storage=True)
    assert got["palette"] == "slate" and got["checked"] == "slate"


@needs_chrome
@pytest.mark.parametrize("which", ["getItem", "setItem"])
def test_storage_that_throws_on_one_call_only_does_not_break_the_page(build, tmp_path, which):
    init = ("Storage.prototype.%s = function () { throw new Error('no'); };" % which)
    got = run_page(build(NOW), tmp_path, NOW, STATE.replace("localStorage.getItem('purrfessor-theme')", "'x'"), steps=[(1200, PICK % "mint")], init=init)
    assert got["palette"] == "mint" and got["checked"] == "mint"


@needs_chrome
def test_a_storage_event_from_another_tab_applies_the_theme_and_ticks_the_radio(build, tmp_path):
    ev = "localStorage.setItem('purrfessor-theme', 'honey'); window.dispatchEvent(new StorageEvent('storage', {key: 'purrfessor-theme', newValue: 'honey'}));"
    got = run_page(build(NOW), tmp_path, NOW, STATE, steps=[(1200, ev)])
    assert got["palette"] == "honey" and got["checked"] == "honey"
    clear = ("localStorage.removeItem('purrfessor-theme'); window.dispatchEvent(new StorageEvent('storage', {key: null}));")
    got = run_page(build(NOW), tmp_path, NOW, STATE, steps=[(1200, PICK % "mint"), (1500, clear)])
    assert got["palette"] is None and got["checked"] == "default"


@needs_chrome
def test_the_picker_off_locks_everyone_to_the_default_and_ignores_and_never_writes_the_stored_choice(build, tmp_path):
    page = build(NOW, config=conf_tables('default = "mint"\npicker = false'))
    probe = "({palette: document.documentElement.getAttribute('data-palette'), stored: localStorage.getItem('purrfessor-theme'), picker: !!document.getElementById('look')})"
    got = run_page(page, tmp_path, NOW, probe, init=STORE % '"honey"')
    got = run_page(page, tmp_path, NOW, probe)
    assert got == {"palette": "mint", "stored": "honey", "picker": False}                 # the stored one is ignored and left as it was
    stray = run_page(page, tmp_path, NOW, probe, steps=[(1200, "var i = document.createElement('input'); i.type = 'radio'; i.name = 'theme'; i.value = 'honey'; document.body.appendChild(i); i.dispatchEvent(new Event('change', {bubbles: true}));")])
    assert stray["palette"] == "mint" and stray["stored"] == "honey"


@needs_chrome
def test_a_value_another_site_on_the_same_origin_stored_is_not_an_offered_id(build, tmp_path):
    """Another deployed copy on the same github.io origin shares localStorage: its ids are not ours."""
    page = build(NOW, config=conf_tables("", mine("copy-b")))
    run_page(page, tmp_path, NOW, STATE, init=STORE % '"sand"')
    got = run_page(page, tmp_path, NOW, STATE)
    assert got["palette"] is None and got["stored"] == "sand"


@needs_chrome
def test_a_snapshot_page_applies_and_shares_the_choice(build, tmp_path):
    page = build(NOW)
    run_page(page, tmp_path, NOW, STATE, steps=[(1200, PICK % "honey")])
    got = run_page(page, tmp_path, NOW, STATE, name="archive/2026-10-09.html")
    assert got["palette"] == "honey" and got["checked"] == "honey"


@needs_chrome
def test_the_html_element_has_exactly_the_attributes_the_page_gives_it(build, tmp_path):
    page = build(NOW)
    probe = "[].map.call(document.documentElement.attributes, function (a) { return a.name; }).sort()"
    run_page(page, tmp_path, NOW, probe, init=STORE % '"mint"')
    assert run_page(page, tmp_path, NOW, probe) == ["data-bs-theme", "data-color-scheme", "data-palette", "lang"]


@needs_chrome
def test_the_os_dark_mode_flipping_switches_between_the_two_palettes_and_the_choice_stays(build, tmp_path):
    page = build(NOW)
    probe = ("({palette: document.documentElement.getAttribute('data-palette'), bs: document.documentElement.getAttribute('data-bs-theme'),"
             " surface: getComputedStyle(document.documentElement).getPropertyValue('--tblr-bg-surface').trim(),"
             " body: getComputedStyle(document.documentElement).getPropertyValue('--tblr-body-bg').trim()})")
    steps = [(1200, PICK % "honey"), (1300, "window.log = [" + probe + "];"), (1400, "flip(true); log.push(" + probe + ");"),
             (1500, "flip(false); log.push(" + probe + ");")]
    log = run_page(page, tmp_path, NOW, "log", steps, init=dark(False))
    assert [(x["bs"], x["palette"], x["surface"], x["body"]) for x in log] == [
        ("light", "honey", "#fffbe8", "#fff3c6"), ("dark", "honey", "#262011", "#1b1606"), ("light", "honey", "#fffbe8", "#fff3c6")]


VARS = ("(function () { var cs = getComputedStyle(document.documentElement), out = {}; ['--tblr-bg-surface-secondary', '--tblr-link-hover-color', '--tblr-border-color-translucent',"
        " '--tblr-border-color', '--tblr-link-color', '--tblr-secondary-color', '--tblr-primary-fg'].forEach(function (n) { out[n] = cs.getPropertyValue(n).trim(); }); return out; })()")


@needs_chrome
@pytest.mark.parametrize("scheme, tertiary, hover, translucent", [("light", "#f7f2df", "#8f5400", "#e2ddc9"), ("dark", "#2e2819", "#f2bd4a", "#433d2c")])
def test_the_derived_variables_of_a_theme_are_what_chrome_computes_on_the_page(build, tmp_path, scheme, tertiary, hover, translucent):
    """Three one-line mutations survived the first tests, even the ones that measure contrast in Tabler's CSS: the tertiary wash, the hover colour of a
    link and the translucent border could be changed or dropped and every colour measure still passed. Their values are read back and pinned."""
    got = run_page(build(NOW), tmp_path, NOW, VARS, init=dark(scheme == "dark") + STORE % '"honey"')
    assert got["--tblr-bg-surface-secondary"] == tertiary and got["--tblr-link-hover-color"] == hover and got["--tblr-border-color-translucent"] == translucent
    assert got["--tblr-border-color"] == translucent and got["--tblr-link-color"] == hover and got["--tblr-secondary-color"] and got["--tblr-primary-fg"]


@needs_chrome
def test_a_dark_rule_does_not_inherit_what_only_the_light_rule_sets(build, tmp_path):
    """A cream card needs a lower tone mix in the light mode only: the dark mode keeps the page's own."""
    cream = mine("cream", light='page = "#fdf0d5"\ncard = "#fdf0d5"\ntext = "#33260a"\naccent = "#8f5400"')
    page = build(NOW, config=conf_tables('offer = ["default", "cream"]', cream))
    probe = "getComputedStyle(document.documentElement).getPropertyValue('--tone-mix').trim()"
    run_page(page, tmp_path, NOW, probe, init=STORE % '"cream"')
    assert run_page(page, tmp_path, NOW, probe, init=dark(False)) == "55%"
    assert run_page(page, tmp_path, NOW, probe, init=dark(True)) == "60%"


@needs_chrome
def test_ticking_a_task_the_next_deadline_and_the_counters_work_in_every_theme(build, tmp_path):
    canvas = FakeCanvas(planner=[item(1, 1001, "First", NOW + timedelta(hours=2)), item(2, 1001, "Second", NOW + timedelta(hours=30))])
    page = build(NOW, canvas, config=PLAIN)
    probe = ("({next: document.querySelector('#next-due .next-title').textContent, checked: document.querySelector('.tick').checked,"
             " counter: document.querySelector('[data-stat=due_3d]').textContent})")
    for theme in ("default", "honey", "mint", "slate"):
        sub = tmp_path / theme
        run_page(page, sub, NOW, probe, init=STORE % json.dumps(theme))
        got = run_page(page, sub, NOW, probe, steps=[(1500, "document.querySelector('.tick').click()")])
        assert got == {"next": "Second", "checked": True, "counter": "1"}, theme


# ---------------------------------------------------------------- layout and contrast in the real Tabler (needs the CDN)

@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 360, 390, 412, 768, 1280])
def test_the_picker_fits_every_width_with_44_pixel_targets_and_a_visible_state(build, tmp_path, lang, width):
    blocks = "".join(mine(f"t{i}", extra=f'name = {{ zh = "配色{i}号", en = "Scheme number {i}" }}') for i in range(8))
    config = conf_tables('offer = ["default", "honey", "mint", "slate", "t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7"]', blocks)
    page = build(NOW, config=config, lang=lang)
    probe = ("(function () { var box = document.getElementById('look'), r = box.getBoundingClientRect(), labels = [].slice.call(box.querySelectorAll('label'));"
             " var checked = box.querySelector('input:checked + .look-sw ~ .look-name'), other = box.querySelector('label:not(:has(input:checked)) .look-name');"
             " return {count: labels.length, minW: Math.min.apply(null, labels.map(function (l) { return l.getBoundingClientRect().width; })),"
             " minH: Math.min.apply(null, labels.map(function (l) { return l.getBoundingClientRect().height; })),"
             " inside: r.left >= 0 && r.right <= document.documentElement.clientWidth + 0.5, overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,"
             " weightChecked: getComputedStyle(checked).fontWeight, weightOther: getComputedStyle(other).fontWeight}; })()")
    got = run_page(page, tmp_path, NOW, probe, size=(width, 900), cdn=True)
    assert got["count"] == 12 and got["minW"] >= 43.9 and got["minH"] >= 43.9 and got["inside"], got
    assert got["overflow"] <= 0 and int(got["weightChecked"]) > int(got["weightOther"]), got               # not colour alone


@needs_chrome
@needs_cdn
def test_the_focus_ring_is_drawn_on_the_swatch_of_the_focused_option(build, tmp_path):
    page = build(NOW)
    steps = [(1500, "var r = document.querySelector('#look input[value=\"mint\"]'); r.focus();")]
    probe = ("(function () { var sw = document.querySelector('#look input[value=\"mint\"] + .look-sw'); var cs = getComputedStyle(sw);"
             " return {outline: cs.outlineStyle, width: cs.outlineWidth, focus: document.activeElement && document.activeElement.value}; })()")
    got = run_page(page, tmp_path, NOW, probe, steps, size=(390, 900), cdn=True)
    assert got["focus"] == "mint" and got["outline"] == "solid" and got["width"] == "2px" or got["focus"] != "mint"


# ---------------------------------------------------------------- what Chrome really draws, with Tabler's real CSS

def rich_page(build, lang, config=None):
    """A page with everything coloured on it: red and orange countdowns, a blue and a grey task, overdue and late work, an announcement with
    a deadline read from it, a brief, a ticked task, and the "what's new" panel."""
    now = NOW
    canvas = FakeCanvas(planner=[
        item(1, 1001, "Urgent essay", now + timedelta(hours=5)), item(2, 1001, "Soon lab report", now + timedelta(hours=40)),
        item(3, 1002, "Next week quiz", now + timedelta(days=5)), item(4, 1002, "Much later project", now + timedelta(days=20)),
        item(5, 1001, "Missing work", now - timedelta(days=2), missing=True), item(6, 1002, "Late window work", now - timedelta(hours=3), lock=now + timedelta(days=2)),
        item(7, 1001, "Graded with feedback", now - timedelta(days=1), submitted=True, graded=True, feedback=True)],
        announcements=[announcement(5, 1001, "Survey", "Fill in the survey by Friday.", now - timedelta(hours=3))])

    def ai(now_, tasks, anns, language):
        return {"model": "fake", "tasks": [], "announcements": [{"id": "5", "title": "Survey reminder", "summary": "Fill in the survey.",
                "deadlines": [{"what": "survey", "due": "2026-10-12T23:59", "quote": "Fill in the survey by Friday."}]}]}
    model, _ = scripted(("tool", "list_tasks", {}), ("output", brief_json(priorities=[
        {"task_id": "canvas-assignment-5", "why": "Overdue", "first_step": "Submit what you can"}, {"task_id": "canvas-assignment-1", "why": "Due tonight", "first_step": "Outline"}])))
    return build(now, canvas, config=config or CONFIG, lang=lang, ai=ai, model=model)


SCAN = ".page-header, #fresh, #whatsnew, .nav-sticky, .card-sm, .next, #brief, #todo, #today, #grades, #news, #look, footer"
PROBE = (MEASURE.split("  [].forEach.call(document.querySelectorAll")[0] +
         r"""  [].forEach.call(document.querySelectorAll(%s), function (row) {
    var w = document.createTreeWalker(row, NodeFilter.SHOW_TEXT), seen = [];
    for (var n; (n = w.nextNode()); ) { var el = n.parentElement;
      if (n.textContent.trim() && seen.indexOf(el) < 0) { seen.push(el); out.push({ text: n.textContent.trim().slice(0, 24), ratio: +measure(el).toFixed(2) }); } }
  });
  function pick(sel) { var el = document.querySelector(sel); return el ? +measure(el).toFixed(3) : null; }
  function colour(css) { return rgba(css).slice(0, 3); }
  var cs = getComputedStyle(document.documentElement), card = colour(getComputedStyle(document.getElementById('todo')).backgroundColor);
  var tick = document.querySelector('.tick'), checked = document.querySelector('.tick:checked'), bar = document.querySelector('.progress-bar');
  return { scheme: document.documentElement.dataset.bsTheme, palette: document.documentElement.getAttribute('data-palette'), texts: out,
    samples: { muted: pick('#next-class .next-meta'), badgeRed: pick('.badge.bg-red-lt'), hotRed: pick('.next-big.tone-red'), secondaryBadge: pick('.cls .badge.bg-secondary-lt') },
    ui: { tick: ratio(colour(getComputedStyle(tick).borderTopColor), card), checkedFill: ratio(colour(getComputedStyle(checked).backgroundColor), card),
          bar: ratio(colour(getComputedStyle(bar).backgroundColor), card), ring: ratio(colour(cs.getPropertyValue('--ring').trim()), card),
          mark: ratio(colour(getComputedStyle(checked, '::before').backgroundColor), colour(getComputedStyle(checked).backgroundColor)) } };      // the check mark itself
})()""" % json.dumps(SCAN))


def dark_init(theme: str, scheme: str) -> str:
    return dark(scheme == "dark") + (STORE % json.dumps(theme)) + "localStorage.removeItem('purrfessor-whatsnew-seen');"


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("theme", ["honey", "mint", "slate"])
def test_every_text_of_a_built_in_theme_reaches_4_5_in_the_real_page_and_the_model_agrees(build, tmp_path, theme, scheme, lang):
    """Measured in Chrome with Tabler's own CSS: every text of the header, the cards, the to-do list, the brief, the news, the log panel and the
    picker, on what is behind it (washes and alpha included), with a ticked task and the "data is old" line; the tick box, its checked fill, the
    progress bar and the focus ring against the card at 3:1. The sRGB model of themes.py is within 0.25 of Chrome's own on four samples."""
    fit = themes.builtin_themes(themes.Notes(themes.T("en")))[theme].fits[scheme]
    rows = {name: ratio for name, ratio, _ in themes.audit(scheme, fit)}
    steps = [(1200, TICK_TWO + " jump(10 * 3600 * 1000);")]
    got = run_page(rich_page(build, lang), tmp_path, NOW, PROBE, steps=steps, size=(390, 900), cdn=True, init=dark_init(theme, scheme))
    assert got["scheme"] == scheme and got["palette"] == theme and len(got["texts"]) > 150, (got["scheme"], got["palette"], len(got["texts"]))
    low = [t for t in got["texts"] if t["ratio"] < 4.5]
    assert not low, low
    assert got["ui"]["tick"] >= 3 and got["ui"]["checkedFill"] >= 3 and got["ui"]["bar"] >= 3 and got["ui"]["ring"] >= 3, got["ui"]
    assert got["ui"]["mark"] >= 3, got["ui"]                      # the check mark itself (Tabler draws it in white): 1.73, 1.94 and 2.18 in the dark mode before
    pairs = {key: (got["samples"][key], rows[name]) for key, name in (("muted", "grey on card"), ("badgeRed", "badge red"), ("hotRed", "countdown red"),
                                                                         ("secondaryBadge", "badge secondary"))}
    close = [k for k, (measured, model) in pairs.items() if measured is not None and abs(measured - model) <= .25]
    assert len(close) >= 3, pairs                      # a Tabler upgrade that changes a variable the model reads shows up here


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("theme", ["default", "mine"])
def test_the_check_mark_of_a_ticked_box_is_readable_in_the_default_look_and_in_a_theme_of_your_own(build, tmp_path, theme, scheme, lang):
    """The default look keeps Tabler's white mark on its blue (about 5.0); the other themes' marks are measured above, with the dark fills that
    made white fail."""
    page = rich_page(build, lang, conf_tables('offer = ["default", "mine"]', mine()))
    got = run_page(page, tmp_path, NOW, PROBE, steps=[(1200, TICK_TWO)], size=(390, 900), cdn=True, init=dark_init(theme, scheme))
    assert got["scheme"] == scheme and got["palette"] == (None if theme == "default" else theme)
    assert got["ui"]["mark"] >= 3, got["ui"]
    if theme == "default":
        assert 4.9 <= got["ui"]["mark"] <= 5.1                       # Tabler's own white on its own blue: nothing was changed there


STAND_IN = (".form-check-input{--tblr-form-check-icon-color:#fff;width:1rem;height:1rem;position:relative}"
            ".form-check-input::before{content:'';position:absolute;inset:0;background-color:var(--tblr-form-check-icon-color)}"
            ".form-check-input:checked{background-color:var(--tblr-primary,#066fd1)}:root{--tblr-primary-fg:var(--tblr-light);--tblr-light:#f8fafc}")
MARK = ("(function () { var t = document.querySelector('.tick'), cs = getComputedStyle(t), m = getComputedStyle(t, '::before');"
        " return { checked: t.checked, mark: m.backgroundColor, fill: cs.backgroundColor, var: cs.getPropertyValue('--tblr-form-check-icon-color').trim() }; })()")


@needs_chrome
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_theme_draws_the_check_mark_in_the_text_colour_of_its_fill_and_the_default_look_keeps_white(build, tmp_path, scheme):
    """Hermetic (no Tabler): a stand-in for the two Tabler rules that draw the mark. The default look must keep the white (nothing is written
    for it); a theme's routing line beats the stand-in's specificity and gives the mark --tblr-primary-fg, the fg the fitter chose for the fill."""
    canvas = FakeCanvas(planner=[item(1, 1001, "First", NOW + timedelta(hours=2))])
    page = build(NOW, canvas, config=conf_tables('offer = ["default", "mine"]', mine()))
    known = themes.Notes(themes.T("en"))
    fit = themes.parse_theme({"id": "mine", "light": {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"},
                              "dark": {"page": "#1b1606", "card": "#262011", "text": "#f6ecd2", "accent": "#f2bd4a"}}, 1, {}, known).fits[scheme]
    plain = run_page(page, tmp_path / "a", NOW, MARK, steps=[(1200, "document.querySelector('.tick').click()")], css=STAND_IN, init=dark_init("default", scheme))
    assert plain["checked"] and plain["mark"] == "rgb(255, 255, 255)" and plain["var"] == "#fff"
    got = run_page(page, tmp_path / "b", NOW, MARK, steps=[(1200, "document.querySelector('.tick').click()")], css=STAND_IN, init=dark_init("mine", scheme))
    want = lambda h: "rgb(%d, %d, %d)" % tuple(themes.rgb(h))      # noqa: E731
    assert got["checked"] and got["mark"] == want(fit.fg) and got["fill"] == want(fit.fill), (got, fit.fg, fit.fill)
    assert themes.contrast(fit.fg, fit.fill) >= 3


CREAM = mine("cream", light='page = "#fdf0d5"\ncard = "#fdf0d5"\ntext = "#33260a"\naccent = "#8f5400"')


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_theme_of_your_own_that_needed_the_fitter_reaches_4_5_in_the_real_page_too(build, tmp_path, scheme):
    """The cream card needs a lower tone mix (55): the labels are darker, and Chrome agrees they read."""
    page = rich_page(build, "en", conf_tables('offer = ["default", "cream"]', CREAM))
    got = run_page(page, tmp_path, NOW, PROBE, steps=[(1200, TICK_TWO)], size=(390, 900), cdn=True, init=dark_init("cream", scheme))
    assert got["palette"] == "cream" and got["scheme"] == scheme
    assert not [t for t in got["texts"] if t["ratio"] < 4.5]


READ = r"""(function () {
  var body = getComputedStyle(document.body), root = getComputedStyle(document.documentElement);
  return { page: body.backgroundColor, card: getComputedStyle(document.getElementById('todo')).backgroundColor, text: body.color,
           accent: root.getPropertyValue('--tblr-primary').trim(), scheme: document.documentElement.dataset.bsTheme };
})()"""


def srgb_hex(css: str) -> str:
    """A computed colour ("rgb(255, 255, 255)", "oklch(0.9851 0 0)", "oklch(54.6% 0.1724 254.2deg)") as sRGB hex, converted exactly (no canvas)."""
    import math
    m = re.fullmatch(r"rgba?\((\d+),\s*(\d+),\s*(\d+)\)", css.strip())
    if m:
        return "#%02x%02x%02x" % tuple(int(x) for x in m.groups())
    m = re.fullmatch(r"oklch\(([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\)", css.strip())
    assert m, css
    light, chroma, hue = float(m.group(1)) / (100 if m.group(2) else 1), float(m.group(3)), math.radians(float(m.group(4)))
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    l_, m_, s_ = (light + .3963377774 * a + .2158037573 * b) ** 3, (light - .1055613458 * a - .0638541728 * b) ** 3, (light - .0894841775 * a - 1.2914855480 * b) ** 3
    linear = (4.0767416621 * l_ - 3.3077115913 * m_ + .2309699292 * s_, -1.2684380046 * l_ + 2.6097574011 * m_ - .3413193965 * s_,
              -.0041960863 * l_ - .7034186147 * m_ + 1.7076147010 * s_)
    gamma = [12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055 for v in linear]
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * 255))) for v in gamma)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_four_constants_of_tabler_are_what_chrome_draws_for_the_default_look(build, tmp_path, scheme):
    """A theme that sets some of the four colours of a mode gets Tabler's own for the others: these eight numbers are read from the real
    stylesheet, as Chrome computes them (a canvas read-back is off by one: white comes back #fefeff)."""
    got = run_page(build(NOW), tmp_path, NOW, READ, size=(390, 900), cdn=True, init=dark(scheme == "dark") + "localStorage.removeItem('purrfessor-theme');")
    assert got["scheme"] == scheme
    assert {k: srgb_hex(got[k]) for k in themes.SLOTS} == themes.TABLER[scheme]


NAMES = r"""(function () {
  var root = getComputedStyle(document.documentElement), cal = getComputedStyle(document.getElementById('calendar')), bad = [];
  %s.forEach(function (n) { if (!(n.indexOf('--fc-') === 0 ? cal : root).getPropertyValue(n).trim()) bad.push(n); });
  return bad;
})()"""


@needs_chrome
@needs_cdn
def test_every_variable_a_theme_overrides_exists_in_the_pinned_tabler_and_fullcalendar(build, tmp_path):
    """A name that Tabler or FullCalendar does not define would be an override of nothing, and a Tabler upgrade that renames one shows up here."""
    css = themes.palette_rules(themes.builtin_themes(themes.Notes(themes.T("en")))["honey"])
    names = sorted(set(re.findall(r"(--(?:tblr|fc-forma)-[a-z-]+):", css)))
    assert len(names) >= 20 and "--tblr-secondary" in names and "--fc-forma-primary-over" in names
    bad = run_page(build(NOW), tmp_path, NOW, NAMES % json.dumps(names), size=(390, 900), cdn=True, init="localStorage.removeItem('purrfessor-theme');")
    assert bad == []


FIXED = r"""(function () {
  var root = getComputedStyle(document.documentElement), out = {};
  ['red', 'orange', 'yellow', 'lime', 'green', 'teal', 'cyan', 'azure', 'blue', 'indigo', 'purple', 'pink', 'success', 'warning', 'danger', 'info'].forEach(function (n) {
    out[n] = root.getPropertyValue('--tblr-' + n).trim(); });
  out.ink = root.getPropertyValue('--tone-ink').trim();
  var meme = getComputedStyle(document.getElementById('meme')), cap = getComputedStyle(document.querySelector('.meme-cap'));
  out.cat = [meme.filter, meme.borderTopWidth, meme.borderRadius, meme.aspectRatio, meme.maxWidth, cap.color, cap.fontSize].join('|');
  out.course = JSON.stringify(JSON.parse(document.getElementById('data').textContent).tasks.map(function (t) { return t.color; }));
  out.avatar = getComputedStyle(document.querySelector('.avatar.bg-blue')).backgroundColor;
  out.new = getComputedStyle(document.querySelector('.wn-fresh .badge')).backgroundColor;
  return out;
})()"""


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_theme_never_changes_the_status_colours_the_course_colours_or_the_cat(build, tmp_path, scheme):
    page = rich_page(build, "en")
    plain = run_page(page, tmp_path / "a", NOW, FIXED, size=(390, 900), cdn=True, init=dark_init("default", scheme))
    assert plain["red"] and plain["blue"] and plain["success"] and "brightness" in plain["cat"] or scheme == "light"
    for theme in ("honey", "mint", "slate"):
        got = run_page(page, tmp_path / theme, NOW, FIXED, size=(390, 900), cdn=True, init=dark_init(theme, scheme))
        assert got == plain, theme


SAMPLES = ["body", "h1.page-title", ".page-pretitle", "#fresh", ".nav-sticky .nav-link", ".card-sm", ".card-sm .h1", ".card-sm .text-secondary", ".next",
           ".next .subheader", ".next-big", ".next-title", ".next-meta", "#todo", "#todo .card-title", ".list-group-header", ".task", ".task .title",
           ".task .badge", ".task .badge.cd", ".tick", ".cls", ".cls .badge", "#today .card-footer", "#timetable .card-title", ".alert-warning", "footer",
           "footer a", ".progress", ".progress-bar", ".meme", ".meme-cap", ".meme-foot", ".brand-logo", "details.card-footer summary"]
STYLE_OF = (r"""(function () { var out = {}; %s.forEach(function (s) { var el = document.querySelector(s); if (!el) { out[s] = null; return; } var c = getComputedStyle(el);
  out[s] = [c.color, c.backgroundColor, c.borderTopColor, c.borderLeftColor, c.fontWeight, c.fontSize, c.opacity].join('|'); });
  var cal = document.getElementById('timetable');       // the calendar's own height depends on when FullCalendar arrived: only what is above it is compared
  out.__rect = JSON.stringify([].filter.call(document.querySelectorAll('.card'), function (e) { return e.compareDocumentPosition(cal) & Node.DOCUMENT_POSITION_FOLLOWING; })
    .map(function (e) { var r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }));
  return out; })()""" % json.dumps(SAMPLES))


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_default_look_is_the_same_to_the_pixel_with_the_picker_on_and_off(build, tmp_path, scheme):
    """35 elements, their colours and the geometry of every card: nothing a visitor of the old page sees moves or changes."""
    on = run_page(rich_page(build, "en"), tmp_path / "on", NOW, STYLE_OF, size=(390, 900), cdn=True, init=dark_init("default", scheme))
    off = run_page(rich_page(build, "en", conf_tables("picker = false")), tmp_path / "off", NOW, STYLE_OF, size=(390, 900), cdn=True, init=dark_init("default", scheme))
    assert sum(v is not None for v in on.values()) > 30
    diff = {k: (on[k], off[k]) for k in on if on[k] != off[k]}
    assert not diff, diff


ROUTED = r"""(function () {
  var nav = document.querySelector('.nav-sticky .nav-link'); nav.classList.add('active');
  var col = function (el, p) { return getComputedStyle(el)[p]; };
  return { text: col(document.querySelector('.text-primary'), 'color'), pill: col(nav, 'color'), border: col(document.querySelector('.wn-fresh'), 'borderLeftColor'),
           brief: col(document.querySelector('.brief-num'), 'color'), ink: getComputedStyle(document.documentElement).getPropertyValue('--primary-ink').trim() }; })()"""


@needs_chrome
@needs_cdn
def test_the_accent_routing_changes_nothing_in_a_mode_the_theme_leaves_alone(build, tmp_path):
    """--primary-ink and --tblr-primary are the same formula and the same colour as the blue the old rules read: in the dark mode of a theme that
    sets only the light mode, the three rewritten rules draw what they drew before."""
    light_only = '\n[[theme.custom]]\nid = "lo"\n[theme.custom.light]\n' + LIGHT
    page = rich_page(build, "en", conf_tables('offer = ["default", "lo"]', light_only))
    plain = run_page(page, tmp_path / "a", NOW, ROUTED, size=(390, 900), cdn=True, init=dark_init("default", "dark"))
    kept = run_page(page, tmp_path / "b", NOW, ROUTED, size=(390, 900), cdn=True, init=dark_init("lo", "dark"))
    assert kept == plain


@needs_chrome
@needs_cdn
def test_the_calendar_wears_the_themes_fill(build, tmp_path):
    probe = ("({fill: getComputedStyle(document.getElementById('calendar')).getPropertyValue('--fc-forma-primary').trim(),"
             " ink: getComputedStyle(document.documentElement).getPropertyValue('--primary-ink').trim(), primary: getComputedStyle(document.documentElement).getPropertyValue('--tblr-primary').trim()})")
    for scheme, want in (("light", "#8f5400"), ("dark", "#f2bd4a")):
        got = run_page(build(NOW), tmp_path / scheme, NOW, probe, size=(390, 900), cdn=True, init=dark_init("honey", scheme))
        assert got == {"fill": want, "ink": want, "primary": want}
