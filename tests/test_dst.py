"""Countdowns across a daylight-saving change. Python subtracts two datetimes that share a time zone by their wall times, so the
server-written countdown was an hour off on the night the clocks change (the page script, which counts real milliseconds, set it
right within a second, so only the first paint and a page with no script were wrong). 夏令时切换前后的倒计时。"""
from __future__ import annotations

import re
from datetime import timedelta, timezone

from browser import PLAIN
from conftest import FakeCanvas, item, pt

from purrfessor.model import Task, elapsed

BACK = pt("2026-11-01 00:30")           # 00:30 PDT; at 02:00 PDT the clocks go back to 01:00 PST
SPRING = pt("2027-03-14 00:30")         # 00:30 PST; at 02:00 PST the clocks go forward to 03:00 PDT


def badge(page, tid: str) -> str:
    row = re.search(rf'data-id="{re.escape(tid)}".*?</div></div></div>', page.html, re.S).group(0)
    return re.sub(r"<[^>]+>", "", re.search(r'<span class="badge [^"]*\bcd">.*?</span>', row, re.S).group(0))


def test_elapsed_is_the_time_that_really_passed():
    assert pt("2026-11-01 06:30") - BACK == timedelta(hours=6)                   # what Python says: the wall clock
    assert elapsed(pt("2026-11-01 06:30"), BACK) == timedelta(hours=7)            # what happened: an hour of 01:xx twice
    assert elapsed(pt("2027-03-14 06:30"), SPRING) == timedelta(hours=5)
    assert elapsed(pt("2026-10-10 12:00"), pt("2026-10-09 12:00")) == timedelta(days=1)          # no change in between: the same


def test_a_countdown_over_the_night_the_clocks_go_back_counts_the_extra_hour(build):
    page = build(BACK, FakeCanvas(planner=[item(1, 1001, "Lab", pt("2026-11-01 06:30"))]))
    assert badge(page, "canvas-assignment-1") == "7小时0分"                             # was 6小时0分
    assert badge(build(BACK, FakeCanvas(planner=[item(1, 1001, "Lab", pt("2026-11-01 06:30"))]), lang="en"), "canvas-assignment-1") == "7h 0m"


def test_a_countdown_over_the_night_the_clocks_go_forward_loses_the_hour(build):
    page = build(SPRING, FakeCanvas(planner=[item(1, 1001, "Lab", pt("2027-03-14 06:30"))]), lang="en")
    assert badge(page, "canvas-assignment-1") == "5h 0m"                                # was 6h 0m


def test_how_long_ago_it_was_due_counts_the_extra_hour_too(build):
    now = pt("2026-11-01 06:30")                                                     # 06:30 PST, 8 hours after 23:30 PDT the evening before
    page = build(now, FakeCanvas(planner=[item(1, 1001, "Lab", pt("2026-10-31 23:30"))]))
    assert page.state("canvas-assignment-1") == "overdue" and badge(page, "canvas-assignment-1") == "已逾期 8 小时"       # was 7


def test_the_time_left_to_hand_it_in_late_counts_the_extra_hour(build):
    due, lock = pt("2026-10-31 20:00"), pt("2026-11-01 06:30")
    page = build(BACK, FakeCanvas(planner=[item(1, 1001, "Lab", due, lock=lock)]))
    assert badge(page, "canvas-assignment-1") == "还能交 · 7小时0分"


def test_a_lock_an_hour_after_the_due_time_is_not_a_late_window_by_the_clock_not_the_wall():
    """01:30 PDT, then (an hour later) 01:30 PST: a lock at the second one is one real hour after a due time at the first, the same
    deadline (model.LATE_MIN); a minute later it is a window. By the wall both are 0 minutes apart."""
    now = pt("2026-10-31 20:00")
    due = BACK.replace(hour=1, minute=30)                                                         # the first 01:30 (PDT)
    later = lambda minutes: (due.astimezone(timezone.utc) + timedelta(minutes=minutes)).astimezone(due.tzinfo)  # noqa: E731
    assert (due.strftime("%H:%M %Z"), later(60).strftime("%H:%M %Z")) == ("01:30 PDT", "01:30 PST")
    for minutes, window in ((60, False), (61, True), (59, False)):
        task = Task(id="x", title="t", course="c", due=due, url="", source="Canvas", lock_at=later(minutes))
        assert (task.late_window(now) is not None) == window, minutes


def test_the_due_in_3_days_counter_counts_by_the_clock(build):
    """11/1 11:30 is 3 days and half an hour after 10/29 12:00 (an hour of clock change in between), not 2 days 23 hours 30."""
    now = pt("2026-10-29 12:00")
    page = build(now, FakeCanvas(planner=[item(1, 1001, "Lab", pt("2026-11-01 11:30")), item(2, 1001, "Quiz", pt("2026-11-01 10:30"))]),
                 config=PLAIN)
    assert page.stats["3 天内截止"] == 1                                                # the quiz (10:30 is 2 days 23 hours 30 minutes of clock)
