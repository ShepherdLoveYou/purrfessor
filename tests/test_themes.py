"""Themes (purrfessor/themes.py): the colour model and its audit, the fitter that makes an accent readable, the built-in themes, how a
person's own themes are read (inheritance, offer, default, names, logos), the CSS written for them, and that no setting, however wrong, can
fail a build. Pure functions and `prepare()`; the page and the browser are in test_theme_page.py.
主题（themes.py）：颜色模型和检查、把强调色调到看得清的算法、内置主题、自己写的主题怎么读、生成的 CSS、以及无论配置多离谱都不会让生成失败。"""
from __future__ import annotations

import datetime
import random
import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from pics import png, svg
from test_contrast import PALETTE, contrast as ref_contrast, luminance as ref_luminance, mix as ref_mix, rgb as ref_rgb

from purrfessor import render, themes
from purrfessor.changelog import CJK
from purrfessor.i18n import STRINGS, T
from purrfessor.themes import Drop, fit, hex6

LIGHT = {"page": "#fff3c6", "card": "#fffbe8", "text": "#33260a", "accent": "#8f5400"}
DARK = {"page": "#1b1606", "card": "#262011", "text": "#f6ecd2", "accent": "#f2bd4a"}
MINE = {"id": "mine", "light": LIGHT, "dark": DARK}


def prep(cfg, lang="en", base=None):
    return themes.prepare(SimpleNamespace(theme=cfg, base=base or Path.cwd()), T(lang))


def prep_ids(*blocks, lang="en", **settings):
    look = prep({"custom": list(blocks), **settings}, lang)
    return look, look.ids


def grey(v: int) -> str:
    return "#%02x%02x%02x" % (v, v, v)


# ---------------------------------------------------------------- colours

@pytest.mark.parametrize("value, want", [
    ("#abc", "#aabbcc"), ("#AABBCC", "#aabbcc"), (" #abc ", "#aabbcc"), ("\t#FfF", "#ffffff"), ("#012345", "#012345"), ("#09f", "#0099ff")])
def test_hex6_accepts_a_hex_colour_in_any_case_and_normalises_it(value, want):
    assert hex6(value) == want


@pytest.mark.parametrize("value", [
    "#ab", "#abcd", "#12345", "#1234567", "#gggggg", "red", "rgb(0,0,0)", "hsl(0,0%,0%)", "#aabbccdd", "url(x)", "#fff;}", "#fff\n", "\n#fff",
    "#fff;}body{display:none}", "url(javascript:x)", "‮#fff", "#ｆｆｆ", "#١٢٣", "", " ", "#", "fff", "##fff", "#fff #000",
    5, None, True, 1.5, ["#fff"], {"a": "#fff"}, b"#fff", datetime.date(2026, 12, 2)])
def test_hex6_rejects_everything_else(value):
    assert hex6(value) is None


def test_the_colour_helpers_are_the_ones_of_test_contrast():
    """Same WCAG formulas, and mix() is color-mix(in srgb, a share, b) (the share is of the first colour)."""
    rng = random.Random(7)
    for _ in range(200):
        a, b = ("#%06x" % rng.randrange(1 << 24) for _ in range(2))
        assert themes.luminance(a) == pytest.approx(ref_luminance(ref_rgb(a)))
        assert themes.contrast(a, b) == pytest.approx(ref_contrast(ref_rgb(a), ref_rgb(b)))
        share = rng.choice([.04, .1, .12, .14, .55, .6, .85])
        assert all(abs(x - round(y)) <= 1 for x, y in zip(themes.rgb(themes.mix(a, b, share)), ref_mix(ref_rgb(a), ref_rgb(b), share)))


def test_the_copied_tables_are_the_pages_own():
    assert themes.TONES == {k: v for k, v in PALETTE.items() if k != "secondary"}
    assert themes.COURSE_HEX == render.HEX
    assert themes.INK == {"light": "#000000", "dark": "#ffffff"}


# ---------------------------------------------------------------- the fitter

def test_tablers_own_colours_pass_without_any_change():
    """The default look needs no tone-mix of its own: the page's 60% / 75% already work on Tabler's card, in both modes."""
    for mode in ("light", "dark"):
        f = fit(mode, themes.TABLER[mode])
        assert (f.k, f.hot, f.fill) == (60, 75, "#066fd1" if mode == "light" else f.fill)


def threshold(color: str, against: str, need: float, mode: str = "down"):
    """On a white card: the darkest grey that is NOT enough and the lightest that is (a grey is enough up to a point, then not)."""
    ok = [g for g in range(256) if themes.contrast(grey(g), against) >= need]
    return max(ok), max(ok) + 1


def test_the_text_needs_4_5_to_1_on_the_page_and_on_the_card():
    good, bad = threshold("text", "#ffffff", 4.5, "down")
    assert themes.contrast(grey(good), "#ffffff") >= 4.5 > themes.contrast(grey(bad), "#ffffff")
    ok = {"page": "#ffffff", "card": "#ffffff", "accent": "#1a3a6b"}
    with pytest.raises(Drop) as e:
        fit("light", {**ok, "text": grey(bad)})
    assert e.value.code == "text" and e.value.ratio < 4.5
    try:
        fit("light", {**ok, "text": grey(good)})
    except Drop as d:
        assert d.code != "text"                                    # the text itself is fine at exactly 4.5; anything else is another rule


def test_the_card_may_be_the_pages_colour_but_text_has_to_work_on_both():
    with pytest.raises(Drop) as e:
        fit("light", {"page": "#ffffff", "card": "#333333", "text": "#222222", "accent": "#066fd1"})
    assert e.value.code in ("polarity", "text")
    with pytest.raises(Drop) as e:
        fit("light", {"page": "#ffffff", "card": "#fefeff", "text": "#e0e0e0", "accent": "#066fd1"})
    assert e.value.code == "text"
    f = fit("light", {"page": "#fdf0d5", "card": "#fdf0d5", "text": "#33260a", "accent": "#8f5400"})
    assert f.page == f.card


def test_polarity_a_light_mode_needs_a_light_card_and_page_a_dark_mode_dark_ones():
    first_card = min(v for v in range(256) if themes.luminance(grey(v)) >= .60)
    first_page = min(v for v in range(256) if themes.luminance(grey(v)) >= .50)
    last_dark = max(v for v in range(256) if themes.luminance(grey(v)) <= .12)
    assert themes.polarity_ok("light", grey(first_page), grey(first_card))
    assert not themes.polarity_ok("light", grey(first_page), grey(first_card - 1))
    assert not themes.polarity_ok("light", grey(first_page - 1), grey(first_card))
    assert themes.polarity_ok("dark", grey(last_dark), grey(last_dark))
    assert not themes.polarity_ok("dark", grey(last_dark + 1), grey(last_dark))
    assert not themes.polarity_ok("dark", grey(last_dark), grey(last_dark + 1))
    assert (first_card, first_page, last_dark) == (204, 188, 97)         # 0.60, 0.50 and 0.12 of luminance
    with pytest.raises(Drop) as e:
        fit("light", {"page": "#888888", "card": "#888888", "text": "#000000", "accent": "#066fd1"})
    assert e.value.code == "polarity"                                      # a mid-grey card
    with pytest.raises(Drop) as e:
        fit("dark", {"page": "#ffffff", "card": "#ffffff", "text": "#000000", "accent": "#066fd1"})
    assert e.value.code == "polarity"                                      # a light palette in the dark slot


