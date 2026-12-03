"""One meme at a time, as the build writes it (no browser): which themes the picture card takes the wizard cat's place in (the resolution of
`[picture_card] themes` against what the page can ever show), the two CSS rules that make the swap (generated from one list, so they are exact
complements), the page cases (where the cat's column and the card's column are, what is in the CSS, what the script is told), and that nothing the
config says can fail a build or reach an alert. The browser side is tests/test_one_meme.py.
一次只有一个表情包（只看生成的页面，不用浏览器）：对比图卡片在哪些主题里取代巫师猫（`[picture_card] themes` 和页面真正能显示的主题对照）、
让它们交换的两条 CSS 规则（出自同一份列表，所以一定互补）、各种页面情形，以及配置里的任何内容都不会让生成失败或出现在提示里。浏览器那一面在 tests/test_one_meme.py。"""
from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

import pytest
from conftest import FakeCanvas, item, pt
from pics import png, uri
from test_english import CJK, everything
from test_picture_card import AFTER, BEFORE, FULL, conf, prep

from purrfessor import picture_card, render, themes
from purrfessor.i18n import STRINGS, T

NOW = pt("2026-10-09 12:00")
SHOW_MINE = ':root[data-palette="mine"] #pcard-col{display:block!important}'
HIDE_MINE = ':root[data-palette="mine"] #meme-col{display:none}'
NOT_SET = ":root:not([data-palette])"

# the config of the production-shaped page: two themes offered, the card theme the default, a name for the built-in one, a card limited to "mine"
E2E = {"default": "mine", "offer": ["default", "mine"], "default_name": {"zh": "Purrfessor", "en": "Purrfessor"},
       "custom": [{"id": "mine", "extends": "honey", "name": {"zh": "暖黄", "en": "Warm"}}]}
E2E_TOML = ('\n[theme]\ndefault = "mine"\noffer = ["default", "mine"]\ndefault_name = { zh = "Purrfessor", en = "Purrfessor" }\n'
            '[[theme.custom]]\nid = "mine"\nextends = "honey"\nname = { zh = "暖黄", en = "Warm" }\n')
CARD_MINE = {**FULL, "themes": ["mine"]}


def e2e(card=CARD_MINE, theme_toml=E2E_TOML, features=""):
    return conf(card, features=features, extra=theme_toml)


def card_of(themes_value, theme=E2E, **kw):
    card = {"before": {"image": BEFORE}, **({} if themes_value is ... else {"themes": themes_value})}
    return prep(card, theme=theme, **kw)


# ---------------------------------------------------------------- Look.reachable: the one list a card limit is compared with

@pytest.mark.parametrize("cfg, want", [
    ({}, ["default", "honey", "mint", "slate"]),
    ({"picker": False}, ["default"]),
    (E2E, ["default", "mine"]),
    ({**E2E, "picker": False}, ["mine"]),                                                  # locked: everyone sees the configured default
    ({"offer": ["honey"]}, ["default", "honey"]),
    ({"offer": ["default"]}, ["default"]),                                                  # one theme offered: no picker, nothing to choose
    ({"default": "mint", "picker": False}, ["mint"]),
    ({"default": "mint"}, ["default", "honey", "mint", "slate"]),
    ({"offer": ["mint"], "default": "mint"}, ["default", "mint"]),
    ({"custom": "broken"}, ["default", "honey", "mint", "slate"]),                          # a wrong custom list costs the custom themes only
    ({"default": "nope"}, ["default", "honey", "mint", "slate"])])
def test_reachable_is_every_offered_theme_with_a_picker_and_only_the_default_without_one(cfg, want):
    look = themes.prepare(type("S", (), {"theme": cfg, "base": Path.cwd()})(), T("en"))
    assert look.reachable == want and look.default in look.reachable
    assert look.reachable is not look.ids or look.picker                                    # a copy: nobody edits the offer by accident


def test_a_theme_setting_that_broke_gives_the_fallback_look_whose_only_theme_is_the_default(monkeypatch, capsys):
    monkeypatch.setattr(themes, "palette_rules", lambda *a: 1 / 0)
    look = themes.prepare(type("S", (), {"theme": E2E, "base": Path.cwd()})(), T("en"))
    assert look.reachable == ["default"] and not look.picker and look.problems


@pytest.mark.parametrize("picker", [True, False])
@pytest.mark.parametrize("default", ["default", "mine"])
def test_the_ids_the_script_in_the_page_can_set_are_exactly_reachable(build, picker, default):
    """Read from the script of a built page: its map of ids, its default and its lock. (Running it in Chrome is in test_one_meme.py.)"""
    cfg = {"default": default, "picker": picker, "offer": ["default", "mine"], "custom": [{"id": "mine", "extends": "honey"}]}
    toml = ('\n[theme]\ndefault = "%s"\npicker = %s\noffer = ["default", "mine"]\n[[theme.custom]]\nid = "mine"\nextends = "honey"\n'
            % (default, "true" if picker else "false"))
    page = build(NOW, config=conf(None, extra=toml), lang="en")
    look = themes.prepare(type("S", (), {"theme": cfg, "base": Path.cwd()})(), T("en"))
    script = re.search(r'var T = (\{.*?\}), DEF = ("[a-z-]+"), LOCK = (true|false)', page.html)
    if script is None:
        assert look.reachable == ["default"] and not look.picker                       # no script: the attribute is never set
        return
    ids, lock = set(json.loads(script.group(1))), script.group(3) == "true"
    assert lock == (not look.picker)
    assert (ids == set(look.reachable)) if not lock else (look.reachable == [json.loads(script.group(2))] and ids <= {"default", look.default})


