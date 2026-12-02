"""The time the data was read, under the header: fixed text from the server ("Data updated 11/27 15:11 PST"), then how long
ago from the page script, amber after 8 hours. The countdowns are live, so without this an old page looks as fresh as a new
one (the scheduled builds really start 1 to 6 hours late). A snapshot page keeps its own fixed time. 页头下面的"数据更新于"。"""
from __future__ import annotations

import re
from datetime import timedelta

import pytest
from browser import needs_chrome, run_page
from conftest import FakeCanvas, item, pt
from test_contrast import CSS, base, contrast, mix, rgb, tokens

from purrfessor.i18n import T
from purrfessor.render import freshness

NOW = pt("2026-11-27 15:11")
HOUR = 3600 * 1000
PROBE = ("({text: document.getElementById('fresh').textContent.replace(/\\s+/g, ' ').trim(),"
         " old: document.getElementById('fresh').classList.contains('old'),"
         " age: document.querySelector('#fresh .fresh-age').textContent})")


def line(page) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.search(r'<div class="fresh small.*?</div>', page.html, re.S).group(0))).strip()


# ---------------------------------------------------------------- what the server writes

@pytest.mark.parametrize("lang,text", [("zh", "数据更新于 11/27 15:11 PST"), ("en", "Data updated 11/27 15:11 PST")])
def test_the_data_time_is_under_the_header_before_the_warnings_and_the_nav(build, lang, text):
    page = build(NOW, FakeCanvas(fail=503), lang=lang)               # a warning is there: the time comes first
    assert line(page) == text
    assert page.html.index('class="page-header"') < page.html.index('id="fresh"') < page.html.index('class="alert alert-warning') \
        < page.html.index('<nav class="nav-sticky">')
    assert f'data-at="{NOW.isoformat()}" data-hours="8"' in page.html


def test_the_english_line_has_no_chinese_and_summer_time_says_pdt(build):
    page = build(pt("2026-10-09 12:00"), lang="en")
    assert line(page) == "Data updated 10/9 12:00 PDT" and not re.search(r"[一-鿿]", line(page))
    assert page.data["i18n"]["freshAgo"] == "{t} ago" and "{n} hours" in page.data["i18n"]["freshOld"]
    assert not re.search(r"[一-鿿]", " ".join(v for k, v in page.data["i18n"].items() if k.startswith("fresh")))


def test_a_build_that_fell_back_on_old_data_says_when_the_data_was_read_not_when_the_page_was_made(build):
    good = build(NOW - timedelta(hours=9), FakeCanvas(planner=[item(1, 1001, "Essay", NOW + timedelta(days=2))]))
    failed = build(NOW, FakeCanvas(fail=503), prev=good)
    assert line(failed) == "数据更新于 11/27 06:11 PST"
    assert footer(failed) == "页面生成于 11/27 15:11 PST · 每天自动更新 4 次 · 倒计时实时计算"      # the footer still says when the page was made
    assert f'data-at="{(NOW - timedelta(hours=9)).isoformat()}"' in failed.html


def footer(page) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.search(r"<footer.*?<br>", page.html, re.S).group(0))).strip()


@pytest.mark.parametrize("lang,text", [("zh", "页面生成于 {s} · 每天自动更新 4 次 · 倒计时实时计算"),
                                       ("en", "Page made {s} · refreshes 4× a day · countdowns are live")])
@pytest.mark.parametrize("day,stamp", [("2026-11-27 15:11", "11/27 15:11 PST"), ("2026-10-09 09:05", "10/9 09:05 PDT")])
def test_the_footer_writes_the_time_like_the_header_does_and_says_it_is_the_page_s(build, lang, text, day, stamp):
    """The footer said "数据更新于 11/27 15:11（PST）": the date zero-padded, the zone in fullwidth brackets, and the words of the header's line
    for a different time (the page made, not the data read). Same stamp, and words that do not contradict the header."""
    page = build(pt(day), FakeCanvas(), lang=lang)
    assert footer(page) == text.format(s=stamp) and stamp in line(page)
    assert "（" not in footer(page) and "(" not in footer(page).split("·")[0]


def test_a_state_without_a_data_time_uses_the_build_time():
    assert 'data-at="2026-11-27T15:11:00-08:00"' in freshness(NOW, {}, NOW.tzinfo, T("en"))
    assert 'data-at="2026-11-27T15:11:00-08:00"' in freshness(NOW, {"data_at": "never"}, NOW.tzinfo, T("en"))