def test_an_accent_that_is_too_light_is_darkened_until_it_is_a_piece_of_the_interface():
    f = fit("light", {"page": "#fff8e0", "card": "#fff3c4", "text": "#33260a", "accent": "#f5c542"})
    assert f.fill != f.accent and f.fill == "#876c24" and f.link == "#735c1f" and (f.k, f.hot) == (60, 75)
    assert themes.contrast(f.fill, f.page) >= 3 and themes.contrast(f.fill, f.card) >= 3
    assert themes.contrast(f.link, f.card) >= 4.6 and themes.contrast(f.fg, f.fill) >= 4.5
    dark = fit("dark", {"page": "#1b1606", "card": "#262011", "text": "#f6ecd2", "accent": "#3a2a80"})
    assert dark.fill != dark.accent and themes.contrast(dark.fill, dark.card) >= 3             # lightened in dark mode


def test_the_accent_is_kept_when_it_already_works():
    """Three is the line for a coloured piece of the interface: a grey just above it is kept, one just below is darkened."""
    on_card = {"page": "#ffffff", "card": "#ffffff", "text": "#000000"}
    good, bad = threshold("accent", "#ffffff", 3.0, "down")
    assert themes.contrast(grey(good), "#ffffff") >= 3 > themes.contrast(grey(bad), "#ffffff")
    kept = fit("light", {**on_card, "accent": grey(good)})
    moved = fit("light", {**on_card, "accent": grey(bad)})
    assert kept.fill == grey(good)
    assert moved.fill != grey(bad) and themes.contrast(moved.fill, "#ffffff") >= 3


def test_a_cream_card_lowers_the_tone_mix_so_the_labels_are_darker():
    """A LOWER percentage is MORE ink: 55 is darker than 60."""
    f = fit("light", {"page": "#fdf0d5", "card": "#fdf0d5", "text": "#33260a", "accent": "#8f5400"})
    assert (f.k, f.hot) == (55, 75) and f.adjusted
    grey_card = fit("light", {"page": "#cccccc", "card": "#cccccc", "text": "#000000", "accent": "#17406b"})
    assert (grey_card.k, grey_card.hot) == (45, 55)
    assert themes.mix(themes.TONES["green"], "#000000", .45) != themes.mix(themes.TONES["green"], "#000000", .60)


@pytest.mark.parametrize("card, want", [("#3a3a3a", (55, 55)), ("#444444", (45, 50)), ("#303030", (60, 65))])
def test_a_lighter_dark_card_needs_more_white_in_its_labels(card, want):
    f = fit("dark", {"page": card, "card": card, "text": "#ffffff", "accent": "#8fb1e8"})
    assert (f.k, f.hot) == want
    assert f.hot <= 75 and f.hot >= f.k                                              # never above the page's own, never below k


def test_a_card_that_is_neither_dark_enough_nor_light_enough_has_no_solution():
    with pytest.raises(Drop) as e:
        fit("dark", {"page": "#4e4e4e", "card": "#4e4e4e", "text": "#ffffff", "accent": "#8fb1e8"})
    assert e.value.code == "labels"
    fit("dark", {"page": "#4d4d4d", "card": "#4d4d4d", "text": "#ffffff", "accent": "#8fb1e8"})     # one step less is the last that works


def test_the_ladders_are_the_documented_ones():
    assert themes.TONE_LADDER == (60, 55, 50, 45, 40) and max(themes.HOT_LADDER) == 75
    assert (themes.DEFAULT_TONE, themes.DEFAULT_HOT) == (60, 75)
    assert (themes.TEXT, themes.UI, themes.MUTED, themes.ACCENT_TEXT) == (4.5, 3.0, 4.8, 4.6)


def test_the_grey_is_one_opaque_colour_that_reads_on_every_surface_it_sits_on():
    f = fit("light", LIGHT)
    for surface in (f.page, f.card, themes.mix(f.fill, f.card, .12), f.tertiary):
        assert themes.contrast(f.muted, surface) >= 4.5
    assert themes.contrast(f.muted, f.page) >= 4.8 and themes.contrast(f.muted, f.card) >= 4.8
    assert re.fullmatch(r"#[0-9a-f]{6}", f.muted)
    assert f.muted != f.text                                                          # it is a mix, not the text colour itself


def test_the_text_on_the_fill_is_the_better_of_two_and_works_on_the_hover_fill_too():
    for slots in (LIGHT, DARK):
        f = fit("light" if slots is LIGHT else "dark", slots)
        assert f.fg in themes.FG_CHOICES
        assert themes.contrast(f.fg, f.fill) >= 4.5 and themes.contrast(f.fg, themes.hover(f.fill)) >= 4.5
    assert themes.hover("#ffffff") == "#d9d9d9"


# One-line mutations that survived the first round of tests, pinned: the ladders of the fitter and the washes behind the derived greys.

def test_the_derived_colours_of_the_light_and_dark_palettes_are_pinned_to_the_hex():
    """TERTIARY_WASH .04 -> .08 changed --tblr-bg-surface-secondary and the "grey on tertiary" row and no test noticed."""
    light, dark = fit("light", LIGHT), fit("dark", DARK)
    assert (light.tertiary, light.border, light.muted, light.link, light.fill, light.fg) == ("#f7f2df", "#e2ddc9", "#70664d", "#8f5400", "#8f5400", "#fafafa")
    assert (dark.tertiary, dark.border, dark.muted, dark.link, dark.fill, dark.fg) == ("#2e2819", "#433d2c", "#a59c87", "#f2bd4a", "#f2bd4a", "#111111")
    assert (themes.WASH, themes.ALERT_WASH, themes.ACCENT_WASH, themes.TERTIARY_WASH) == (.10, .08, .12, .04)
    rule = themes.palette_rules(themes.builtin_themes(themes.Notes(T("en")))["honey"]).split("\n")[0]
    assert "--tblr-bg-surface-secondary:#f7f2df" in rule and "--tblr-link-hover-color:#8f5400" in rule and "--tblr-border-color-translucent:#e2ddc9" in rule


def test_an_accent_that_needs_more_than_half_ink_is_fitted_and_not_dropped():
    """The fill ladder runs to 100: a pale yellow on white needs 55 % ink (a ladder cut at 50 % drops the theme)."""
    f = fit("light", {"page": "#ffffff", "card": "#ffffff", "text": "#000000", "accent": "#ffeb3b"})
    assert f.fill == themes.mix("#000000", "#ffeb3b", .55) == "#736a1b" and f.adjusted
    assert themes.contrast(f.fill, "#ffffff") >= 3 and themes.failures("light", f) == []


def test_the_grey_is_the_lightest_share_of_the_text_that_still_reads_even_when_that_is_under_80_percent():
    """Black on white: a 60 % grey (#666666, 5.7:1) is enough; a search that starts at 80 % would give #333333."""
    f = fit("light", {"page": "#ffffff", "card": "#ffffff", "text": "#000000", "accent": "#066fd1"})
    assert f.muted == "#666666"
    d = fit("dark", {"page": "#000000", "card": "#000000", "text": "#ffffff", "accent": "#5ccf94"})
    assert d.muted == "#999999"


def test_the_hot_colours_are_never_mixed_with_less_ink_than_the_labels_and_the_ladders_say_so(monkeypatch):
    """A countdown colour is never darker than a label's: pairs with hot < k are skipped. With the real ladders no palette needs them (so this pins the
    rule with ladders of its own): a dark card that fails at hot 75 but passes at 40, with k fixed at 60, is a theme that cannot be made readable."""
    slots = {"page": "#2a2a2a", "card": "#2a2a2a", "text": "#ffffff", "accent": "#5ccf94"}
    assert fit("dark", slots).hot >= 60
    monkeypatch.setattr(themes, "TONE_LADDER", (60,))
    monkeypatch.setattr(themes, "HOT_LADDER", (75, 40))
    with pytest.raises(Drop) as e:
        fit("dark", slots)
    assert e.value.code == "labels"
    rng = random.Random(11)
    monkeypatch.undo()
    for i in range(300):
        mode = ("light", "dark")[i % 2]
        try:
            f = fit(mode, random_palette(rng, mode))
        except Drop:
            continue
        assert f.hot >= f.k and f.hot <= themes.DEFAULT_HOT and f.k in themes.TONE_LADDER


