"""The before / after picture card (purrfessor/picture_card.py), as markup: what each field becomes, what is left out when a field is missing, how
the cat's column and the card's column are written, and that nothing a config says can fail a build or reach an alert. Which themes it takes the
cat's place in (the matrix, the CSS, the page cases) is in test_meme_slot.py; the layout in a browser is in test_picture_card_layout.py and test_one_meme.py.
前后对比卡片的页面结构、缺字段时省掉什么、猫猫和卡片两列怎么写，以及配置里的任何内容都不会让生成失败或出现在提示里；在哪些主题里取代猫猫在
test_meme_slot.py；浏览器里的排版在 test_picture_card_layout.py 和 test_one_meme.py。"""
from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import CONFIG, FakeCanvas, item, pt
from pics import png, uri
from test_english import CJK, everything
from test_template import HOSTILE, live_tags

from purrfessor import picture_card, pictures, render, themes
from purrfessor.i18n import T

NOW = pt("2026-10-09 12:00")
BEFORE, AFTER, TINY = uri(png(100, 150)), uri(png(100, 150, (200, 120, 80))), uri(png(30, 30))


def toml_of(table: dict, path: str) -> str:
    """A dict as TOML: the plain values of a table first, then its sub-tables."""
    plain = "".join(f"{k} = {json.dumps(v)}\n" for k, v in table.items() if not isinstance(v, dict))
    subs = "".join(toml_of(v, f"{path}.{k}") for k, v in table.items() if isinstance(v, dict))
    return f"\n[{path}]\n{plain}{subs}"


def conf(card: dict | None = None, features: str = "", extra: str = "") -> str:
    return CONFIG + (toml_of(card, "picture_card") if card is not None else "") + extra + (f"\n[features]\n{features}" if features else "")


FULL = {"title": {"zh": "学习计划", "en": "Study plan"},
        "before": {"image": BEFORE, "caption": {"zh": "第一周", "en": "Week 1"}, "badge": "A1", "corner": "top-right", "size": "small"},
        "arrow": {"title": {"zh": "练习", "en": "Practice"}, "note": {"zh": "每天两小时\n坚持", "en": "two hours a day\nevery day"}},
        "after": {"image": AFTER, "caption": {"zh": "第十周", "en": "Week 10"}, "badge": "B2", "corner": "bottom-left", "size": "large"},
        "footer": {"image": "before", "text": {"zh": "平均分 62 到 88", "en": "Quiz average 62 -> 88"}}}


class Settings:
    """What picture_card reads of Settings: the table, the folder of the config and the feature switches."""

    def __init__(self, card, base, features):
        self.picture_card, self.base, self.features = card, Path(base or Path.cwd()), features

    def on(self, name):
        return self.features.get(name, True)


def S_of(card, base=None, **features):
    return Settings(card, base, features)


def prep(card, lang="en", base=None, theme=None, **features):
    s = S_of(card, base, **features)
    look = themes.prepare(SimpleNamespace(theme=theme, base=s.base), T(lang))
    return picture_card.prepare(s, T(lang), look), look


def imgs(html: str) -> list[dict]:
    return [dict(re.findall(r'([\w-]+)="([^"]*)"', m)) for m in re.findall(r"<img [^>]*>", html)]


def card_html(page) -> str:
    m = re.search(r'<div class="col-12[^"]*" id="pcard-col">.*?</div></div></div></div>', page.html, re.S)
    return m.group(0) if m else ""


# ---------------------------------------------------------------- not there, not touched

@pytest.mark.parametrize("lang", ["zh", "en"])
def test_without_a_picture_card_the_page_has_no_card_no_alert_and_the_cat_keeps_its_wrapper(build, lang):
    page = build(NOW, lang=lang)
    assert 'id="pcard' not in page.html and page.warnings == [] and ".pc-" not in page.html and "pcard" not in page.html
    assert '<div class="col-12"><div class="card"><div class="card-body"><div class="meme meme-' in page.html
    assert "meme-col" not in page.html and "pair" not in re.sub(r'<script type="application/json".*?</script>|<script>.*?</script>', "", page.html, flags=re.S).replace("pairs", "")


OLD_CAT_OPENING = '<div class="col-12"><div class="card"><div class="card-body"><div class="meme meme-en mx-auto"'


def test_the_cat_card_markup_is_the_old_string_unless_the_card_shares_its_place():
    """Its markup was compared once with fef85f0's own function (the same sha256 in zh and en); this pins the rule: without a neighbour it is that
    markup, and with a neighbour the only difference is the id of its column."""
    now = NOW
    for lang in ("zh", "en"):
        old, data = render.meme_card(now, T(lang), now.tzinfo)
        assert old.startswith(OLD_CAT_OPENING.replace("meme-en", f"meme-{lang}")) and 'id="meme-col"' not in old
        slot, data2 = render.meme_card(now, T(lang), now.tzinfo, True)
        assert slot == old.replace('<div class="col-12">', '<div class="col-12" id="meme-col">', 1) and slot.count(' id="meme-col"') == 1 and data == data2
        assert render.meme_card(now, T(lang), now.tzinfo, False) == (old, data) and set(data) == {"year", "start", "next"}