# ---------------------------------------------------------------- the page script adds how long ago

@needs_chrome
@pytest.mark.parametrize("lang,text,ago,old_ago", [
    ("zh", "数据更新于 11/27 15:11 PST · 3 小时前", " · 3 小时前", " · 9 小时前 · 已超过 8 小时，可能不是最新的"),
    ("en", "Data updated 11/27 15:11 PST · 3 hours ago", " · 3 hours ago",
     " · 9 hours ago · over 8 hours old, it may be out of date")])
def test_the_script_writes_how_long_ago_and_goes_amber_after_eight_hours(build, tmp_path, lang, text, ago, old_ago):
    page = build(NOW, FakeCanvas(), lang=lang)
    at3 = run_page(page, tmp_path, NOW + timedelta(hours=3), PROBE)
    assert at3["text"] == text and at3["old"] is False and at3["age"] == ago
    at9 = run_page(page, tmp_path, NOW + timedelta(hours=3), PROBE, steps=[(1500, f"jump({6 * HOUR})")])
    assert at9["old"] is True and at9["age"] == old_ago                      # the clock moved on: the line follows it


@needs_chrome
def test_just_now_then_minutes_then_the_amber_line_at_the_edge(build, tmp_path):
    page = build(NOW, FakeCanvas(), lang="en")
    assert run_page(page, tmp_path, NOW, PROBE)["age"] == " · just now"
    assert run_page(page, tmp_path, NOW + timedelta(minutes=12), PROBE)["age"] == " · 12 min ago"
    edge = run_page(page, tmp_path, NOW + timedelta(hours=7, minutes=58), PROBE)
    assert edge["old"] is False and edge["age"] == " · 7 hours ago"            # under 8 hours: still grey
    over = run_page(page, tmp_path, NOW + timedelta(hours=8, minutes=2), PROBE)
    assert over["old"] is True and over["age"] == " · 8 hours ago · over 8 hours old, it may be out of date"
    assert run_page(page, tmp_path, NOW + timedelta(days=2, hours=1), PROBE)["age"].startswith(" · 2 days ago · over 8 hours old")


@needs_chrome
def test_a_clock_behind_the_build_does_not_say_minus_anything(build, tmp_path):
    """A phone whose clock is a few minutes slow: "just now", not a negative age."""
    page = build(NOW, FakeCanvas(), lang="en")
    got = run_page(page, tmp_path, NOW - timedelta(minutes=5), PROBE)
    assert got["age"] == " · just now" and got["old"] is False


@needs_chrome
def test_a_snapshot_page_keeps_its_fixed_time_without_the_live_part(build, tmp_path):
    page = build(NOW, FakeCanvas())
    got = run_page(page, tmp_path, NOW + timedelta(days=3), PROBE, name="archive/2026-11-27.html")
    assert got == {"text": "数据更新于 11/27 15:11 PST", "old": False, "age": ""}


@needs_chrome
def test_the_line_does_not_rewrite_itself_every_second(build, tmp_path):
    """Nothing here is a live region, but a rewrite every second would still repaint it: the text is set only when it changes."""
    page = build(NOW, FakeCanvas(), lang="en")
    probe = "({n: window.writes})"
    init = ("window.writes = 0; var d = Object.getOwnPropertyDescriptor(Node.prototype, 'textContent');"
            " Object.defineProperty(Node.prototype, 'textContent', { get: d.get, set: function (v) {"
            " if (this.classList && this.classList.contains('fresh-age')) window.writes++; d.set.call(this, v); } });")
    got = run_page(page, tmp_path, NOW + timedelta(hours=3), probe, init=init)
    assert got["n"] == 1                                                    # written once at load, not on the next ticks


# ---------------------------------------------------------------- the amber is readable

PAGE = {"light": "#fbfafb", "dark": "#161716"}      # the page's background (the template's theme-color metas): the line is not on a card


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_amber_line_reaches_4_5_on_the_page(scheme):
    """Tabler's yellow mixed toward the ink, like the yellow badge, on the page background."""
    ink, share = tokens(scheme)
    assert ".fresh.old { --tone: var(--tblr-yellow); color: color-mix(in srgb, var(--tone) var(--tone-mix), var(--tone-ink)); }" in CSS
    assert f'content="{PAGE[scheme]}"' in CSS
    assert contrast(mix(rgb(base("yellow", scheme)), rgb(ink), share), rgb(PAGE[scheme])) >= 4.5