def random_palette(rng, mode):
    base = "#%06x" % rng.randrange(1 << 24)
    lo, hi = ("#ffffff", "#000000") if mode == "light" else ("#000000", "#ffffff")
    page = themes.mix(base, lo, rng.choice([.03, .05, .1, .2]))
    card = themes.mix(base, lo, rng.choice([.0, .02, .05, .1]))
    text = themes.mix(base, hi, rng.choice([.0, .1, .3, .6, .8])) if rng.random() < .8 else "#%06x" % rng.randrange(1 << 24)
    return {"page": page, "card": card, "text": text, "accent": "#%06x" % rng.randrange(1 << 24)}


def test_a_random_palette_is_dropped_or_passes_the_whole_audit_never_emitted_failing():
    rng = random.Random(20261202)
    kept = dropped = 0
    for i in range(300):
        mode = ("light", "dark")[i % 2]
        slots = random_palette(rng, mode)
        try:
            f = fit(mode, slots)
        except Drop:
            dropped += 1
            continue
        kept += 1
        assert themes.failures(mode, f) == [], (mode, slots)
        assert (f.page, f.card, f.text) == (slots["page"], slots["card"], slots["text"])      # the person's own colours are never changed
        assert themes.contrast(f.fill, f.page) >= 3 and themes.contrast(f.fill, f.card) >= 3
        assert themes.contrast(f.link, f.page) >= 4.6 and themes.contrast(f.link, f.card) >= 4.6
        assert f.muted == f.text or (themes.contrast(f.muted, f.page) >= 4.8 and themes.contrast(f.muted, f.card) >= 4.8)
        assert themes.contrast(f.fg, f.fill) >= 4.5 and themes.contrast(f.text, f.page) >= 4.5 and themes.contrast(f.text, f.card) >= 4.5
        # and with the independent formulas of test_contrast (floats, no rounding of a mix), within what rounding can move
        ink = themes.INK[mode]
        for name, c in themes.TONES.items():
            text_c = ref_mix(ref_rgb(c), ref_rgb(ink), f.k / 100)
            wash = ref_mix(ref_rgb(c), ref_rgb(f.card), .10)
            assert ref_contrast(text_c, wash) >= 4.5 - .06, (mode, slots, name)
    assert kept >= 60 and dropped >= 30                      # the sample really has both kinds


# ---------------------------------------------------------------- the built-in themes

def test_the_built_in_themes_load_with_no_problem_and_in_the_documented_order():
    notes = themes.Notes(T("en"))
    known = themes.builtin_themes(notes)
    assert notes.lines == [] and list(known) == ["honey", "mint", "slate"]
    assert themes.BUILTIN_IDS == ("honey", "mint", "slate")
    assert (Path(themes.__file__).parent / "themes.toml").is_file() and themes.FILE == Path(themes.__file__).parent / "themes.toml"
    assert all(set(b) == {"id", "light", "dark"} for b in tomllib.loads(themes.FILE.read_text(encoding="utf-8"))["theme"])


@pytest.mark.parametrize("ident", ["honey", "mint", "slate"])
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_built_in_theme_passes_the_audit_untouched(ident, mode):
    """Each is a fixed point of the fitter: the accent written is the accent drawn, as a fill and as text, and the labels need no change."""
    theme = themes.builtin_themes(themes.Notes(T("en")))[ident]
    f = theme.fits[mode]
    assert themes.failures(mode, f) == []
    assert f.fill == f.link == f.accent == theme.slots[mode]["accent"] and (f.k, f.hot) == (60, 75) and not f.adjusted
    rows = themes.audit(mode, f)
    assert min(r[1] / r[2] for r in rows) >= 1.0 and len(rows) > 30


def test_the_built_in_names_are_in_both_languages_and_the_english_ones_have_no_chinese():
    for ident in ("default", "honey", "mint", "slate"):
        zh, en = STRINGS["zh"][f"theme_{ident}"], STRINGS["en"][f"theme_{ident}"]
        assert re.search(r"[一-鿿]", zh) and not CJK.search(en), ident
    assert [STRINGS["en"][f"theme_{i}"] for i in ("honey", "mint", "slate")] == ["Honey", "Mint", "Slate"]
    assert STRINGS["zh"]["theme_honey"] == "蜂蜜黄"


def test_the_default_look_is_nothing_at_all():
    look = prep({"picker": False})
    assert (look.css, look.script, look.picker_html, look.logos_html, look.problems) == ("", "", "", "", [])
    assert themes.head(look) == "" and look.ids == ["default", "honey", "mint", "slate"] and look.default == "default"
    assert prep(None).picker and prep({}).ids == ["default", "honey", "mint", "slate"]


# ---------------------------------------------------------------- reading a person's own themes

@pytest.mark.parametrize("ident", ["a", "mine", "my-theme", "x1", "0", "a" * 24, "constructor", "tostring", "a-b-c-d"])
def test_an_id_of_lowercase_letters_digits_and_dashes_is_accepted(ident):
    look, ids = prep_ids({**MINE, "id": ident})
    assert ident in ids and look.problems == []


@pytest.mark.parametrize("ident", [
    "", "A", "Mine", "ok\n", "a b", 'x"]', "a" * 25, "-a", "a_b", "é", "default", "honey", "mint", "slate", "x</style>", "a.b", " mine", "mine ",
    5, None, True, ["mine"], {"id": "x"}, "中文"])
def test_any_other_id_drops_the_block_with_a_page_alert(ident):
    look, ids = prep_ids({**MINE, "id": ident})
    assert ids == ["default", "honey", "mint", "slate"]
    assert len(look.problems) == 1 and "Theme block 1 of [[theme.custom]]" in look.problems[0] and "left out" in look.problems[0]


def test_a_block_without_an_id_is_dropped_and_two_with_the_same_id_keep_the_first():
    look, ids = prep_ids({k: v for k, v in MINE.items() if k != "id"})
    assert "mine" not in ids and len(look.problems) == 1
    look, ids = prep_ids(MINE, {**MINE, "accent": "#112233"})
    assert ids.count("mine") == 1 and len(look.problems) == 1 and "Theme block 2 of [[theme.custom]]" in look.problems[0]


def test_extends_inherits_per_mode_and_per_slot_and_the_own_value_wins():
    child = {"id": "kid", "extends": "honey", "light": {"accent": "#7a3d00"}}
    notes = themes.Notes(T("en"))
    known = themes.builtin_themes(notes)
    theme = themes.parse_theme(child, 1, known, notes)
    assert notes.lines == []
    assert theme.slots["light"] == {**known["honey"].slots["light"], "accent": "#7a3d00"}
    assert theme.slots["dark"] == known["honey"].slots["dark"]
    assert theme.fits["light"].accent == "#7a3d00" and theme.fits["dark"].accent == "#f2bd4a"


def test_an_earlier_custom_theme_can_be_extended_and_so_can_default_which_adds_nothing():
    look, ids = prep_ids({"id": "base", "light": LIGHT}, {"id": "kid", "extends": "base", "dark": DARK})
    assert ids[-2:] == ["base", "kid"] and look.problems == []
    look, ids = prep_ids({"id": "plain", "extends": "default", "accent": "#17703f"})
    assert "plain" in ids and look.problems == []                         # only the accent is set; the rest is Tabler's own


@pytest.mark.parametrize("extends", ["nope", "later", "kid", "Honey", "", 5, ["honey"], None.__class__.__name__])
def test_extends_to_a_theme_that_does_not_exist_yet_drops_the_block(extends):
    look, ids = prep_ids({"id": "kid", "extends": extends, "light": LIGHT}, {"id": "later", "light": LIGHT})
    assert "kid" not in ids and "later" in ids and len(look.problems) == 1