def test_the_card_has_its_own_switch_and_meme_false_does_not_remove_it(build):
    assert 'id="pcard"' in build(NOW, config=conf(FULL), lang="en").html
    off = build(NOW, config=conf(FULL, features="picture_card = false"), lang="en")
    assert 'id="pcard"' not in off.html and ".pc-" not in off.html and off.warnings == []
    no_cat = build(NOW, config=conf(FULL, features="meme = false"), lang="en")
    assert 'id="meme"' not in no_cat.html and 'id="pcard"' in no_cat.html
    assert '<div class="col-12" id="pcard-col">' in no_cat.html and "col-lg-6" not in no_cat.html.split("<body")[1]
    assert 'id="meme"' in off.html and 'id="meme-col"' not in off.html                         # the card off: the cat as it was


def test_a_broken_card_with_the_switch_off_is_not_even_looked_at(build, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a picture was read")
    monkeypatch.setattr(pictures, "load", boom)
    page = build(NOW, config=conf({"before": {"image": "x.png"}, "mystery": 1}, features="picture_card = false"), lang="en")
    assert page.warnings == [] and 'id="pcard"' not in page.html


# ---------------------------------------------------------------- placement

def test_the_card_takes_the_place_of_the_cat_between_the_next_cards_and_the_brief_and_nothing_is_paired(build):
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=conf(FULL), lang="en")
    h = page.html.split("<body")[1]
    assert "col-lg-6" not in h and 'class="col-12 pair"' not in h and "pair" not in re.sub(r'<script.*?</script>', "", h, flags=re.S).replace("pairs", "")
    assert h.count('id="pcard-col"') == 1 and '<div class="col-12" id="pcard-col">' in h and 'id="meme"' not in h and 'id="meme-col"' not in h      # for every theme: no cat
    assert h.index('id="next-due"') < h.index('id="pcard"') < h.index('id="todo"') and h.index('id="pcard"') < h.index('id="today"')
    limited = build(NOW, FakeCanvas(planner=[item(1, 1001, "Essay", pt("2026-10-10 23:59"))]), config=conf({**FULL, "themes": ["honey"]}), lang="en").html.split("<body")[1]
    assert limited.count('class="col-12"') >= 2 and "col-lg-6" not in limited and "pair" not in re.sub(r'<script.*?</script>', "", limited, flags=re.S).replace("pairs", "")
    assert limited.index('id="next-due"') < limited.index('id="meme"') < limited.index('id="pcard"') < limited.index('id="todo"')


def test_with_the_cat_missing_the_card_is_a_row_of_its_own(build, monkeypatch, tmp_path):
    monkeypatch.setattr(render, "CAT", tmp_path / "no-cat.jpg")
    page = build(NOW, config=conf(FULL), lang="en")
    assert 'id="meme"' not in page.html and '<div class="col-12" id="pcard-col">' in page.html and "col-lg-6" not in page.html.split("<body")[1]


def test_the_cat_keeps_its_old_wrapper_whenever_there_is_no_usable_card(build):
    for card in (None, {}, {"title": "only a title"}, {"before": {"image": "missing.png"}}, {"before": {"image": BEFORE}, "themes": ["nope"]}):
        page = build(NOW, config=conf(card), lang="en")
        assert '<div class="col-12"><div class="card"><div class="card-body"><div class="meme' in page.html, card
        assert "col-lg-6" not in page.html.split("<body")[1] and 'id="pcard' not in page.html and 'id="meme-col"' not in page.html, card


# ---------------------------------------------------------------- the markup

def test_a_full_card_is_a_title_two_framed_pictures_an_arrow_and_a_footer_with_a_small_copy():
    card, _ = prep(FULL)
    h = card.inner
    assert card.problems == [] and card.log == "shown in every theme" and card.show == "" and card.hide == "" and card.allowed is None
    assert h.startswith('<div class="card pcard" id="pcard" role="group" aria-labelledby="pcard-title"><div class="card-body"><div class="pc">')
    assert '<div class="pc-title" id="pcard-title">Study plan</div>' in h
    assert '<div class="pc-row" style="--cols:minmax(0,100fr) clamp(5rem,28cqw,8.5rem) minmax(0,200fr)">' in h
    figs = re.findall(r'<figure class="pc-fig">(.*?)</figure>', h)
    assert len(figs) == 2
    assert '<div class="pc-frame" style="--cap:100px">' in figs[0] and '<div class="pc-frame" style="--cap:200px">' in figs[1]
    assert 'alt="Week 1"' in figs[0] and 'alt="Week 10"' in figs[1] and 'width="100" height="150"' in figs[0]
    assert '<span class="pc-badge pc-tr" aria-hidden="true">A1</span>' in figs[0] and '<span class="pc-badge pc-bl" aria-hidden="true">B2</span>' in figs[1]
    assert '<figcaption class="pc-cap" aria-hidden="true">Week 1</figcaption>' in figs[0]
    assert ('<div class="pc-arrow"><div class="pc-arrow-title">Practice</div><div class="pc-arrow-line" aria-hidden="true"><span class="pc-shaft"></span>'
            '<svg class="pc-head" viewBox="0 0 12 12" focusable="false"><path d="M3 1.5 8.5 6 3 10.5"/></svg></div>'
            '<div class="pc-arrow-note">two hours a day<br>every day</div></div>') in h
    foot = re.search(r'<div class="pc-foot">(.*?)</div>', h).group(1)
    assert '<span class="pc-frame pc-mini" style="--cap:56px">' in foot and 'alt=""' in foot and 'pc-mini-badge pc-tr" aria-hidden="true">A1</span>' in foot
    assert '<span class="pc-foot-text">Quiz average 62 -&gt; 88</span>' in foot
    assert h.index("pc-title") < h.index("pc-row") < h.index("pc-arrow-title") < h.rindex("<figure") < h.index("pc-foot")


