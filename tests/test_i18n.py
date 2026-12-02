"""The two helpers the release log writes with: a full date with its year and a count of what a version brought, in both languages,
from the tables of i18n.py (no strftime, no locale). 更新日志用的两个小函数：带年份的完整日期、一个版本带来了什么的计数。"""
from __future__ import annotations

from datetime import date

import pytest

from purrfessor.i18n import MONTHS_EN, T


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