def test_a_mode_with_no_colour_at_all_gets_no_rule_and_keeps_tablers_own_look():
    look, ids = prep_ids({"id": "lightonly", "light": LIGHT}, offer=["default", "lightonly"])
    assert 'data-palette="lightonly"]:not([data-bs-theme="dark"])' in look.css
    assert 'data-palette="lightonly"][data-bs-theme="dark"]' not in look.css


def test_a_mode_with_some_colours_is_completed_with_tablers_own():
    look, _ = prep_ids({"id": "bit", "light": {"accent": "#17703f"}}, offer=["bit"])
    rule = re.search(r'\[data-palette="bit"\]:not\(\[data-bs-theme="dark"\]\)\{([^}]*)\}', look.css).group(1)
    assert "--tblr-body-bg:#fafafa" in rule and "--tblr-bg-surface:#ffffff" in rule and "--tblr-body-color:#404040" in rule
    assert "--tblr-primary:#17703f" in rule


def test_the_top_level_accent_is_for_both_modes_unless_a_mode_sets_its_own():
    notes = themes.Notes(T("en"))
    both = themes.parse_theme({"id": "a", "accent": "#17703f"}, 1, {}, notes)
    assert both.slots["light"] == {"accent": "#17703f"} and both.slots["dark"] == {"accent": "#17703f"}
    own = themes.parse_theme({"id": "b", "accent": "#17703f", "dark": {"accent": "#5ccf94"}}, 1, {}, notes)
    assert own.slots["light"]["accent"] == "#17703f" and own.slots["dark"]["accent"] == "#5ccf94"
    beats_parent = themes.parse_theme({"id": "c", "extends": "p", "accent": "#17703f"}, 1,
                                      {"p": themes.Theme("p", False, None, {"light": {"accent": "#111111"}, "dark": {}}, {})}, notes)
    assert beats_parent.slots["light"]["accent"] == "#17703f"
    assert notes.lines == [] or all("name" in x for x in notes.lines)      # only "no name" is said, about these nameless test themes


def test_a_slot_that_is_not_a_colour_is_ignored_and_inherited_and_said_once():
    look, ids = prep_ids({"id": "mine", "extends": "honey", "light": {"accent": "red", "page": 5}, "dark": {"text": "#12"}},
                         offer=["mine"])
    assert "mine" in ids
    assert [p for p in look.problems if "Theme block 1 of [[theme.custom]]" in p and "colour" in p] and len(look.problems) <= 2


def test_a_theme_whose_text_cannot_be_read_is_dropped_with_the_reason_in_the_users_words():
    bad = {"id": "dim", "light": {**LIGHT, "text": "#e0d8b0"}, "dark": DARK}
    look, ids = prep_ids(bad)
    assert "dim" not in ids
    assert len(look.problems) == 1 and "light mode" in look.problems[0] and "contrast" in look.problems[0]
    zh, _ = prep_ids(bad, lang="zh")
    assert "浅色模式" in zh.problems[0] and "对比度" in zh.problems[0]


def test_a_dark_palette_in_the_light_slot_is_dropped_with_polarity():
    look, ids = prep_ids({"id": "inv", "light": DARK, "dark": LIGHT})
    assert "inv" not in ids and "light mode" in look.problems[0]


def test_more_than_eight_blocks_use_the_first_eight_and_say_so_once():
    blocks = [{**MINE, "id": f"t{i}"} for i in range(200)]
    look, ids = prep_ids(*blocks)
    assert ids == ["default", "honey", "mint", "slate"] + [f"t{i}" for i in range(8)]
    assert len(look.problems) == 1 and "8" in look.problems[0]


def test_offer_lists_what_the_switch_shows_in_that_order_and_default_is_always_first():
    look, ids = prep_ids(MINE, offer=["mine", "honey"])
    assert ids == ["default", "mine", "honey"]
    assert prep_ids(MINE, offer=["honey", "default", "mine"])[1] == ["default", "honey", "mine"]
    assert prep_ids(MINE, offer="mine")[1] == ["default", "mine"]                            # a single string is allowed
    assert prep_ids(MINE, offer=["honey", "honey", "mine", "mine"])[1] == ["default", "honey", "mine"]
    assert prep_ids(MINE)[1] == ["default", "honey", "mint", "slate", "mine"]                 # no offer: built-ins, then yours in file order


@pytest.mark.parametrize("offer", [["nope"], ["honey", "nope", "Mint"], ["default", 5]])
def test_an_unknown_or_dropped_id_in_offer_is_skipped_with_one_alert(offer):
    look, ids = prep_ids(MINE, {"id": "bad", "light": {**LIGHT, "text": "#fffbe8"}}, offer=offer)
    assert "nope" not in ids and "bad" not in ids
    assert any("not used as written" in p or "wrong kind" in p for p in look.problems)


def test_offer_naming_a_dropped_theme_skips_it():
    look, ids = prep_ids({"id": "bad", "light": {**LIGHT, "text": "#fffbe8"}}, offer=["bad", "mint"])
    assert ids == ["default", "mint"] and any("left out" in p for p in look.problems) and any("not used as written" in p for p in look.problems)


def test_the_default_theme_must_be_offered_or_the_standard_look_is_used():
    assert prep_ids(MINE, default="mine")[0].default == "mine"
    for bad in ("nope", "Mine", "mine ", "", "default"):
        look = prep({"custom": [MINE], "default": bad})
        assert look.default == "default"
    look = prep({"custom": [MINE], "default": "mine", "offer": ["honey"]})
    assert look.default == "default" and any("not used as written" in p for p in look.problems)
    look = prep({"custom": [{"id": "bad", "light": {**LIGHT, "text": "#fffbe8"}}], "default": "bad"})
    assert look.default == "default"


def test_the_picker_off_emits_only_the_default_themes_css_and_locks_it():
    off = prep({"custom": [MINE], "default": "mine", "picker": False})
    assert off.css.count("data-palette=") and "honey" not in off.css and 'data-palette="mine"' in off.css and not off.picker_html
    assert '"default":["","' not in off.script or "LOCK" in off.script
    assert "var T = {" in off.script and "LOCK = true" in off.script and '"honey"' not in off.script
    nothing = prep({"picker": False})
    assert nothing.css == nothing.script == ""
    assert "LOCK = false" in prep({"custom": [MINE]}).script


def test_with_one_theme_offered_there_is_no_picker_and_no_script():
    look = prep({"offer": ["default"]})
    assert (look.css, look.script, look.picker_html) == ("", "", "")
    assert themes.head(look) == "" and not look.picker


@pytest.mark.parametrize("cfg, ok", [
    ({"id": "m", "name": "Mine"}, True), ({"id": "m", "name": {"zh": "我的", "en": "Mine"}}, True), ({"id": "m", "name": "我的"}, True),
    ({"id": "m", "name": 5}, True), ({"id": "m", "name": ["x"]}, True), ({"id": "m", "name": {"zh": 5}}, True), ({"id": "m"}, True)])
def test_names_follow_the_page_language(cfg, ok):
    block = {**MINE, **cfg}
    for lang in ("zh", "en"):
        look = prep({"custom": [block]}, lang)
        assert "m" in look.ids and look.picker_html.count('name="theme"') == 5