@pytest.mark.parametrize("lang, title, note", [("zh", "学习计划", "每天两小时<br>坚持"), ("en", "Study plan", "two hours a day<br>every day")])
def test_every_text_is_in_the_page_language(lang, title, note):
    h = prep(FULL, lang)[0].inner
    assert f">{title}</div>" in h and note in h


def test_the_markup_uses_no_heading_section_live_region_or_cat_class_and_every_id_is_unique():
    h = prep(FULL)[0].inner
    assert not re.search(r"<h[1-6][ >]|<section|aria-live|\bmeme", h)
    ids = re.findall(r'\bid="([^"]+)"', h)
    assert ids == ["pcard", "pcard-title"] and len(set(ids)) == 2
    assert 'aria-hidden="true"' in h and h.count("<figure") == 2 and "<script" not in h and "onerror" not in h


def test_alt_is_the_caption_and_no_caption_means_a_decorative_picture():
    h = prep({"before": {"image": BEFORE}, "after": {"image": AFTER, "caption": "Week 10\nbetter"}})[0].inner
    assert [i["alt"] for i in imgs(h)] == ["", "Week 10 better"]
    assert h.count("pc-cap") == 1 and "Week 10<br>better" in h
    assert "aria-labelledby" not in h and "pc-title" not in h and 'role="group"' not in h             # no title: no label and no group


def test_the_arrow_and_the_footer_picture_are_hidden_from_a_screen_reader_but_their_words_are_not():
    h = prep(FULL)[0].inner
    assert 'class="pc-arrow-line" aria-hidden="true"' in h and 'class="pc-arrow-title">' in h and 'class="pc-arrow-note">' in h
    assert 'class="pc-arrow-title" aria-hidden' not in h and 'class="pc-foot-text" aria-hidden' not in h


def test_the_only_numbers_in_a_style_attribute_are_integers():
    h = prep(FULL)[0].inner
    for style in re.findall(r'style="([^"]*)"', h):
        assert re.fullmatch(r"--(?:cap:\d+px|cols:minmax\(0,\d+fr\) clamp\(5rem,28cqw,8\.5rem\) minmax\(0,\d+fr\))", style), style


def test_the_picture_text_is_the_canonical_data_uri_and_the_path_never_reaches_the_page(tmp_path):
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "before.png").write_bytes(png(40, 60))
    card, _ = prep({"before": {"image": "pics/before.png"}}, base=tmp_path)
    src = imgs(card.inner)[0]["src"]
    assert src == uri(png(40, 60)) and "pics" not in card.inner and "before.png" not in card.inner and card.problems == []


@pytest.mark.parametrize("size, want", [("small", 100), ("normal", 150), ("large", 200), (None, 150)])
def test_the_size_words_are_one_one_and_a_half_and_two_times_the_pixels_and_never_more(size, want):
    part = {"image": BEFORE, **({"size": size} if size else {})}
    h = prep({"before": part, "after": {"image": AFTER, "size": "large"}})[0].inner
    assert f'style="--cap:{want}px"' in h.split("<figure", 2)[1]
    assert re.search(rf"--cols:minmax\(0,{want}fr\) clamp\(5rem,28cqw,8\.5rem\) minmax\(0,200fr\)", h)
    assert 'style="--cap:300px"' not in h and 'style="--cap:400px"' not in h


def test_the_weights_follow_the_caps_so_a_large_picture_is_twice_a_small_one_on_every_width():
    h = prep({"before": {"image": uri(png(50, 50)), "size": "small"}, "after": {"image": uri(png(50, 50)), "size": "large"}})[0].inner
    assert "--cols:minmax(0,50fr) clamp(5rem,28cqw,8.5rem) minmax(0,100fr)" in h


@pytest.mark.parametrize("w, h, stacked", [(120, 100, False), (121, 100, True), (100, 150, False), (300, 100, True), (100, 100, False), (60, 50, False), (61, 50, True)])
def test_a_landscape_picture_stacks_the_card_from_a_ratio_above_1_2(w, h, stacked):
    html = prep({"before": {"image": uri(png(w, h))}, "after": {"image": uri(png(100, 150))}})[0].inner
    assert ("pc-stack" in re.search(r'<div class="(pc(?: pc-[a-z]+)*)">', html).group(1)) == stacked