# ---------------------------------------------------------------- what `themes` means (section 1.3 of the spec)

def kind(card):
    return "left out" if not card.ok else ("every" if card.allowed is None else tuple(card.allowed))


@pytest.mark.parametrize("value, theme, want, alerts, log", [
    # absent and "everything": the card is for every theme and the cat is not on the page
    (..., E2E, "every", [], "shown in every theme"),
    (["mine", "default"], E2E, "every", [], "shown in every theme"),
    (["default", "mine", "mine", "default"], E2E, "every", [], "shown in every theme"),                    # duplicates are ignored
    # a strict subset: the card in those themes, the cat in the others
    (["mine"], E2E, ("mine",), [], "shown in 1 of 2 themes"),
    ("mine", E2E, ("mine",), [], "shown in 1 of 2 themes"),
    (["default"], E2E, ("default",), [], "shown in 1 of 2 themes"),
    (["mine", "mine"], E2E, ("mine",), [], "shown in 1 of 2 themes"),
    (["mint", "default"], {}, ("default", "mint"), [], "shown in 2 of 4 themes"),                          # in the order of the picker, not of the config
    # some names the page cannot show: one alert with the count
    (["mine", "honey"], E2E, ("mine",), ["warn_card_theme_some"], "shown in 1 of 2 themes"),                # honey exists but is not offered here
    (["mine", "nope", "Mine", "mine "], E2E, ("mine",), ["warn_card_theme_some"], "shown in 1 of 2 themes"),
    (["mine", "nope", "nope"], E2E, ("mine",), ["warn_card_theme_some"], "shown in 1 of 2 themes"),
    (["default", "mine", "nope"], E2E, "every", ["warn_card_theme_some"], "shown in every theme"),
    # nothing it can honour: the card is left out and the cat stays
    (["nope"], E2E, "left out", ["warn_card_themes"], "left out"), ([], E2E, "left out", ["warn_card_themes"], "left out"),
    (5, E2E, "left out", ["warn_card_themes"], "left out"), ({}, E2E, "left out", ["warn_card_themes"], "left out"),
    ([1], E2E, "left out", ["warn_card_themes"], "left out"), (["mine", 5], E2E, "left out", ["warn_card_themes"], "left out"),
    (True, E2E, "left out", ["warn_card_themes"], "left out"), ({"mine": 1}, E2E, "left out", ["warn_card_themes"], "left out"),
    (["Mine"], E2E, "left out", ["warn_card_themes"], "left out"), (["honey"], E2E, "left out", ["warn_card_themes"], "left out"),
    (["mine\n"], E2E, "left out", ["warn_card_themes"], "left out"),
    # no picker: only the default theme is ever shown
    (["mine"], {**E2E, "picker": False}, "every", [], "shown in every theme"),                              # the card for everyone: the page is locked to it
    (["default"], {**E2E, "picker": False}, "left out", ["warn_card_themes"], "left out"),
    (["default", "mine"], {**E2E, "picker": False}, "every", ["warn_card_theme_some"], "shown in every theme"),
    (["default"], {"picker": False}, "every", [], "shown in every theme"),                                  # locked to the default theme itself
    (["mine"], {"picker": False}, "left out", ["warn_card_themes"], "left out"),
])
def test_what_the_themes_of_the_card_mean_against_the_themes_the_page_can_show(value, theme, want, alerts, log):
    theme = {**theme, "custom": theme.get("custom")} if "custom" in theme else theme
    card, look = card_of(value, theme)
    assert kind(card) == want and card.log == log, (card.allowed, card.log)
    t = T("en")
    marks = {"warn_card_themes": t("warn_card_themes"), "warn_card_theme_some": t("warn_card_theme_some", n=1).replace("1", "").split("(s)")[1]}
    said = [k for k, mark in marks.items() if any(mark in p for p in card.problems)]
    assert said == alerts, card.problems
    assert len([p for p in card.problems if "themes" in p]) == len(alerts)
    if card.ok and card.allowed is not None:
        assert card.show and card.hide and set(card.allowed) < set(look.reachable)
    else:
        assert card.show == "" and card.hide == ""
    assert "mine" not in card.log and "default" not in card.log                                             # counts only, never an id