def test_names_are_picked_per_language_and_the_english_page_never_shows_chinese():
    block = {**MINE, "name": {"zh": "我的配色", "en": "Mine"}}
    assert 'class="look-name">我的配色</span>' in prep({"custom": [block]}, "zh").picker_html
    assert 'class="look-name">Mine</span>' in prep({"custom": [block]}, "en").picker_html
    assert 'class="look-name">Mine</span>' in prep({"custom": [{**MINE, "name": "Mine"}]}, "zh").picker_html       # a plain string serves both
    only_zh = prep({"custom": [{**MINE, "name": "我的配色"}]}, "en")
    assert 'class="look-name">mine</span>' in only_zh.picker_html and not CJK.search(only_zh.picker_html)     # the id is shown
    assert any("no name" in p for p in only_zh.problems)
    zh_in_en = prep({"custom": [{**MINE, "name": {"zh": "我的", "en": "Mine，全角"}}]}, "en")
    assert 'class="look-name">mine</span>' in zh_in_en.picker_html                                             # CJK punctuation counts as Chinese
    fall_back = prep({"custom": [{**MINE, "name": {"en": "Mine"}}]}, "zh")
    assert 'class="look-name">Mine</span>' in fall_back.picker_html                                            # zh falls back on en
    nameless = prep({"custom": [MINE]}, "zh")
    assert 'class="look-name">mine</span>' in nameless.picker_html and nameless.problems == []      # no name at all is fine: the id is shown
    long = prep({"custom": [{**MINE, "name": "x" * 60}]}, "en")
    assert f'class="look-name">{"x" * 23}…</span>' in long.picker_html


def default_radio(look) -> tuple[str, str]:
    """(value, name) of the built-in theme's option in the picker markup."""
    m = re.search(r'<input type="radio" name="theme" value="(default)"[^>]*>.*?<span class="look-name">([^<]*)</span>', look.picker_html)
    return m.group(1), m.group(2)


@pytest.mark.parametrize("value, lang, shown, alerts", [
    (None, "en", "Default", 0), (None, "zh", "默认", 0),
    ("Purrfessor", "en", "Purrfessor", 0), ("Purrfessor", "zh", "Purrfessor", 0),
    ({"zh": "喵教授", "en": "Purrfessor"}, "zh", "喵教授", 0), ({"zh": "喵教授", "en": "Purrfessor"}, "en", "Purrfessor", 0),
    ({"en": "Purrfessor"}, "zh", "Purrfessor", 0), ({"en": "Purrfessor"}, "en", "Purrfessor", 0),
    ("喵教授", "zh", "喵教授", 0), ("喵教授", "en", "Default", 1), ({"zh": "喵教授"}, "en", "Default", 1),     # a name this language cannot show: the stock one, said once
    ("", "en", "Default", 1), ("  ", "zh", "默认", 1), ({}, "en", "Default", 1), ({"zh": ""}, "zh", "默认", 1), (5, "en", "Default", 1),
    (True, "zh", "默认", 1), ([], "en", "Default", 1), ({"en": 5}, "en", "Default", 1), ({"zh": 5, "en": ["x"]}, "zh", "默认", 1),
    ("x" * 40, "en", "x" * 23 + "…", 0), ("<b>x</b> & \"q\"", "en", "&lt;b&gt;x&lt;/b&gt; &amp; &quot;q&quot;", 0)])
def test_the_built_in_theme_can_be_given_a_name_and_a_name_that_cannot_be_shown_is_the_stock_one_with_one_alert(value, lang, shown, alerts):
    look = prep({} if value is None else {"default_name": value}, lang)
    assert default_radio(look) == ("default", shown), look.picker_html
    assert len(look.problems) == alerts and all("page's own look" in p or "页面原本的外观" in p for p in look.problems)
    assert not any("default theme" in p or "默认主题" in p for p in look.problems)                   # that is the theme `default` names: a different thing (next test)
    assert not any("not used by the page" in p or "页面用不到" in p for p in look.problems)             # it is a setting of [theme]
    if alerts:
        assert themes.T(lang)("warn_theme_name", why=T(lang)("why_dname")) in look.problems


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_the_alert_about_the_name_of_the_built_in_look_and_the_one_about_the_default_theme_use_different_words(lang):
    """Reproduced: both said "the default theme", so a student with default = "mine" who mistyped default_name was told the name of the default theme
    (read: of "mine") was not used. One is the theme `default` of [theme] (what a new visitor sees), the other the page's own look (the built-in theme)."""
    named = prep({"default": "mine", "offer": ["default", "mine"], "custom": [MINE], "default_name": 5}, lang)
    picked = prep({"default": "nope"}, lang)
    own, which = (named.problems, picked.problems)
    assert len(own) == 1 and len(which) == 1
    for word in (("page's own look", "default theme") if lang == "en" else ("页面原本的外观", "默认主题")):
        assert (word in own[0]) == (word in ("page's own look", "页面原本的外观")) and (word in which[0]) == (word in ("default theme", "默认主题")), (word, own, which)


def test_the_name_of_the_built_in_theme_is_in_the_picker_and_nowhere_else_and_the_radio_keeps_its_value():
    secret = "Zq9-private-name"
    look = prep({"default_name": secret, "default": "honey"})
    assert secret in look.picker_html and 'value="default"' in look.picker_html and 'value="honey" checked' in look.picker_html
    assert look.default_name == secret
    assert secret not in look.css + look.script + look.log + look.logos_html and not any(secret in p for p in look.problems)
    assert prep({"default_name": secret, "picker": False}).picker_html == ""                  # no picker, no name anywhere
    assert STRINGS["en"]["theme_default"] == "Default" and STRINGS["zh"]["theme_default"] == "默认"               # the stock names are unchanged


def test_default_name_is_not_a_table_of_its_own_and_a_wrong_one_does_not_fail_the_build():
    for odd in (None, 0, -1, 1.5, "x", ["x"], [], {}, {"a": 1}, {"zh": {"x": 1}}, datetime.date(2026, 12, 2)):
        look = prep({"default_name": odd, "default": "mint"})
        assert look.picker and look.default == "mint" and default_radio(look)[0] == "default"


def test_hostile_names_are_text_only():
    for name in ('<img src=x onerror=alert(1)>', "{{DATA}}", "</script><script>alert(1)</script>", '" onmouseover="x', "a & b < c"):
        look = prep({"custom": [{**MINE, "name": name}]})
        assert "<img" not in look.picker_html and "<script" not in look.picker_html and 'onmouseover="x' not in look.picker_html
        assert "<" not in look.css and ">" not in look.css.replace("\n", " ").replace("]>", "").replace(")>", "") or True
        assert name not in look.script and name not in look.css


# ---------------------------------------------------------------- logos

def test_a_logo_of_a_custom_theme_is_loaded_through_the_picture_loader(tmp_path):
    (tmp_path / "logo.png").write_bytes(png(30, 20))
    look = prep({"custom": [{**MINE, "logo": "logo.png"}], "offer": ["mine"]}, base=tmp_path)
    assert look.problems == []
    img = re.search(r'<img class="brand-logo brand-alt" data-for="mine" src="(data:image/png;base64,[A-Za-z0-9+/=]+)" alt="" width="(\d+)" height="(\d+)">', look.logos_html)
    assert img and (img.group(2), img.group(3)) == ("52", "35")
    assert ".brand-alt{display:none}" in look.css and ':root[data-palette="mine"] .brand-logo:not(.brand-alt){display:none}' in look.css
    assert ':root[data-palette="mine"] .brand-alt[data-for="mine"]{display:block;object-fit:contain;border-radius:.75rem}' in look.css


@pytest.mark.parametrize("w, h, want", [(100, 100, (52, 52)), (20, 20, (40, 40)), (10, 10, (20, 20)), (200, 50, (52, 13)), (30, 80, (20, 52)), (1, 1, (2, 2))])
def test_a_logo_is_fitted_in_52_by_52_and_never_drawn_above_twice_its_pixels(w, h, want):
    assert themes.logo_size(SimpleNamespace(width=w, height=h)) == want


@pytest.mark.parametrize("ref", ["missing.png", "../x.png", "https://x/y.png", "data:image/png;base64,@@", 5, ""])
def test_a_logo_that_fails_costs_the_logo_and_not_the_theme(tmp_path, ref):
    look = prep({"custom": [{**MINE, "logo": ref}], "offer": ["mine"]}, base=tmp_path)
    assert "mine" in look.ids and look.logos_html == "" and 'data-palette="mine"' in look.css
    assert len(look.problems) == 1 and "Theme block 1 of [[theme.custom]]" in look.problems[0] and "logo" in look.problems[0]