@pytest.mark.parametrize("w, h, cap", [(50, 400, 45), (100, 400, 90), (64, 64, 96), (300, 100, 450), (1, 1, 2), (400, 100, 600)])
def test_a_tall_a_square_and_a_wide_picture_get_a_cap_that_keeps_them_under_360_px(w, h, cap):
    assert f'style="--cap:{cap}px"' in prep({"before": {"image": uri(png(w, h))}})[0].inner


def test_one_picture_alone_has_no_arrow_and_its_arrow_texts_are_dropped():
    for key in ("before", "after"):
        card, _ = prep({key: {"image": BEFORE, "caption": "Only"}, "arrow": {"title": "Practice", "note": "n"}})
        h = card.inner
        assert 'class="pc pc-solo"' in h and "pc-arrow" not in h and "Practice" not in h and h.count("<figure") == 1 and card.problems == []
        assert '<div class="pc-row"><figure' in h


def test_the_geometry_constants_and_rules_of_a_card_in_a_full_row():
    assert (picture_card.MINI, picture_card.BADGE_MIN, picture_card.BADGE_MIN_MINI) == (56, 56, 40)
    assert picture_card.ARROW_COLUMN == "clamp(5rem,28cqw,8.5rem)"
    css = picture_card.CSS
    assert ".pc{container-type:inline-size;width:100%;max-width:560px;margin-inline:auto}" in css and "40rem" not in css      # the cat picture's own width
    assert ".pair" not in css and ".pcard .card-body" not in css and "col-lg" not in css
    assert re.search(r"\.pc-arrow-title\{[^}]*font-size:\.875rem", css) and re.search(r"\.pc-arrow-note\{[^}]*font-size:\.75rem", css)
    assert ".pc-mini{flex:none;width:100%;max-width:calc(var(--cap) + 2px);margin-inline:0}" in css                             # not pushed apart by the frame's auto margins
    assert ".pc-mini-badge{min-width:1.125rem;height:1.125rem;padding:0 .2rem;font-size:.625rem}" in css
    assert "!important" not in css and re.search(r"@container \(max-width:15rem\)", css) and "17rem" not in css


FORCED = "@media (forced-colors:active){.pc-shaft{forced-color-adjust:none;background:CanvasText}}"


def test_the_arrow_shaft_survives_forced_colours():
    """Reproduced in the emulator (forcedColors: active, 1280 px): the shaft is a background, which forced colours turn into the canvas colour,
    so it was white on a white card (128 x 3 px, invisible) and only the chevron was left. Now it is CanvasText. (Headless Chrome here has no
    forced-colors switch, so this pins the CSS text; the page of an ordinary visitor is unchanged because the rule sits inside the media query.)"""
    css = picture_card.CSS
    assert css.endswith(FORCED) and css.count("forced-colors") == 1 and css.count("{") == css.count("}")
    assert ".pc-shaft{flex:1;height:3px;border-radius:2px;background:currentColor}" in css            # what everybody else sees
    card, _ = prep({"before": {"image": BEFORE}, "after": {"image": AFTER}})
    assert FORCED in card.css(True) and FORCED in card.css(False)
    assert "forced-colors" not in prep(None)[0].css(True)                                              # a page without a card carries nothing


@pytest.mark.parametrize("width, shown", [(54, False), (55, False), (56, True), (57, True)])
def test_a_round_label_is_drawn_only_on_a_picture_whose_frame_is_at_least_56_px(width, shown):
    """Reproduced: a 26 px label on a 24 px frame of a 16 px picture was clipped. The size words give caps of 1x / 1.5x / 2x the picture's width."""
    card, _ = prep({"before": {"image": uri(png(width, width)), "badge": "A1", "size": "small"}})
    assert ("pc-badge" in card.inner) == shown and f'style="--cap:{width}px"' in card.inner and card.problems == []
    assert ("A1" in card.inner) == shown                                                    # not hidden by CSS: not written at all


@pytest.mark.parametrize("width, shown", [(19, False), (20, True), (28, True)])
def test_a_round_label_on_the_footers_small_copy_needs_a_frame_of_at_least_40_px(width, shown):
    """The copy is drawn at most 56 px wide and at most twice its own pixels: a 19 px picture is 38 px, a 20 px one 40."""
    card, _ = prep({"before": {"image": BEFORE}, "footer": {"image": uri(png(width, width)), "badge": "Z", "text": "x"}})
    foot = re.search(r'<div class="pc-foot">(.*?)</div>', card.inner).group(1)
    assert ("pc-mini-badge" in foot) == shown and f'style="--cap:{min(56, 2 * width)}px"' in foot
    copy, _ = prep({"before": {"image": uri(png(30, 30)), "badge": "A1", "size": "large"}, "footer": {"image": "before", "text": "x"}})
    assert "pc-mini-badge" in copy.inner and copy.inner.count("pc-badge") == 2                    # a copy of a 60 px picture is 56 px: label on both
    tiny, _ = prep({"before": {"image": uri(png(18, 18)), "badge": "A1", "size": "large"}, "footer": {"image": "before", "text": "x"}})
    assert "pc-badge" not in tiny.inner                                                           # 36 px both ways: no label on the frame (<56) or the copy (<40)