def test_a_theme_that_the_audit_dropped_is_not_a_theme_the_card_can_be_limited_to():
    bad = {"id": "faint", "light": {"page": "#ffffff", "card": "#ffffff", "text": "#aaaaaa", "accent": "#8f5400"}}
    both = {"custom": [{"id": "mine", "extends": "honey"}, bad]}
    card, look = card_of(["faint"], both)
    assert "faint" not in look.reachable and not card.ok and any("themes" in p for p in card.problems)
    card, _ = card_of(["mine", "faint"], both)
    assert kind(card) == ("mine",) and len([p for p in card.problems if "name(s)" in p]) == 1 and card.log == "shown in 1 of 5 themes"


def test_a_page_whose_theme_settings_broke_leaves_the_limited_card_out_with_both_alerts_and_the_cat_stays(monkeypatch, capsys):
    monkeypatch.setattr(themes, "palette_rules", lambda *a: 1 / 0)
    card, look = card_of(["mine"])
    assert look.reachable == ["default"] and not card.ok and card.log == "left out" and card.show == ""
    assert len(look.problems) == 1 and any("themes" in p for p in card.problems)
    card, look = card_of(...)                                                                                 # no limit: the broken theme settings do not matter
    assert card.ok and card.allowed is None and card.log == "shown in every theme"


@pytest.mark.parametrize("lang, word", [("en", "written as text"), ("zh", "都用文字写")])
def test_the_alert_for_a_list_with_something_that_is_not_text_says_what_a_list_may_hold(lang, word):
    """Reproduced: ["mine", 5] left the whole card out with "themes is not a list of themes this page offers", which is false for the valid "mine"."""
    card = prep({"before": {"image": BEFORE}, "themes": ["mine", 5]}, lang, theme=E2E)[0]
    assert not card.ok and len(card.problems) == 1 and word in card.problems[0]
    assert "is not a list" not in card.problems[0]


def test_the_picture_check_comes_before_the_themes_check_and_a_card_without_a_picture_has_no_theme_alert():
    card, _ = prep({"before": {"image": "missing.png"}, "themes": ["nope"]}, theme=E2E)
    assert not card.ok and any("no usable picture" in p for p in card.problems) and not any(p.startswith(T("en")("warn_card_themes")[:20]) and "themes" in p for p in card.problems)


# ---------------------------------------------------------------- the two rules are exact complements

def model(card, cat: bool, attr):
    """A tiny model of the browser for the two generated rules: which of the two columns is displayed while <html> has this attribute (None =
    absent). The card's column carries an inline display:none whenever it is limited (the rule that shows it beats that with !important); the
    cat's column is displayed unless its rule matches."""
    def matches(rule: str) -> bool:
        if not rule:
            return False
        for part in rule.split("{")[0].split(","):
            head = part.split(" #")[0]
            if head == NOT_SET and attr is None:
                return True
            m = re.fullmatch(r':root\[data-palette="([a-z0-9-]+)"\]', head)
            if m and attr == m.group(1):
                return True
        return False
    card_shown = matches(card.show) if card.show else True
    cat_shown = not (matches(card.hide) if cat else False)
    return card_shown, cat_shown