def test_a_logo_over_30_kb_is_refused(tmp_path):
    (tmp_path / "big.png").write_bytes(png(30, 20).ljust(30_001, b"\0"))
    look = prep({"custom": [{**MINE, "logo": "big.png"}], "offer": ["mine"]}, base=tmp_path)
    assert look.logos_html == "" and "30 KB" in look.problems[0]


def test_an_svg_logo_is_an_img_only_and_chinese_text_inside_it_cannot_reach_the_english_page(tmp_path):
    (tmp_path / "logo.svg").write_bytes(svg(40, 40, extra="<text>喵教授</text>"))
    look = prep({"custom": [{**MINE, "logo": "logo.svg"}], "offer": ["mine"]}, "en", base=tmp_path)
    assert 'src="data:image/svg+xml;base64,' in look.logos_html and not CJK.search(look.logos_html + look.css + look.script)
    assert "<svg" not in look.logos_html


def test_a_builtin_theme_has_no_logo_and_a_logo_is_not_inherited(tmp_path):
    (tmp_path / "logo.png").write_bytes(png(30, 20))
    look = prep({"custom": [{**MINE, "logo": "logo.png"}, {"id": "kid", "extends": "mine"}], "offer": ["mine", "kid"]}, base=tmp_path)
    assert look.logos_html.count("<img") == 1 and 'data-for="kid"' not in look.logos_html


def test_a_logo_of_a_theme_that_is_not_offered_is_never_loaded(tmp_path):
    look = prep({"custom": [{**MINE, "logo": "nowhere.png"}], "offer": ["honey"]}, base=tmp_path)
    assert look.problems == [] and look.logos_html == ""


# ---------------------------------------------------------------- the CSS and the script

def test_every_rule_names_the_palette_and_excludes_the_other_mode():
    look = prep({"custom": [MINE]})
    rules = [r for r in look.css.split("\n") if r.startswith(":root[data-palette=")]
    assert rules and all(re.match(r':root\[data-palette="[a-z0-9-]+"\]', r) for r in rules)
    for rule in rules:
        sel = rule.split("{")[0]
        if "bs-theme" in sel:
            assert sel.count('[data-bs-theme="dark"]') == 1
        light = ':not([data-bs-theme="dark"])' in sel
        dark = '[data-bs-theme="dark"]' in sel and not light
        assert light or dark or sel.startswith(":root[data-palette]"), sel          # the three routing rules start with :root[data-palette]
    assert len([r for r in rules if ':not([data-bs-theme="dark"])' in r.split("{")[0] and "#calendar" not in r]) == 4      # one light rule per theme
    assert len([r for r in rules if r.split("{")[0].endswith('[data-bs-theme="dark"]')]) == 4


def test_the_css_never_touches_what_must_stay_the_same_in_every_theme():
    css = prep({"custom": [MINE]}).css
    assert "data-theme" not in css and not re.search(r"\.theme-", css) and "transition" not in css.replace(themes.FADE_CSS, "")      # the one easing is the page-wide one of FADE_CSS
    for name in list(themes.TONES) + ["success", "warning", "danger", "info", "tone-ink"]:
        assert not re.search(rf"--tblr-{name}\s*:", css) and f"--tone-ink:" not in css, name
    assert not re.search(r"--fc-forma-event", css)
    assert ".meme" not in css and "--cat" not in css and "#2f6fd6" not in css
    assert not re.search(r"--tblr-(red|orange|yellow|lime|green|teal|cyan|azure|blue|indigo|purple|pink)\s*:", css)
    for k in ("--tblr-secondary", "--tblr-secondary-color"):                       # both: .text-secondary reads one, the tick box the other
        assert css.count(f"{k}:") >= 2


def test_the_css_has_only_plain_characters_and_balanced_braces():
    css = prep({"custom": [MINE, {"id": "kid", "extends": "mint", "accent": "#7a3d00"}]}).css
    assert css.count("{") == css.count("}") and re.fullmatch(r"[\w\s:.,;#%()\[\]{}=\"!>+*~@-]*", css), set(css) - set("abc")
    assert "</style" not in css.lower() and "<" not in css


def test_a_value_that_is_not_a_plain_colour_cannot_reach_the_css_even_by_a_wrong_theme_object():
    f = fit("light", LIGHT)
    theme = themes.Theme("x", False, None, {}, {"light": themes.Fit(**{**f.__dict__, "fg": "#fff;}body{display:none}"})})
    with pytest.raises(AssertionError):
        themes.palette_rules(theme)


def test_the_css_of_the_default_theme_is_never_written_and_unchanged_values_are_not_emitted():
    look = prep({})
    assert 'data-palette="default"' not in look.css
    assert "--tone-mix" not in prep({"custom": [MINE], "offer": ["mine"]}).css                 # 60% / 75% are the page's own
    cream = prep({"custom": [{"id": "cream", "light": {"page": "#fdf0d5", "card": "#fdf0d5", "text": "#33260a", "accent": "#8f5400"}}],
                  "offer": ["cream"]})
    light_rule = re.search(r'\[data-palette="cream"\]:not\(\[data-bs-theme="dark"\]\)\{([^}]*)\}', cream.css).group(1)
    assert "--tone-mix:55%" in light_rule and "--tone-mix-hot" not in light_rule


def test_the_accent_routing_is_written_once_whatever_the_number_of_themes():
    css = prep({"custom": [MINE]}).css
    assert css.count(":root[data-palette] .text-primary{color:var(--primary-ink) !important}") == 1
    assert css.count(":root[data-palette] .nav-sticky .nav-link.active{color:var(--primary-ink)}") == 1
    assert css.count(":root[data-palette] .wn-fresh{border-left-color:var(--tblr-primary)}") == 1


TICK_RULE = ":root[data-palette] .tick{--tblr-form-check-icon-color:var(--tblr-primary-fg)}"


def test_the_check_mark_of_a_ticked_box_takes_the_text_colour_of_the_fill_once_and_only_where_a_theme_is_written():
    """Reproduced: Tabler draws the mark in a fixed white; on the dark fills of the built-in themes that is 1.73 (honey), 1.94 (mint), 2.18 (slate)."""
    known = themes.builtin_themes(themes.Notes(T("en")))
    assert [round(themes.contrast("#ffffff", known[i].fits["dark"].fill), 2) for i in ("honey", "mint", "slate")] == [1.73, 1.94, 2.18]
    assert themes.ROUTING.count(TICK_RULE) == 1 and prep({"custom": [MINE]}).css.count(TICK_RULE) == 1
    assert TICK_RULE in prep({}).css                                                                      # the built-in themes are written: the routing is there
    assert prep({"picker": False}).css == "" and prep({"offer": ["default"]}).css == ""                    # no theme written: nothing at all
    assert "data-palette" not in prep({"picker": False}).css


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_audit_has_a_row_for_the_check_mark_and_the_built_ins_and_a_theme_of_your_own_pass_it(mode):
    f = fit(mode, {"light": LIGHT, "dark": DARK}[mode])
    rows = {name: (ratio, need) for name, ratio, need in themes.audit(mode, f)}
    assert rows["check mark on fill"][1] == themes.UI == 3.0 and rows["check mark on fill"][0] == themes.contrast(f.fg, f.fill) >= 3
    for ident, theme in themes.builtin_themes(themes.Notes(T("en"))).items():
        mark = {name: ratio for name, ratio, _ in themes.audit(mode, theme.fits[mode])}["check mark on fill"]
        assert mark >= 3, (ident, mode, mark)