@pytest.mark.parametrize("w, h, main, mini", [
    (108, 144, True, True), (120, 120, True, True), (130, 100, True, True),           # tall, square, a little flat: a label on both
    (300, 100, True, False), (400, 100, True, False), (150, 100, True, False),       # flat: the footer copy is a strip 56 px wide and 19 to 37 px tall
    (500, 100, False, False), (2000, 100, False, False)])                            # very flat: 48 px or less on a phone, so no label even on the main frame
def test_a_round_label_needs_room_on_both_sides_of_the_frame_a_flat_picture_gets_none(w, h, main, mini):
    """Reproduced: the footer copy of a 300 x 100 picture is 56 x 19 px and its 18 px label (4.8 px from the corner) stuck out of it and was cut
    off. The width alone decided; now the shorter side must be 56 px (40 px on the footer's copy) at the size the picture is drawn at: a picture
    with a row to itself is at least 240 px wide on a 320 px phone, a footer copy is 56 px."""
    card, _ = prep({"before": {"image": uri(png(w, h)), "badge": "Ac"}, "footer": {"image": "before", "text": "x"}})
    foot = re.search(r'<div class="pc-foot">(.*?)</div>', card.inner).group(1)
    assert ("pc-badge" in card.inner.replace(foot, "")) == main and ("pc-mini-badge" in foot) == mini and card.problems == []


# ---------------------------------------------------------------- what is left out

def test_a_card_with_no_usable_picture_is_left_out_with_one_alert():
    for cfg in ({}, {"title": "t"}, {"title": "t", "arrow": {"title": "a"}, "footer": {"text": "x"}}, {"footer": {"image": "before", "text": "x"}},
                {"before": {"image": "missing.png"}}, {"before": {"caption": "no image"}}):
        card, _ = prep(cfg)
        assert not card.ok and card.inner == "" and card.column() == "" and card.css(True) == "" and card.css(False) == "", cfg
        assert any("no usable picture" in p for p in card.problems), (cfg, card.problems)


def test_a_title_only_footer_only_or_arrow_only_card_is_not_a_card_without_a_picture():
    assert not prep({"footer": {"text": "x"}})[0].ok
    card, _ = prep({"footer": {"image": TINY, "text": "Quiz average"}})
    assert card.ok and "pc-foot" in card.inner and "<figure" not in card.inner and "pc-row" not in card.inner         # an own footer picture is a picture


def test_a_footer_that_copies_a_picture_the_card_does_not_have_keeps_only_its_text():
    card, _ = prep({"after": {"image": AFTER}, "footer": {"image": "before", "text": "Words"}})
    assert card.ok and '<div class="pc-foot"><span class="pc-foot-text">Words</span></div>' in card.inner
    card, _ = prep({"before": {"image": BEFORE}, "footer": {"image": "after"}})
    assert card.ok and "pc-foot" not in card.inner                      # nothing to show: no picture, no text


def test_a_footer_copy_costs_no_second_picture_in_the_config_but_one_more_copy_in_the_page(tmp_path):
    card, _ = prep({"before": {"image": BEFORE, "badge": "A1"}, "footer": {"image": "before", "text": "x"}})
    assert card.inner.count(BEFORE) == 2 and card.chars == 2 * len(BEFORE)
    assert 'pc-mini-badge pc-tr" aria-hidden="true">A1</span>' in card.inner                      # the badge of the picture it copies
    other, _ = prep({"before": {"image": BEFORE, "badge": "A1"}, "footer": {"image": "before", "badge": "Z", "text": "x"}})
    assert 'aria-hidden="true">Z</span>' in other.inner and "pc-mini-badge pc-tr\" aria-hidden=\"true\">A1" not in other.inner
    named, _ = prep({"before": {"image": BEFORE}, "footer": {"image": "./before", "text": "x"}}, base=tmp_path)
    assert named.problems and 'pc-foot-text' in named.inner                                        # "./before" is a file name, not the picture


def test_each_unusable_picture_is_dropped_on_its_own_and_the_card_goes_on_with_the_rest():
    card, _ = prep({"before": {"image": "missing.png", "caption": "gone"}, "after": {"image": AFTER, "caption": "kept"}})
    assert card.ok and "kept" in card.inner and "gone" not in card.inner and 'pc-solo' in card.inner
    assert len(card.problems) == 1 and "the before picture" in card.problems[0]


CODES = {"missing": ("missing.png", "not found"), "outside": ("../x.png", "leaves the folder"), "url": ("https://x/y.png", "web addresses"),
         "type": (uri(b"hello"), "not a PNG"), "mime": (uri(png(), "image/jpeg"), "type written"), "base64": ("data:image/png;base64,@@", "not valid base64"),
         "big": (uri(png(20, 20).ljust(61_000, b"\0")), "bigger than 60 KB"), "pixels": (uri(__import__("pics").png_header(5000, 10)), "4096 pixels"),
         "broken": (uri(png()[:12]), "could not be read")}


@pytest.mark.parametrize("code", CODES)
def test_every_picture_error_has_its_own_sentence_and_names_no_value(code):
    ref, phrase = CODES[code]
    card, _ = prep({"before": {"image": ref, "caption": "Zq9-secret"}, "after": {"image": AFTER}})
    assert len(card.problems) == 1 and phrase in card.problems[0] and "Zq9-secret" not in card.problems[0]
    assert ref not in card.problems[0] and card.ok


