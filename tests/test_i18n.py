"""The two helpers the release log writes with: a full date with its year and a count of what a version brought, in both languages,
from the tables of i18n.py (no strftime, no locale). 更新日志用的两个小函数：带年份的完整日期、一个版本带来了什么的计数。"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
from test_english import CJK

from purrfessor.i18n import JS, MONTHS_EN, STRINGS, T


@pytest.mark.parametrize("lang, day, want", [
    ("zh", date(2026, 12, 1), "2026年12月1日"), ("en", date(2026, 12, 1), "Dec 1, 2026"),
    ("zh", date(2026, 1, 9), "2026年1月9日"), ("en", date(2026, 1, 9), "Jan 9, 2026"),
    ("zh", date(2027, 2, 28), "2027年2月28日"), ("en", date(2027, 2, 28), "Feb 28, 2027"),
    ("en", date(2026, 9, 29), "Sep 29, 2026"), ("zh", date(2026, 11, 27), "2026年11月27日"),
])
def test_a_full_date_has_its_year_and_is_written_by_the_page_not_by_the_locale(lang, day, want):
    assert T(lang).full(day) == want


def test_every_month_of_the_english_date_comes_from_the_table():
    assert [T("en").full(date(2026, m, 1)).split()[0] for m in range(1, 13)] == MONTHS_EN


@pytest.mark.parametrize("counts, zh, en", [
    ({}, "", ""), ({"new": 3, "fix": 2}, "新增 3 · 修正 2", "3 new · 2 fixes"), ({"new": 1, "fix": 1, "tweak": 1}, "新增 1 · 修正 1 · 调整 1", "1 new · 1 fix · 1 change"),
    ({"fix": 1}, "修正 1", "1 fix"), ({"tweak": 5}, "调整 5", "5 changes"), ({"new": 0, "fix": 4}, "修正 4", "4 fixes"),
])
def test_what_a_version_brought_is_counted_without_the_zeros_and_with_the_right_plural(counts, zh, en):
    assert (T("zh").tally(counts), T("en").tally(counts)) == (zh, en)


# ---------------------------------------------------------------- the two languages are the same set of keys

def flat(value):
    """Every string inside a value of the tables (a string, a list of strings, a dict of them)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from flat(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from flat(v)


@pytest.mark.parametrize("table", [STRINGS, JS], ids=["STRINGS", "JS"])
def test_both_languages_have_exactly_the_same_keys(table):
    """A key in one language only is a KeyError at build time (or in the page script) for the other language."""
    assert set(table["en"]) == set(table["zh"]), sorted(set(table["en"]) ^ set(table["zh"]))


@pytest.mark.parametrize("table", [STRINGS, JS], ids=["STRINGS", "JS"])
def test_no_english_text_has_chinese_in_it_in_any_form(table):
    bad = {k: v for k, v in table["en"].items() if any(CJK.search(x) for x in flat(v))}
    assert not bad, bad


def test_a_chinese_text_never_asks_for_a_value_the_english_one_does_not_have():
    """meme_elapsed is the known case: the English text has no {d}. A placeholder the English call would not pass is a KeyError there."""
    holes = {}
    for key, en in STRINGS["en"].items():
        want, got = set(re.findall(r"\{(\w+)\}", en)), set(re.findall(r"\{(\w+)\}", STRINGS["zh"][key]))
        if not got <= want | {"d"}:
            holes[key] = got - want
    assert not holes, holes


def test_no_text_has_a_placeholder_called_key_because_t_takes_its_first_argument_by_that_name():
    """T.__call__(key, **params): t("x", key=...) is a TypeError."""
    assert not [k for k, v in STRINGS["en"].items() if "{key}" in v or "{self}" in v], "rename the placeholder"


def test_every_text_the_theme_and_picture_code_asks_for_exists_in_both_languages():
    asked = set()
    for name in ("themes.py", "picture_card.py", "cli.py", "build.py"):
        path = Path(__file__).resolve().parents[1] / "purrfessor" / name
        if path.exists():
            asked |= set(re.findall(r"""(?:\bt|\.add)\(\s*f?["']((?:warn_theme|warn_card|warn_pictures|why|where|mode|theme)_[a-z_]*[a-z])["']""",
                                    path.read_text(encoding="utf-8")))
    assert {"warn_theme_broken", "warn_theme_dropped", "why_id", "where_logo"} <= asked
    asked |= {"mode_light", "mode_dark", *(f"theme_{i}" for i in ("default", "honey", "mint", "slate"))}      # asked as f"mode_{mode}", f"theme_{id}"
    for lang in ("en", "zh"):
        assert asked <= set(STRINGS[lang]), sorted(asked - set(STRINGS[lang]))
    pictures = {f"why_pic_{c}" for c in ("missing", "outside", "url", "type", "mime", "base64", "big", "pixels", "broken")}
    assert pictures <= set(STRINGS["en"]) and pictures <= set(STRINGS["zh"])


def test_every_text_this_release_added_is_used_by_the_code_and_has_both_languages():
    code = "".join(f.read_text(encoding="utf-8") for f in (Path(__file__).resolve().parents[1] / "purrfessor").glob("*.py") if f.name != "i18n.py")
    for key in ("hint_word", "why_wash", "why_dname", "warn_theme_name", "warn_card_theme_some", "warn_card_themes"):
        assert f'"{key}"' in code and key in STRINGS["en"] and key in STRINGS["zh"], key
        assert not CJK.search(STRINGS["en"][key]) and CJK.search(STRINGS["zh"][key]), key
    assert set(re.findall(r"\{(\w+)\}", STRINGS["zh"]["warn_theme_key"])) == set(re.findall(r"\{(\w+)\}", STRINGS["en"]["warn_theme_key"])) == {"where", "hint"}
    assert re.findall(r"\{(\w+)\}", STRINGS["en"]["warn_card_key"]) == ["hint"] and re.findall(r"\{(\w+)\}", STRINGS["zh"]["warn_card_key"]) == ["hint"]