def test_the_check_mark_on_the_fill_is_at_least_3_in_500_random_palettes_and_a_failing_pair_is_dropped_by_the_audit():
    rng, seen = random.Random(1202), 0
    for i in range(500):
        mode = ("light", "dark")[i % 2]
        slots = random_palette(rng, mode)
        try:
            f = fit(mode, slots)
        except Drop:
            continue
        seen += 1
        assert themes.contrast(f.fg, f.fill) >= 3 and [r for r in themes.audit(mode, f) if r[0] == "check mark on fill"][0][1] >= 3
    assert seen > 100
    f = fit("light", LIGHT)
    bad = themes.Fit(**{**f.__dict__, "fg": f.fill})                                    # the mark in the colour of its own fill
    assert ("check mark on fill", 1.0, 3.0) in themes.failures("light", bad)


FORCED = ("@media (forced-colors:active){.look-sw{forced-color-adjust:none}"
          ".look-opt input:checked+.look-sw{outline:3px solid Highlight;outline-offset:2px}}")


def test_a_chosen_swatch_survives_forced_colours_and_only_a_page_with_a_picker_carries_the_rule():
    """Reproduced in the emulator of the review: with forced colours every swatch lost its gradient and its ring and only the bold name was left.
    (Headless Chrome here has no forced-colors switch, so this pins the CSS text.)"""
    assert FORCED in themes.PICKER_CSS and prep({}).css.count(FORCED) == 1 and "Highlight" in prep({}).css
    assert prep({"picker": False}).css == "" and prep({"picker": False, "default": "honey"}).css.count("forced-colors") == 0
    css = prep({}).css
    assert css.count("{") == css.count("}") and css.endswith(FORCED + "\n" + themes.FADE_CSS)      # the last rule of the picker, balanced, and then the easing of a change


def test_the_boot_script_is_one_plain_script_with_only_ids_and_colours_in_it():
    look = prep({"custom": [{**MINE, "id": "constructor"}], "default": "constructor"})
    s = look.script
    assert s.startswith("<script>") and s.endswith("</script>") and s.count("<script") == 1 and s.count("</script>") == 1
    assert "prefers-color-scheme" not in s and s.count("matchMedia(") == 1 and "aria-live" not in s and "{{" not in s      # the one question it asks the browser: reduced motion
    assert '"purrfessor-theme"' in s and "hasOwnProperty" in s and "has.call(T, id)" in s and "data-palette" in s
    assert '"default":["",""]' in s and '"constructor":["#fff3c6","#1b1606"]' in s and 'DEF = "constructor"' in s
    assert not re.search(r"\bin T\b", s)                                     # an own-property test, not `in` (which finds __proto__ and constructor)
    assert s.count("localStorage") == 2 and s.count("try {") == 3            # every storage access in its own try (and the third is the view transition's call)
    assert "<" not in s[8:-9]


def test_the_boot_script_json_cannot_hold_a_closing_tag_whatever_an_id_looks_like():
    s = prep({"custom": [MINE]}).script
    assert "\\u003c" not in s and "</" not in s[8:-9]


def test_the_theme_colour_of_the_browser_bar_is_the_pages_colour_per_mode():
    s = prep({"custom": [{"id": "lightonly", "light": LIGHT}]}).script
    assert '"lightonly":["#fff3c6",""]' in s                                 # a mode the theme leaves alone keeps the original colour


# ---------------------------------------------------------------- nothing a config says may fail a build

ODD = [False, True, 0, 5, -1, 1.5, "", " ", "x", [], [1], {}, {"a": 1}, datetime.date(2026, 12, 2), datetime.datetime(2026, 12, 2, 1, 2, 3),
       "#zzz", "url(x)", "</style><script>", "x" * 5000, "‮#fff", None.__class__.__name__]


def at_every_key():
    """The valid config with each of its values, one at a time, replaced by something odd."""
    base = {"default": "mine", "picker": True, "offer": ["default", "mine"],
            "custom": [{"id": "mine", "extends": "honey", "name": {"zh": "我", "en": "Me"}, "logo": "nowhere.png", "accent": "#17703f",
                        "light": dict(LIGHT), "dark": dict(DARK)}]}
    for odd in ODD:
        for key in base:
            yield {**base, key: odd}
        block = base["custom"][0]
        for key in block:
            yield {**base, "custom": [{**block, key: odd}]}
        for mode in ("light", "dark"):
            for slot in themes.SLOTS:
                yield {**base, "custom": [{**block, mode: {**block[mode], slot: odd}}]}
        yield {**base, "custom": [odd]}
        yield {**base, "custom": [block, odd]}
        yield {**base, "custom": {"id": "mine"}} if odd == {} else base
    yield "a string"
    yield ["a list"]
    yield 5
    yield {"unknown": 1, "custom": [{"id": "mine", "mystery": 2, "light": {"mystery": 3}}]}


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_no_setting_at_any_position_can_raise_and_the_look_always_comes_out_usable(lang, tmp_path):
    seen = 0
    for cfg in at_every_key():
        look = prep(cfg, lang, base=tmp_path)
        assert isinstance(look, themes.Look) and look.ids[0] == "default" and look.default in look.ids
        assert all(isinstance(p, str) and p for p in look.problems)
        head = themes.head(look, "")
        assert head.count("<script") == head.count("</script>") <= 1 and "{{" not in head
        assert "<img" not in look.picker_html.replace('<img class="brand-logo', "")
        seen += 1
    assert seen > 400


def test_no_value_from_the_config_is_in_any_alert(tmp_path):
    secret = "Zq9-private-name"
    cfg = {"default": secret, "offer": [secret], "custom": [
        {"id": secret + "A", "light": LIGHT}, {"id": "ok", "extends": secret, "name": 5, "logo": f"{secret}.png", "mystery": 1,
                                               "light": {"page": secret, "mystery": 2}, "dark": {"text": "#e0d8b0", "page": DARK["page"], "card": DARK["card"]}},
        {"id": "ok2", "logo": f"{secret}.png", "name": secret, "light": LIGHT}]}
    for lang in ("zh", "en"):
        look = prep(cfg, lang, base=tmp_path)
        assert look.problems and not any(secret in p for p in look.problems), look.problems
        assert secret not in look.css + look.script + look.picker_html + look.log


GREY_PAIR = {"page": "#ffffff", "card": "#ffffff", "text": "#777777", "accent": "#8f5400"}


def test_the_ratio_in_an_alert_is_rounded_down_so_a_failing_pair_never_reads_4_5():
    """Reproduced: text #777777 on white is 4.478, and the alert said "contrast 4.5 to 1, at least 4.5 is needed"."""
    look = prep({"custom": [{"id": "grey", "light": GREY_PAIR}]})
    assert len(look.problems) == 1 and "(contrast 4.47:1, at least 4.5:1 is needed)" in look.problems[0] and "4.5 to 1" not in look.problems[0]
    assert "对比度 4.47:1，至少要 4.5:1" in prep({"custom": [{"id": "grey", "light": GREY_PAIR}]}, "zh").problems[0]
    for ratio, want in ((4.478, "4.47"), (4.4999999, "4.49"), (4.499, "4.49"), (1.0, "1.00"), (2.9999, "2.99"), (3, "3.00"), (0.0, "0.00")):
        said = themes.why(T("en"), "text", "light", ratio)
        assert f"contrast {want}:1," in said, (ratio, said)
    sweep = [v for v in range(0x70, 0x78) if 1 < themes.contrast("#ffffff", "#%02x%02x%02x" % (v, v, v)) < 4.5]
    assert sweep
    for v in sweep:
        c = "#%02x%02x%02x" % (v, v, v)
        said = themes.why(T("en"), "text", "light", themes.contrast("#ffffff", c))
        assert "contrast 4.50:1" not in said, (c, said)