def test_a_corner_or_size_that_is_not_a_word_the_page_knows_is_the_standard_one_with_one_alert():
    card, _ = prep({"before": {"image": BEFORE, "corner": "middle", "size": "huge", "badge": "A"}})
    assert card.ok and len(card.problems) == 2 and all("not one the page knows" in p for p in card.problems)
    assert "pc-tr" in card.inner and "--cap:150px" in card.inner
    assert "corner" in card.problems[0] and "size" in card.problems[1] and "middle" not in " ".join(card.problems)
    ok, _ = prep({"before": {"image": BEFORE, "corner": "Bottom-Right", "size": "LARGE", "badge": "A"}})
    assert "pc-br" in ok.inner and "--cap:200px" in ok.inner and ok.problems == []


@pytest.mark.parametrize("corner", ["top-left", "top-right", "bottom-left", "bottom-right"])
def test_the_four_corners(corner):
    cls = {"top-left": "pc-tl", "top-right": "pc-tr", "bottom-left": "pc-bl", "bottom-right": "pc-br"}[corner]
    assert f'class="pc-badge {cls}"' in prep({"before": {"image": BEFORE, "corner": corner, "badge": "A"}})[0].inner


def test_the_limits_cut_with_an_ellipsis_and_the_badge_is_six_characters():
    long = "x" * 500
    h = prep({"title": long, "before": {"image": BEFORE, "caption": long, "badge": "ABCDEFGH"}, "after": {"image": AFTER},
              "arrow": {"title": long, "note": long}, "footer": {"text": long}})[0].inner
    assert f'>{"x" * 79}…</div>' in h and f'>{"x" * 119}…</figcaption>' in h and f'>{"x" * 59}…</div><div class="pc-arrow-line"' in h
    assert f'>{"x" * 159}…</div></div>' in h and f'>{"x" * 159}…</span>' in h and ">ABCDEF</span>" in h and "ABCDEFG<" not in h


def test_an_unknown_key_is_ignored_and_never_printed_and_a_close_word_of_ours_is_the_hint():
    card, _ = prep({"before": {"image": BEFORE, "weird key <b>": 1, "captions": "x"}, "mystery": 2, "themess": ["honey"]})
    said = " ".join(card.problems)
    assert card.ok and len(card.problems) == 2 and "weird" not in said and "mystery" not in said and "<b>" not in said and "themess" not in said
    assert said.count("one setting is not used by the page, so it was ignored") == 2      # one alert for a table, whatever the number of keys
    assert 'did you mean "themes"?' in card.problems[0] + card.problems[1] and 'did you mean "caption"?' in card.problems[0] + card.problems[1]
    assert not any("did you mean" in p for p in prep({"before": {"image": BEFORE}, "mystery": 2})[0].problems)
    assert "（是不是想写“caption”？）" in " ".join(prep({"before": {"image": BEFORE, "captions": "x"}}, "zh")[0].problems)


# ---------------------------------------------------------------- the texts

@pytest.mark.parametrize("value, lang, want", [
    ("Plain", "en", "Plain"), ("Plain", "zh", "Plain"), ("中文", "zh", "中文"), ("中文", "en", ""), ("全角，text", "en", ""),
    ({"zh": "中", "en": "En"}, "zh", "中"), ({"zh": "中", "en": "En"}, "en", "En"), ({"en": "En"}, "zh", "En"), ({"zh": "中"}, "en", ""),
    ({"zh": "中", "en": "En，x"}, "en", ""), ({"en": ""}, "zh", ""), ("  ", "en", ""), (5, "en", ""), (None, "en", ""), ({"zh": 5, "en": "En"}, "zh", "En"), ([], "en", "")])
def test_the_text_rule(value, lang, want):
    assert themes.pick(value, lang) == want


def test_the_english_page_drops_a_chinese_text_and_counts_it_once():
    card, _ = prep({"title": "学习计划", "before": {"image": BEFORE, "caption": {"zh": "第一周"}}, "after": {"image": AFTER, "caption": {"zh": "二", "en": "Two"}}}, "en")
    assert not CJK.search(everything(card.inner)) and "Two" in card.inner and "pc-title" not in card.inner
    assert [p for p in card.problems if "left out" in p and "2 text" in p]


def test_hostile_text_is_text_only_in_every_field():
    for name in (HOSTILE, "{{DATA}}", "</script><script>alert(1)</script>", '" onmouseover="alert(1)', "a & b < c"):
        h = prep({"title": name, "before": {"image": BEFORE, "caption": name, "badge": name}, "after": {"image": AFTER, "caption": name},
                  "arrow": {"title": name, "note": name}, "footer": {"text": name}})[0].inner
        tags = live_tags(h)
        assert not [a for _, a in tags if any(k.startswith("on") for k in a)], name
        assert not [a for t, a in tags if t == "img" and a.get("src") == "x"] and "<script" not in h
        assert [t for t, _ in tags if t not in ("div", "figure", "img", "span", "figcaption", "svg", "path")] == [], name