@pytest.mark.parametrize("subset", [s for n in range(1, 4) for s in itertools.combinations(["default", "a", "b"], n)])
@pytest.mark.parametrize("cat", [True, False])
def test_the_show_and_hide_rules_are_built_from_the_same_ids_and_exactly_one_meme_is_displayed_for_every_value(subset, cat):
    custom = [{"id": i, "light": {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"}} for i in ("a", "b")]
    theme = {"custom": custom, "offer": ["default", "a", "b"]}
    card, look = prep({"before": {"image": BEFORE}, "themes": list(subset)}, theme=theme)
    assert look.reachable == ["default", "a", "b"]
    css = card.css(cat)
    rules = [r for r in css.split("\n") if "#pcard-col" in r or "#meme-col" in r]
    if len(subset) == 3:                                                                                          # everything: the card for good, no rule at all
        assert rules == [] and card.ok and card.allowed is None and card.show == "" and card.hide == ""
        return
    assert rules == [card.show] + ([card.hide] if cat else []), rules
    ids = lambda rule: [re.fullmatch(r"(.*) #(?:pcard|meme)-col", x).group(1) for x in rule.split("{")[0].split(",")]      # noqa: E731
    want = [NOT_SET if i == "default" else f':root[data-palette="{i}"]' for i in subset]
    assert ids(card.show) == want and ids(card.hide) == want                                                      # one list, twice
    assert card.show.endswith("{display:block!important}") and card.hide.endswith("{display:none}")
    assert css.count("{") == css.count("}") and ".pair" not in css and "col-lg-6" not in css
    assert css.count("!important") == 1 and "!important" in card.show                                             # needed only to beat the inline style
    assert "!important" not in picture_card.CSS and "!important" not in card.hide
    for attr in (None, "default", "a", "b", "z", "", "A", "a ", "__proto__", "honey"):
        shown_card, shown_cat = model(card, cat, attr)
        listed = (attr is None and "default" in subset) or (attr in subset and attr != "default")
        assert shown_card == listed, (subset, attr)
        if cat:
            assert shown_card != shown_cat, (subset, attr)                                                        # exactly one meme
        else:
            assert shown_cat is True                                                                              # no cat on the page: only the card can show


def test_only_validated_ids_reach_the_css_and_the_selector_function_refuses_any_other():
    for bad in ("", "A", "a b", 'a"]{}', "x</style>", "-a", "a" * 25, "default;"):
        with pytest.raises(AssertionError):
            picture_card.sel(bad)
    assert picture_card.sel("default") == NOT_SET and picture_card.sel("mine") == ':root[data-palette="mine"]'
    card, _ = card_of(['mine"]{}', "mine"])
    assert card.ok and card.allowed == ["mine"] and "{}" not in card.css(True).replace("{display", "") and card.show == SHOW_MINE and card.hide == HIDE_MINE


def test_the_css_of_a_card_is_empty_without_a_card_and_without_a_limit_it_is_the_card_css_only():
    assert picture_card.Card().css(True) == "" and picture_card.Card().css(False) == "" and picture_card.Card().column() == ""
    card, _ = card_of(...)
    assert card.css(True) == card.css(False) == picture_card.CSS and card.column() == f'<div class="col-12" id="pcard-col">{card.inner}</div>'
    limited, _ = card_of(["mine"])
    assert limited.css(True) == "\n".join([picture_card.CSS, SHOW_MINE, HIDE_MINE]) and limited.css(False) == "\n".join([picture_card.CSS, SHOW_MINE])
    assert limited.column() == f'<div class="col-12" id="pcard-col" style="display:none">{limited.inner}</div>'
    assert limited.css(True).count("display:none") == 1 + picture_card.CSS.count("display:none")


# ---------------------------------------------------------------- the page cases

CAT_COL = re.compile(r'(<div class="col-12"(?: id="meme-col")?>)(<div class="card"><div class="card-body"><div class="meme meme-.*?'
                     r'aria-valuemax="100"><div class="progress-bar meme-bar" style="width:[\d.]+%"></div></div></div></div></div></div>)', re.S)


def facts(page) -> dict:
    h = page.html
    css = (re.search(r'<style id="look-css">(.*?)</style>', h, re.S) or [None, ""])[1]
    cat = CAT_COL.search(h)
    col = re.search(r'<div class="col-12"( id="pcard-col"[^>]*)>', h)
    return {"cat": cat.group(1) if cat else None, "card": col.group(1) if col else None,
            "rules": [r for r in css.split("\n") if "#pcard-col" in r or "#meme-col" in r], "pc_css": ".pc{" in css,
            "meme": bool(page.data["meme"]), "alerts": len(page.warnings)}


CASES = [
    ("no card", conf(None, extra=E2E_TOML), dict(cat='<div class="col-12">', card=None, rules=[], pc_css=False, meme=True, alerts=0)),
    ("limited to mine", e2e(), dict(cat='<div class="col-12" id="meme-col">', card=' id="pcard-col" style="display:none"',
                                     rules=[SHOW_MINE, HIDE_MINE], pc_css=True, meme=True, alerts=0)),
    ("limited, meme off", e2e(features="meme = false"), dict(cat=None, card=' id="pcard-col" style="display:none"', rules=[SHOW_MINE], pc_css=True, meme=False, alerts=0)),
    ("no limit", e2e(FULL), dict(cat=None, card=' id="pcard-col"', rules=[], pc_css=True, meme=False, alerts=0)),
    ("every theme named", e2e({**FULL, "themes": ["default", "mine"]}), dict(cat=None, card=' id="pcard-col"', rules=[], pc_css=True, meme=False, alerts=0)),
    ("limited to default", e2e({**FULL, "themes": ["default"]}), dict(
        cat='<div class="col-12" id="meme-col">', card=' id="pcard-col" style="display:none"', pc_css=True, meme=True, alerts=0,
        rules=[f"{NOT_SET} #pcard-col{{display:block!important}}", f"{NOT_SET} #meme-col{{display:none}}"])),
    ("unreachable limit, no picker", e2e({**FULL, "themes": ["default"]}, E2E_TOML.replace('offer =', 'picker = false\noffer =')),
     dict(cat='<div class="col-12">', card=None, rules=[], pc_css=False, meme=True, alerts=1)),
    ("a limit that is every theme, no picker", e2e(CARD_MINE, E2E_TOML.replace('offer =', 'picker = false\noffer =')),
     dict(cat=None, card=' id="pcard-col"', rules=[], pc_css=True, meme=False, alerts=0)),
    ("one name the page cannot show", e2e({**FULL, "themes": ["mine", "honey"]}), dict(
        cat='<div class="col-12" id="meme-col">', card=' id="pcard-col" style="display:none"', rules=[SHOW_MINE, HIDE_MINE], pc_css=True, meme=True, alerts=1)),
    ("a limit of nothing", e2e({**FULL, "themes": 5}), dict(cat='<div class="col-12">', card=None, rules=[], pc_css=False, meme=True, alerts=1)),
    ("card off", e2e(CARD_MINE, features="picture_card = false"), dict(cat='<div class="col-12">', card=None, rules=[], pc_css=False, meme=True, alerts=0)),
]


@pytest.mark.parametrize("name, config, want", CASES, ids=[c[0] for c in CASES])
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_page_cases(build, name, config, want, lang):
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=config, lang=lang)
    assert facts(page) == want, name
    h = page.html.split("<body")[1]
    assert h.count('id="meme"') == (1 if want["cat"] else 0) and h.count('id="pcard-col"') == (1 if want["card"] else 0) and h.count('id="meme-col"') == (1 if want["cat"] and "meme-col" in want["cat"] else 0)
    order = [h.index(x) for x in ('id="next-due"', 'id="meme"' if want["cat"] else None, 'id="pcard"' if want["card"] else None, 'id="todo"', 'id="today"') if x]
    assert order == sorted(order) and len(order) == 3 + bool(want["cat"]) + bool(want["card"])                     # next cards < cat < card < to-do < today
    if want["cat"] and want["card"]:
        assert h.index('id="meme"') < h.index('id="pcard"') and h.index('id="meme-col"') < h.index('id="pcard-col"')
    assert 'class="col-12 col-lg-6' not in h and "col-lg-6" not in h.split('id="todo"')[0].split('id="next-due"')[1]


def test_a_page_with_the_cat_file_missing_has_the_card_alone_and_a_hidden_column_when_it_is_limited(build, monkeypatch, tmp_path):
    monkeypatch.setattr(render, "CAT", tmp_path / "no-cat.jpg")
    page = build(NOW, config=e2e(), lang="en")
    assert facts(page) == dict(cat=None, card=' id="pcard-col" style="display:none"', rules=[SHOW_MINE], pc_css=True, meme=False, alerts=0)


def test_a_page_without_a_card_is_the_page_of_the_card_switched_off_and_carries_nothing_of_the_card(build):
    for lang in ("zh", "en"):
        bare = build(NOW, config=conf(None, extra=E2E_TOML), lang=lang).html
        off = build(NOW, config=conf(CARD_MINE, features="picture_card = false", extra=E2E_TOML), lang=lang).html
        assert bare == off
        for needle in ("pcard", "meme-col", ".pc-", ".pc{", "#pcard-col", "pc-row"):
            assert needle not in bare, needle
        broken = build(NOW, config=conf({"before": {"image": "missing.png"}, "themes": ["mine"]}, extra=E2E_TOML), lang=lang).html
        assert "pcard" not in broken and "meme-col" not in broken and ".pc{" not in broken


def test_the_cat_column_of_a_page_that_shares_its_place_is_the_cat_column_of_a_page_without_a_card_with_only_its_id_added(build):
    for lang in ("zh", "en"):
        bare = CAT_COL.search(build(NOW, config=conf(None, extra=E2E_TOML), lang=lang).html)
        shared = CAT_COL.search(build(NOW, config=e2e(), lang=lang).html)
        assert bare and shared and bare.group(1) == '<div class="col-12">' and shared.group(1) == '<div class="col-12" id="meme-col">'
        assert bare.group(2) == shared.group(2)                                                                    # the picture, the caption box, the aria-label, the numbers


def test_the_data_of_the_cat_is_set_while_it_is_on_the_page_and_empty_when_it_is_not(build):
    assert build(NOW, config=e2e(), lang="en").data["meme"] == build(NOW, config=conf(None, extra=E2E_TOML), lang="en").data["meme"] != {}
    assert build(NOW, config=e2e(FULL), lang="en").data["meme"] == {} and build(NOW, config=e2e(features="meme = false"), lang="en").data["meme"] == {}


# ---------------------------------------------------------------- the English page and what no config can do

@pytest.mark.parametrize("dname", ['{ zh = "喵教授", en = "Purrfessor" }', '"喵教授"', '"Purrfessor"'])
@pytest.mark.parametrize("limit", [CARD_MINE, FULL])
def test_the_english_page_of_the_production_shaped_config_has_no_chinese_anywhere(build, dname, limit):
    toml = E2E_TOML.replace('default_name = { zh = "Purrfessor", en = "Purrfessor" }', f"default_name = {dname}").replace('name = { zh = "暖黄", en = "Warm" }', 'name = { zh = "暖黄", en = "Warm" }')
    cfg = {**limit, "title": {"zh": "对比", "en": "Compare"}}
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=e2e(cfg, toml), lang="en")
    assert not CJK.search(everything(page.html)), CJK.findall(everything(page.html))[:5]
    assert 'class="look-name">Warm</span>' in page.html and ('class="look-name">Purrfessor</span>' in page.html) == ("Purrfessor" in dname)
    zh = build(NOW, config=e2e(cfg, toml), lang="zh")
    assert 'class="look-name">暖黄</span>' in zh.html


ODD = [False, True, 0, 5, -1, 1.5, "", " ", "x", [], [1], {}, {"a": 1}, ["nope"], "mine", ["mine", "nope"], ["mine", 5], "‮#fff", "x" * 3000, "</style><script>"]


def test_no_odd_value_at_the_themes_or_the_default_name_raises_and_nothing_of_the_config_reaches_an_alert_or_the_css():
    secret = "Zq9-private"
    seen = 0
    for odd in ODD:
        for lang in ("zh", "en"):
            for theme in ({**E2E, "default_name": odd}, {**E2E, "offer": odd}, {**E2E, "default": odd}, {**E2E, "picker": odd}):
                card, look = prep({"before": {"image": BEFORE}, "themes": odd, secret: odd}, lang, theme=theme)
                said = " ".join(look.problems + card.problems)
                assert secret not in said and secret not in card.css(True) and secret not in look.css + look.script
                assert (not card.ok) or card.inner.startswith('<div class="card pcard"')
                css = card.css(True)
                assert css.count("{") == css.count("}") and "</style" not in css and card.show.count("!important") <= 1
                if card.show:
                    assert set(re.findall(r'data-palette="([^"]*)"', card.show + card.hide)) <= set(look.reachable)
                seen += 1
    assert seen > 150
    for lang in ("zh", "en"):
        card, look = prep({"before": {"image": BEFORE}, "themes": [secret, "mine"]}, lang, theme={**E2E, "default_name": secret, "zzz": {secret: 1}})
        assert secret not in " ".join(look.problems + card.problems) and secret not in look.css + look.script and secret not in card.css(True)


def test_the_new_texts_exist_in_both_languages_and_the_zh_ones_ask_for_nothing_the_en_ones_do_not():
    for key in ("warn_card_themes", "warn_card_theme_some", "warn_theme_name", "why_dname"):
        assert key in STRINGS["en"] and key in STRINGS["zh"] and not CJK.search(STRINGS["en"][key])
    assert "{n}" in STRINGS["en"]["warn_card_theme_some"] and "{n}" in STRINGS["zh"]["warn_card_theme_some"]
    assert "wizard cat stays" in STRINGS["en"]["warn_card_themes"] and "仍然是巫师猫" in STRINGS["zh"]["warn_card_themes"]
    assert "every theme" not in STRINGS["en"]["warn_card_themes"]                                              # the old, fail-open sentence is gone


def test_the_build_log_of_the_card_is_counts_only(build, capsys):
    for config, want in ((e2e(), "shown in 1 of 2 themes"), (e2e(FULL), "shown in every theme"), (e2e(features="picture_card = false"), "off"),
                         (conf(None, extra=E2E_TOML), "not configured"), (e2e({**FULL, "themes": 5}), "left out")):
        build(NOW, config=config, lang="en")
        out = capsys.readouterr().out
        assert f"· picture card: {want}\n" in out, (want, out)
        assert "mine" not in out.split("· look:")[1].split("\n")[0]


def test_the_picture_card_can_use_a_different_picture_for_each_theme_limit_without_the_other_changing_the_cat(build):
    """The card is just another column: two builds with different pictures have the same cat column."""
    a = build(NOW, config=e2e({"before": {"image": BEFORE}, "themes": ["mine"]}), lang="en").html
    b = build(NOW, config=e2e({"before": {"image": uri(png(30, 40))}, "after": {"image": AFTER}, "themes": ["mine"]}), lang="en").html
    assert CAT_COL.search(a).group(0) == CAT_COL.search(b).group(0)


# ---------------------------------------------------------------- only what is offered costs anything (E3)

def look_css(page) -> str:
    return (re.search(r'<style id="look-css">(.*?)</style>', page.html, re.S) or [None, ""])[1]


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_built_in_theme_that_is_not_offered_adds_not_one_byte_to_the_page(build, lang):
    """A: offer = [default, mine] (mine extends honey). B: the same config without `offer`, so every built-in theme is offered too. Diffing the two
    pages shows what the built-ins cost: all of it is in B. (Both picker the same way, a row of swatches: a switch has CSS of its own.)"""
    a = build(NOW, config=conf(None, extra=E2E_TOML.replace("offer =", 'picker_style = "swatches"\noffer =')), lang=lang)
    b = build(NOW, config=conf(None, extra=E2E_TOML.replace('offer = ["default", "mine"]\n', "")), lang=lang)
    css_a, css_b = look_css(a).split("\n"), look_css(b).split("\n")
    picker = re.search(r'<div id="look".*?(?=\n<footer)', a.html, re.S).group(0)
    script = re.search(r"<script>\n\(function \(\) \{\n  var T = .*?</script>", a.html, re.S).group(0)
    what_it_would_say = r'data-palette="(?:honey|mint|slate)"|value="(?:honey|mint|slate)"|Honey|Mint|Slate|蜂蜜黄|薄荷绿|石板灰|"(?:honey|mint|slate)"'
    for part in (picker, script, "\n".join(css_a)):
        assert not re.search(what_it_would_say, part), "a built-in theme that is not offered is in the page"
    assert set(css_a) <= set(css_b)                                                                              # every line of A is a line of B
    only_b = [line for line in css_b if line not in css_a]
    assert only_b and all(re.search(r'data-palette="(?:honey|mint|slate)"', line) for line in only_b), only_b      # and what is only in B names a built-in theme
    keys = lambda page: set(json.loads(re.search(r"var T = (\{.*?\}), DEF", page.html).group(1)))     # noqa: E731
    assert keys(a) == {"default", "mine"} and keys(b) == {"default", "honey", "mint", "slate", "mine"}
    assert a.html.count('name="theme"') == 2 and b.html.count('name="theme"') == 5
    assert len(look_css(b)) > len(look_css(a)) and len(b.html) > len(a.html) + 2500, (len(a.html), len(b.html))
    assert len(b.html) - len(a.html) < 9000                                                                       # about 3.6 KB lighter, as the README says


def test_a_theme_that_extends_a_built_in_theme_carries_its_colours_without_the_built_in_theme():
    honey = themes.builtin_themes(themes.Notes(T("en")))["honey"]
    look = themes.prepare(type("S", (), {"theme": E2E, "base": Path.cwd()})(), T("en"))
    assert 'data-palette="honey"' not in look.css and 'data-palette="mine"' in look.css and 'value="honey"' not in look.picker_html
    for mode in ("light", "dark"):
        assert honey.fits[mode].fill in look.css and honey.fits[mode].page in look.css                              # honey's colours, written once, under "mine"
    assert look.css.count(honey.fits["light"].fill) >= 2 and look.mine == 1 and look.ids == ["default", "mine"]
    assert [i for i in re.findall(r'value="([a-z-]+)"', look.picker_html)] == ["default", "mine"]


# ---------------------------------------------------------------- what the README, the example config and the release log say

ROOT = Path(__file__).resolve().parents[1]


def flat(text: str) -> str:
    return " ".join(text.split())


def keeps_own_readme(root: Path) -> bool:
    """A copy that follows the update recipe has `README.md merge=ours` in its .gitattributes: its README is its own, and no rule about the
    template's README applies to it. The template has no such line. 按更新步骤维护的副本在 .gitattributes 里有 `README.md merge=ours`：README 是它自己的。"""
    attrs = root / ".gitattributes"
    return attrs.is_file() and re.search(r"^README\.md\s+merge=ours\s*$", attrs.read_text(encoding="utf-8"), re.M) is not None


@pytest.mark.parametrize("text, own", [(None, False), ("README.md merge=ours\n", True), ("# Keep it\nREADME.md   merge=ours", True),
                                       ("# README.md merge=ours\n", False), ("README.md merge=union\n", False), ("docs/README.md merge=ours\n", False), ("", False)])
def test_a_repo_that_keeps_its_own_readme_is_told_by_its_gitattributes(tmp_path, text, own):
    if text is not None:
        (tmp_path / ".gitattributes").write_text(text, encoding="utf-8")
    assert keeps_own_readme(tmp_path) is own


@pytest.mark.template      # README.md is the one root file a copy keeps as its own (merge=ours): a rule about it belongs to the template, not to a deploy gate
def test_the_readme_says_the_card_takes_the_cats_place_and_never_both_and_uses_one_word_for_a_theme():
    """Reproduced in a clone of the production copy after the merge: this reads README.md, which the copy keeps, so `pytest` with no marker filter
    (`mise run test`) had one failure there. Marked `template` the deploy gate and the Tests workflow of a copy leave it out; now it also skips itself
    in a repo whose README is its own."""
    if keeps_own_readme(ROOT):
        pytest.skip("this repo keeps a README of its own (merge=ours): the rules about the template's README are the template's")
    readme = flat((ROOT / "README.md").read_text(encoding="utf-8"))
    for must in ("Themes · 主题", "## 🎨 Themes and the picture card / 主题和对比图卡片", "in the wizard cat's place", "The page shows one of the two, never both",
                 "one full row on every screen width", "never wider than the cat's picture", "no reload and no flash", "the cat is not on the page at all",
                 "leaves the card out, with an alert, and the cat stays", "One name written as text works", "a list must hold only text", "`[features] meme = false` removes the cat", "`[features] picture_card = false` removes the card",
                 "(a frame under 56 px on either side, the footer's copy under 40 px: a flat strip is too short)", "Without JavaScript the built-in theme and its cat are shown", "has to be committed",
                 "A theme with no colours at all is allowed", "`default_name` only renames the page's own look in the picker (the built-in theme, id `default`): it has nothing to do with which theme a new visitor sees",
                 "everyone then sees the theme named in `[theme] default`", "picture, caption and dimming", "with `meme = false` a limited card shows in its themes and nothing shows in the others",
                 "Keep theme names short", "a built-in theme that is not in `offer` adds nothing to the page",
                 "**Updating a copy that is already deployed.**", "about 9.8 KB more per page", "add `picker = false` (or `offer = [\"default\"]`)", "**upload the new config first**"):
        assert must in readme, must
    for gone in ("next to the wizard cat", "half of a row", "directly below the cat", "Tabler's own", "colour theme", "Colour theme", "配色", "colour scheme", "everyone sees `default`"):
        assert gone not in readme, gone


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_copy_that_never_mentions_themes_gains_the_picker_and_picker_false_or_one_offered_theme_keeps_the_old_page(build, lang):
    """What the README says about updating a copy (about 9.8 KB more per page; `picker = false` or `offer = ["default"]` keeps it exactly as it was):
    measured on the real page, with the release log off so that its new entry is not counted."""
    page = lambda theme: build(NOW, config=conf(None, features="whatsnew = false", extra=theme), lang=lang).html   # noqa: E731
    plain, off, one = page(""), page("\n[theme]\npicker = false\n"), page('\n[theme]\noffer = ["default"]\n')
    extra = len(plain.encode()) - len(off.encode())
    assert 9_000 <= extra <= 10_500, extra                                   # the README says about 9.8 KB: change the README when this moves
    assert one == off and 'id="look"' not in off and 'id="look"' in plain    # one offered theme is no picker: the same bytes as picker = false


def test_the_example_config_says_the_same_in_its_comments():
    text = flat((ROOT / "purrfessor" / "templates" / "purrfessor.example.toml").read_text(encoding="utf-8"))
    for must in ("the before / after card that takes the wizard cat's place", '# default_name = { zh = "喵教授", en = "Purrfessor" }', "not which theme a new visitor sees",
                 "WITHOUT themes the card replaces the cat in every theme and the cat is left out of the page", "the cat shows in every other theme",
                 "the themes in which it takes the cat's place", "one name or a list of names, all written as text", "suits a picture about 100 px wide", "must be committed like any file", "取代巫师猫的前后对比图卡片"):
        assert must in text, must
    for gone in ("next to the wizard cat", "猫猫旁边", "配色", "Colour themes"):
        assert gone not in text, gone


def test_the_release_log_of_0_6_0_names_no_built_in_theme_and_has_the_two_entries_of_this_release():
    import tomllib
    release = next(r for r in tomllib.loads((ROOT / "purrfessor" / "changelog.toml").read_text(encoding="utf-8"))["release"] if r["version"] == "0.6.0")
    entries = release["entry"]
    assert release["version"] == "0.6.0" and [e.get("tag") for e in entries] == ["new", "new", "infra"]
    assert entries[0]["en"]["title"] == "Pick a theme for the page" and entries[0]["zh"]["title"] == "页面可以换主题"
    assert entries[1]["en"]["title"] == "A theme can swap the cat for a picture card" and entries[1]["zh"]["title"] == "某个主题里，猫猫换成对比图"
    for e in entries[:2]:
        for lang in ("zh", "en"):
            said = e[lang]["title"] + " " + e[lang]["body"]
            assert not re.search(r"Honey|Mint|Slate|蜂蜜|薄荷|石板|colour scheme|配色", said), said
    assert "The page never shows both" in entries[1]["en"]["body"] and "页面上永远只有一个表情包" in entries[1]["zh"]["body"]
    assert [len(entries[i][lang][part]) for i in (0, 1) for lang in ("zh", "en") for part in ("title", "body")] == [7, 82, 25, 257, 13, 74, 43, 252]


# ---------------------------------------------------------------- a theme with no colours (finding 17: legal, offered, and the plain way to switch only the card)

PLAIN_TOML = '\n[theme]\ndefault = "plain"\noffer = ["default", "plain"]\n[[theme.custom]]\nid = "plain"\n'


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_theme_with_no_colours_is_accepted_without_an_alert_offered_and_a_card_limited_to_it_works(build, lang):
    look = themes.prepare(type("S", (), {"theme": {"default": "plain", "offer": ["default", "plain"], "custom": [{"id": "plain"}]}, "base": Path.cwd()})(), T(lang))
    assert look.problems == [] and look.ids == ["default", "plain"] and look.reachable == ["default", "plain"]
    assert 'data-palette="plain"' not in look.css                                                  # it changes no colour: nothing is written for it
    page = build(NOW, config=conf({**FULL, "themes": ["plain"]}, extra=PLAIN_TOML), lang=lang)
    assert page.warnings == [] and 'value="plain"' in page.html and 'value="default"' in page.html
    assert facts(page) == dict(cat='<div class="col-12" id="meme-col">', card=' id="pcard-col" style="display:none"',
                               rules=[SHOW_PLAIN, HIDE_PLAIN], pc_css=True, meme=True, alerts=0)
    assert 'value="plain" checked' in page.html                                                    # the config default: a first visit shows the card


SHOW_PLAIN = ':root[data-palette="plain"] #pcard-col{display:block!important}'
HIDE_PLAIN = ':root[data-palette="plain"] #meme-col{display:none}'