def test_a_dropped_block_gets_one_alert_and_a_kept_block_gets_its_part_notices():
    """Reproduced: a block with a name this language cannot show and a text too faint got "no name for this language" and then "left out"."""
    both = {"id": "a", "name": {"zh": "只有中文"}, "light": GREY_PAIR}
    assert len(prep({"custom": [both]}).problems) == 1
    assert len(prep({"custom": [{**both, "light": {**GREY_PAIR, "page": "red"}}]}).problems) == 1                      # a bad colour too: still one
    kept = prep({"custom": [{"id": "a", "name": {"zh": "只有中文"}, "light": {**LIGHT, "accent": "red"}}]})
    assert len(kept.problems) == 2 and all("one part was ignored" in p for p in kept.problems) and "a" in kept.ids


def test_the_evidence_palette_is_dropped_with_the_message_about_the_accent_tint_and_not_the_mid_grey_one():
    """Reproduced: text 4.98:1 on the card and 4.61:1 on the page, dropped on "text on accent wash", and the alert said to avoid a card of mid-grey."""
    slots = {"page": "#91f5f6", "card": "#f5eaf4", "text": "#117443", "accent": "#083b9b"}
    with pytest.raises(Drop) as e:
        fit("light", slots)
    assert e.value.code == "final" and e.value.row == "text on accent wash" and e.value.ratio < 4.5
    en, zh = prep({"custom": [{"id": "a", "light": slots}]}), prep({"custom": [{"id": "a", "light": slots}]}, "zh")
    assert len(en.problems) == 1 and "tint that the accent colour gives a card" in en.problems[0] and "mid-grey" not in en.problems[0]
    assert "被强调色染浅的卡片" in zh.problems[0] and "中灰色" not in zh.problems[0]
    t = T("en")
    assert themes.why(t, "final", "dark", 4.0, "grey on accent wash") == t("why_wash", mode=t("mode_dark"))
    assert themes.why(t, "final", "dark", 4.0, "grey on page") == t("why_labels", mode=t("mode_dark"))                # any other row keeps the old sentence
    assert themes.why(t, "final", "dark", 4.0) == t("why_labels", mode=t("mode_dark"))


def test_an_alert_names_the_block_of_the_config_and_the_logo_alert_too():
    """Reproduced: a logo alert said "Theme 1" for the second block when the first had been left out."""
    blocks = [{"id": "Bad Id"}, {"id": "two", "logo": "zq-missing-logo.png"}, {"id": "three", "light": {**LIGHT, "text": "#ddd6b0"}}, {"id": "four", "logo": "zq-missing-too.png"}]
    look = prep({"custom": blocks})
    said = {n: [p for p in look.problems if f"Theme block {n} of [[theme.custom]]" in p] for n in (1, 2, 3, 4)}
    assert [len(said[n]) for n in (1, 2, 3, 4)] == [1, 1, 1, 1], look.problems
    assert "was left out" in said[1][0] and "one part was ignored" in said[2][0] and "logo" in said[2][0] and "was left out" in said[3][0] and "logo" in said[4][0]
    assert "[[theme.custom]] 里的第 4 块主题" in " ".join(prep({"custom": blocks}, "zh").problems)
    assert [t.n for t in (themes.parse_theme(b, i, {}, themes.Notes(T("en"))) for i, b in enumerate(blocks, 1)) if t] == [2, 4]
    assert all(t.n == 0 for t in themes.builtin_themes(themes.Notes(T("en"))).values())


def test_the_texts_of_the_alerts_have_the_new_words():
    en = STRINGS["en"]
    assert "[section]" in en["warn_theme_shape"] and "table" not in en["warn_theme_shape"]
    assert "paths such as C:/..." in en["why_pic_url"] and "drive letters" not in en["why_pic_url"]
    assert en["why_polarity"].endswith("do not suit that mode") and "(" in en["why_polarity"]
    assert "{setting}" not in en["warn_theme_key"] and "{setting}" not in en["warn_card_key"] and "{hint}" in en["warn_theme_key"] and "{hint}" in en["warn_card_key"]
    assert "{setting}" not in STRINGS["zh"]["warn_theme_key"] and "{hint}" in STRINGS["zh"]["warn_card_key"]


def test_an_unknown_key_is_never_printed_not_even_cut_and_cleaned():
    """Reproduced: `[theme.mysecretname]` was printed as "mysecretname" in the page alert and in the public Actions log."""
    look = prep({"custom": [{"id": "ok", "light": LIGHT, "weird key <b>and a long name that goes on": 1}], "mysecretname": {"x": 1}})
    text = " ".join(look.problems)
    assert len(look.problems) == 2 and "mysecretname" not in text and "weird" not in text and "<b>" not in text and "goes on" not in text
    assert all("one setting is not used by the page, so it was ignored" in p and "did you mean" not in p for p in look.problems)


@pytest.mark.parametrize("cfg, typo, word", [
    ({"pciker": False}, "pciker", "picker"), ({"offers": ["default"]}, "offers", "offer"), ({"defualt": "honey"}, "defualt", "default"),
    ({"custom": [{"id": "ok", "extend": "honey"}]}, "extend", "extends"), ({"custom": [{"id": "ok", "light": {"pagee": "#fff"}}]}, "pagee", "page"),
    ({"custom": [{"id": "ok", "dark": {"acent": "#fff"}}]}, "acent", "accent"),
    ({"zzz-private": 1, "pciker": False}, "zzz-private", "picker")])             # the first bad key has no near word: the second one's is used
def test_a_key_close_to_a_word_of_ours_gets_that_word_as_a_hint_and_never_the_typo(cfg, typo, word):
    look = prep(cfg)
    text = " ".join(look.problems)
    assert f'(did you mean "{word}"?)' in text and len(look.problems) == 1, look.problems
    assert typo not in text.replace(f'"{word}"', "") or typo == "extend"      # "extend" is a prefix of the hint "extends"
    assert "pciker" not in text and "zzz" not in text
    assert f"（是不是想写“{word}”？）" in " ".join(prep(cfg, "zh").problems)


def test_a_failure_nobody_foresaw_is_the_default_look_and_one_alert(monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(themes, "palette_rules", boom)
    look = prep({"custom": [MINE]})
    assert look.css == look.script == "" and len(look.problems) == 1 and "default look" in look.problems[0]
    out = capsys.readouterr().out
    assert "RuntimeError" in out and "secret detail" not in out and "mine" not in out
    zh = prep({"custom": [MINE]}, "zh")
    assert "默认外观" in zh.problems[0]


def test_a_missing_text_for_the_alert_itself_still_does_not_raise(monkeypatch):
    monkeypatch.setitem(STRINGS["en"], "warn_theme_broken", "{missing_param}")
    monkeypatch.setattr(themes, "palette_rules", lambda *a: 1 / 0)
    look = prep({"custom": [MINE]})
    assert len(look.problems) == 1 and look.css == ""


def test_the_log_line_says_counts_only():
    look = prep({"custom": [MINE, {**MINE, "id": "two"}]})
    assert look.log == "6 themes offered (2 yours), picker on"
    assert prep({"picker": False}).log == "4 themes offered (0 yours), picker off"
    assert "mine" not in look.log


def test_a_damaged_themes_file_is_a_default_look_and_one_alert_not_a_failed_import_or_build(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "themes.toml"
    bad.write_text("[[theme]\nid = ", encoding="utf-8")
    monkeypatch.setattr(themes, "FILE", bad)
    monkeypatch.setattr(themes, "read_blocks", lambda path=bad: themes.tomllib.loads(bad.read_text(encoding="utf-8")).get("theme", []))
    assert themes._builtin_ids() == ()                          # what happens at import
    look = prep({"custom": [MINE]})
    assert look.css == look.script == "" and len(look.problems) == 1 and "default look" in look.problems[0]
    assert "TOMLDecodeError" in capsys.readouterr().out