# ---------------------------------------------------------------- restricting the card to some themes

# ---------------------------------------------------------------- never a failed build, never a value in an alert

ODD = [False, True, 0, 5, -1, 1.5, "", " ", "x", [], [1], {}, {"a": 1}, "‮#fff", "x" * 5000, "</style><script>", None.__class__.__name__]


def at_every_key():
    base = {"title": "t", "themes": ["honey"], "before": {"image": BEFORE, "caption": "c", "badge": "A", "corner": "top-left", "size": "small"},
            "arrow": {"title": "a", "note": "n"}, "after": {"image": AFTER, "caption": "c"}, "footer": {"image": "before", "text": "f", "badge": "B"}}
    for odd in ODD:
        for key in base:
            yield {**base, key: odd}
        for key in ("before", "after", "arrow", "footer"):
            for sub in base[key]:
                yield {**base, key: {**base[key], sub: odd}}
    yield "a string"
    yield ["a", "list"]
    yield 5
    yield {"unknown": 1}


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_no_setting_at_any_position_raises_and_the_card_is_a_card_or_nothing(lang):
    seen = 0
    for cfg in at_every_key():
        card, look = prep(cfg, lang)
        assert isinstance(card, picture_card.Card) and all(isinstance(p, str) and p for p in card.problems)
        assert card.inner == "" or card.inner.startswith('<div class="card pcard"')
        css = card.css(True)
        assert css.count("{") == css.count("}") and "</style" not in css
        seen += 1
    assert seen > 250


def test_a_failure_nobody_foresaw_is_no_card_and_one_alert(monkeypatch, capsys):
    monkeypatch.setattr(picture_card, "arrow_html", lambda *a: 1 / 0)
    card, _ = prep(FULL)
    assert not card.ok and len(card.problems) == 1 and "could not be used" in card.problems[0]
    out = capsys.readouterr().out
    assert "ZeroDivisionError" in out and "Study" not in out


def test_nothing_the_config_says_reaches_an_alert_or_the_log(build, capsys):
    secret = "Zq9-private"
    card = {"title": secret, "mystery": 1, "themes": [secret], "before": {"image": f"{secret}.png", "caption": secret, "badge": secret, "corner": secret, "size": secret},
            "after": {"image": uri(png(), "image/jpeg"), "caption": secret}, "footer": {"image": f"{secret}.png", "text": secret}}
    for lang in ("zh", "en"):
        page = build(NOW, config=conf(card), lang=lang)
        out = capsys.readouterr()
        assert page.warnings and not any(secret in w for w in page.warnings), page.warnings
        assert secret not in out.out and secret not in out.err
        assert secret not in re.sub(r'<script type="application/json".*?</script>', "", page.html, flags=re.S)
    assert "picture card: left out" in out.out


def test_the_build_log_says_counts_only(build, capsys):
    build(NOW, config=conf(FULL), lang="en")
    assert "· picture card: shown" in capsys.readouterr().out
    build(NOW, lang="en")
    assert "· picture card: not configured" in capsys.readouterr().out
    build(NOW, config=conf(FULL, features="picture_card = false"), lang="en")
    assert "· picture card: off" in capsys.readouterr().out


def test_the_picture_alerts_come_after_the_theme_alerts_and_every_other_alert(build):
    page = build(NOW, token=False, config=conf({"before": {"image": "missing.png"}, "after": {"image": AFTER}}, extra="\n[theme]\nmystery = 1\n"), lang="en")
    assert "CANVAS_TOKEN" in page.warnings[0]
    assert len(page.warnings) == 3 and page.warnings[1].startswith("[theme]: one setting is not used") and "mystery" not in page.warnings[1] and "the before picture" in page.warnings[2]


def test_a_relative_path_is_read_from_the_folder_of_the_config(build, tmp_path):
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "b.png").write_bytes(png(40, 60))
    page = build(NOW, config=conf({"before": {"image": "pics/b.png", "caption": "Week 1"}}), lang="en")
    assert page.warnings == [] and uri(png(40, 60)) in page.html and "pics/b.png" not in page.html


def test_the_english_page_has_no_chinese_anywhere_with_texts_for_the_chinese_page_only(build):
    cfg = {"title": {"zh": "学习计划"}, "before": {"image": BEFORE, "caption": {"zh": "第一周"}, "badge": "甲"}, "after": {"image": AFTER, "caption": "第十周"},
           "arrow": {"title": "练习", "note": {"zh": "每天"}}, "footer": {"image": "before", "text": "平均分"}}
    page = build(NOW, config=conf(cfg), lang="en")
    assert not CJK.search(everything(page.html)), CJK.findall(everything(page.html))[:5]
    assert 'id="pcard"' in page.html and any("left out" in w and "text" in w for w in page.warnings)
    zh = build(NOW, config=conf(cfg), lang="zh")
    assert "学习计划" in zh.html and "第十周" in zh.html


# ---------------------------------------------------------------- the 2^8 ways to leave things out

PARTS = ["title", "before", "arrow", "after", "footer", "badge", "caption", "themes"]


@pytest.mark.parametrize("mask", range(1 << len(PARTS)))
def test_every_combination_of_present_and_missing_fields_follows_the_rules(mask):
    on = {p for i, p in enumerate(PARTS) if mask >> i & 1}
    cfg = {}
    if "title" in on:
        cfg["title"] = "T"
    for key, other in (("before", BEFORE), ("after", AFTER)):
        if key in on:
            cfg[key] = {"image": other, **({"caption": "C" + key} if "caption" in on else {}), **({"badge": "B"} if "badge" in on else {})}
    if "arrow" in on:
        cfg["arrow"] = {"title": "AT", "note": "AN"}
    if "footer" in on:
        cfg["footer"] = {"image": "before", "text": "FT"}
    if "themes" in on:
        cfg["themes"] = ["honey"]
    card, _ = prep(cfg)
    h = card.inner
    pictures_ = [k for k in ("before", "after") if k in on]
    if not pictures_:
        assert not card.ok and card.problems and "no usable picture" in card.problems[-1] if cfg else not card.ok
        return
    assert card.ok and h.count("<figure") == len(pictures_) and ("pc-title" in h) == ("title" in on)
    assert ("pc-arrow" in h) == ("arrow" in on and len(pictures_) == 2) or ("pc-arrow" in h and len(pictures_) == 2)      # an arrow needs two pictures
    assert ("pc-solo" in h) == (len(pictures_) == 1) and ("pc-cap" in h) == ("caption" in on) and h.count("pc-badge ") == (len(pictures_) if "badge" in on else 0) + (
        1 if "footer" in on and "before" in pictures_ and "badge" in on else 0)
    assert ("pc-foot" in h) == ("footer" in on)                       # its text is shown whether or not the picture it copies is there
    assert (card.allowed == ["honey"]) == ("themes" in on) and ('role="group"' in h) == ("title" in on)
    assert card.problems == [] and not re.search(r"<h[1-6]", h)


def test_a_card_with_nothing_but_a_page_budget_over_120_kb_warns_with_a_number_and_drops_nothing():
    big = uri(png(200, 200, (10, 200, 90)).ljust(40_000, b"\0"))
    card, _ = prep({"before": {"image": big}, "after": {"image": big}, "footer": {"image": "before", "text": "x"}})
    assert card.ok and card.inner.count(big) == 3 and card.chars > pictures.PAGE_BUDGET
    assert len(card.problems) == 1 and re.search(r"about \d+ KB to every page", card.problems[0]) and "data:" not in card.problems[0]
    small, _ = prep({"before": {"image": BEFORE}})
    assert small.problems == []


# ---------------------------------------------------------------- the example config

def uncommented_example() -> str:
    """The example config with the theme and picture-card blocks switched on: a comment that looks like `key = value` or `[table]` is TOML again."""
    from purrfessor import cli
    text = cli.EXAMPLE.read_text(encoding="utf-8")
    head, tail = text.split("# Themes. A row", 1)
    tail = "# Themes. A row" + tail
    live = [re.sub(r"^# ", "", line) if re.match(r"# (\[|[a-z_]+ = )", line) else line for line in tail.splitlines()]
    return re.sub(r"^# (picture_card = true)", r"\1", head, flags=re.M) + "\n".join(live) + "\n"


def test_the_commented_blocks_of_the_example_config_are_valid_when_switched_on_and_build_a_page(build, tmp_path):
    import tomllib
    text = uncommented_example()
    data = tomllib.loads(text)
    assert [c["id"] for c in data["theme"]["custom"]] == ["mine", "cream"] and data["picture_card"]["before"]["badge"] == "A1"
    assert data["features"]["picture_card"] is True and data["picture_card"]["arrow"]["note"]["zh"] == "每天两小时\n坚持"
    (tmp_path / "pictures").mkdir()
    (tmp_path / "pictures" / "before.png").write_bytes(png(100, 150))
    (tmp_path / "pictures" / "after.png").write_bytes(png(100, 150, (200, 120, 80)))
    (tmp_path / "logo.png").write_bytes(png(40, 40))
    for lang in ("zh", "en"):
        page = build(NOW, config=text.replace('name = "Alex"', 'name = "Tester"').replace('language = "zh"', f'language = "{lang}"'), lang=lang)
        theme_alerts = [w for w in page.warnings if "Theme" in w or "主题" in w or "对比图" in w or "Picture card" in w]
        assert theme_alerts == [], theme_alerts
        assert 'id="pcard"' in page.html and 'value="mine"' in page.html and 'value="cream"' in page.html and 'data-for="cream"' in page.html
        assert uri(png(100, 150)) in page.html
        if lang == "en":
            assert not CJK.search(everything(page.html))


def test_the_example_says_in_one_sentence_that_only_pictures_you_may_use_belong_in_it():
    from purrfessor import cli
    text = cli.EXAMPLE.read_text(encoding="utf-8")
    assert "Only use pictures you have the right to use: this\n# repository and your page may be public." in text and "只使用你有权使用的图片：仓库和页面都可能是公开的。" in text
    assert re.search(r"^# picture_card = true", text, re.M) and not re.search(r"^picture_card", text, re.M)
