"""Grades & completion: the total may be hidden; the rate comes from graded work; missing / late counts;
failing to read grades never breaks the page. 成绩与完成情况。"""
from __future__ import annotations

import re

import pytest
from browser import needs_cdn, needs_chrome, run_page
from conftest import COURSES, FakeCanvas, pt

from purrfessor.model import half_up, percent

NOW = pt("2026-10-20 12:00")


def sub(score, points, missing=False, late=False, omit=False):
    return {"score": score, "missing": missing, "late": late,
            "assignment": {"points_possible": points, "omit_from_final_grade": omit}}


def test_grades_card_shows_rate_missing_late_and_hidden_totals(build):
    canvas = FakeCanvas(submissions={
        1001: [sub(9, 10), sub(18, 20, late=True), sub(None, 10, missing=True), sub(5, 5, omit=True)],
        1002: [sub(None, 10)],
    })
    page = build(NOW, canvas)
    card = page.html.split('id="grades"')[1].split("</section>")[0]
    assert "91.5%" in card                                   # TEST 101 shows its total
    assert "90.0%" in card and "27/30 · 2 项" in card         # omitted and ungraded work don't count
    assert "缺交 1" in card and "晚交 1" in card
    assert "老师未公开" in card and "暂无批改" in card         # DEMO 002A
    assert "Orientation" not in card                         # not a real course


def test_grades_failure_is_not_fatal(build):
    page = build(NOW, FakeCanvas(grades_fail=True))
    assert 'id="grades"' not in page.html and 'id="todo"' in page.html


def test_nav_has_home_link(build):
    page = build(NOW, home_url="../")
    assert 'href="../"' in page.html and "首页" in page.html
    assert 'class="nav-link" href="../"' not in build(NOW).html


def grades(build, subs, lang="zh"):
    page = build(NOW, FakeCanvas(submissions={1001: subs}), lang=lang)
    return page.html.split('id="grades"')[1].split("</section>")[0]


def test_rates_have_one_decimal_and_are_never_rounded_up_to_100(build):
    """1459.25 of 1460 points is 99.9%, not "100%" (and the total beside it already had a decimal)."""
    card = grades(build, [sub(1459.25, 1460)])
    assert '<span class="h3 mb-0">99.9%</span>' in card and "1459.25/1460 · 1 项" in card and ">100%<" not in card
    almost = grades(build, [sub(1459.99, 1460)])                  # 99.9993%: rounds to 100.0 but is not full marks
    assert '<span class="h3 mb-0">99.9%</span>' in almost
    assert '<span class="h3 mb-0">100.0%</span>' in grades(build, [sub(10, 10), sub(5, 5)])


def test_extra_credit_keeps_its_number_but_the_bar_and_its_value_stop_at_100(build):
    """105 of 100 points is a real 105.0%; a progressbar's value above its maximum is invalid ARIA and the fill would overflow."""
    card = grades(build, [sub(105, 100)])
    bar = re.search(r'<div class="progress progress-sm" ([^>]*)><div class="progress-bar" style="width:([\d.]+)%"></div></div>', card)
    assert '<span class="h3 mb-0">105.0%</span>' in card and "105/100 · 1 项" in card         # the text says what it is
    assert bar and bar.group(2) == "100.0" and 'aria-valuenow="100.0" aria-valuemin="0" aria-valuemax="100"' in bar.group(1)
    assert 'aria-label="已批改作业得分率 105.0%' in bar.group(1)                                # and so does the name of the bar


def current_card(build, score):
    """The grades card of a course whose total is `score` on Canvas."""
    courses = [{**COURSES[0], "enrollments": [{"type": "student", "computed_current_score": score}]}, *COURSES[1:]]
    page = build(NOW, FakeCanvas(courses=courses, submissions={1001: [sub(9, 10)]}))
    return page.html.split('id="grades"')[1].split("</section>")[0]


def test_the_total_is_never_rounded_up_to_100_either(build):
    """Canvas says 99.96: one decimal would print "100.0%" for a course that is not at full marks (the rate has the same rule)."""
    assert '<span class="h3 mb-0">99.9%</span>' in current_card(build, 99.96)
    assert '<span class="h3 mb-0">99.9%</span>' in current_card(build, 99.9)
    assert '<span class="h3 mb-0">91.6%</span>' in current_card(build, 91.57)                  # everything else rounds as before
    assert '<span class="h3 mb-0">100.0%</span>' in current_card(build, 100)                  # full marks are still 100
    assert '<span class="h3 mb-0">103.5%</span>' in current_card(build, 103.5)                # and extra credit keeps its number


# ---------------------------------------------------------------- work worth 0 points, and a tie

def test_work_worth_zero_points_adds_what_it_earned_to_the_rate(build):
    """An extra-credit item worth 0 points (3.5 of 0, kept in the final grade) adds to the points earned, not to the points possible;
    without it the card's rate came out lower than Canvas's own."""
    card = grades(build, [sub(40, 50), sub(45, 50), sub(3.5, 0)])
    assert '<span class="h3 mb-0">88.5%</span>' in card and "88.5/100 · 3 项" in card
    assert 'aria-label="已批改作业得分率 88.5%（88.5/100 分，3 项）"' in card


def test_work_worth_zero_points_that_does_not_count_still_does_not(build):
    """Omitted from the final grade, not graded, or points that are not a number: left out, as before."""
    odd = [sub(3.5, 0, omit=True), sub(None, 0), {"score": 5, "assignment": {"points_possible": None}}, {"score": 5, "assignment": {}}]
    card = grades(build, [sub(9, 10), *odd])
    assert '<span class="h3 mb-0">90.0%</span>' in card and "9/10 · 1 项" in card


def test_a_course_with_only_zero_point_work_has_no_rate(build):
    card = grades(build, [sub(3.5, 0)])
    assert card.count("progressbar") == 0 and card.count("暂无批改") == 2 and "NaN" not in card and "%" in card


def test_points_that_arrive_as_text_are_still_points(build):
    assert "9/10 · 1 项" in grades(build, [sub("9", "10")])


@pytest.mark.parametrize("x,wanted", [(98.25, 98.3), (91.55, 91.6), (31.25, 31.3), (0.05, 0.1), (98.24, 98.2), (91.57, 91.6), (100, 100.0),
                                      (2.675, 2.7), (-1.25, -1.3), (1e-05, 0.0)])
def test_a_tie_rounds_up_like_school_not_to_the_even_digit(x, wanted):
    """Python takes the even digit (98.25 → 98.2, 31.25 → 31.2); Canvas shows 98.25 and the student rounds it to 98.3."""
    assert half_up(x) == wanted


def test_a_rate_is_made_from_the_points_as_written():
    assert percent(25, 80) == 31.3 and percent(1957, 2000) == 97.9 and percent(214.5, 218) == 98.4 and percent(9, 10) == 90.0
    assert percent(1, 3) == 33.3 and percent(2, 3) == 66.7 and percent(5, 5) == 100.0


def test_the_grade_canvas_shows_with_a_tie_and_the_rate_with_a_tie_are_both_rounded_up(build):
    assert '<span class="h3 mb-0">98.3%</span>' in current_card(build, 98.25)           # was 98.2
    assert '<span class="h3 mb-0">91.6%</span>' in current_card(build, 91.55)           # was 91.5
    card = grades(build, [sub(25, 80)])                                                  # 31.25%
    assert '<span class="h3 mb-0">31.3%</span>' in card and "25/80 · 1 项" in card and 'aria-label="已批改作业得分率 31.3%' in card
    assert '<span class="h3 mb-0">97.9%</span>' in grades(build, [sub(1957, 2000)])      # 97.85, as the points say (the float is 97.8499…)


def test_each_course_with_graded_work_has_a_labelled_progress_bar(build):
    card = grades(build, [sub(9, 10), sub(18, 20)])
    bar = re.search(r'<div class="progress progress-sm" ([^>]*)><div class="progress-bar" style="width:([\d.]+)%"></div></div>', card)
    assert bar and bar.group(2) == "90.0"
    assert 'role="progressbar"' in bar.group(1) and 'aria-valuenow="90.0" aria-valuemin="0" aria-valuemax="100"' in bar.group(1)
    assert 'aria-label="已批改作业得分率 90.0%（27/30 分，2 项）"' in bar.group(1)
    assert card.count("progressbar") == 1                          # DEMO 002A has nothing graded: no bar, just the note
    assert "暂无批改" in card


def test_english_grades_card_has_no_chinese(build):
    card = grades(build, [sub(9, 10, late=True), sub(None, 10, missing=True)], lang="en")
    assert "90.0%" in card and "9/10 · 1 graded" in card and "Missing 1" in card and "Late 1" in card
    assert 'aria-label="Graded work: 90.0% (9/10 points, 1 graded)"' in card
    assert not re.search(r"[一-鿿]", card)


def test_a_phone_row_is_two_lines_under_the_course_and_its_flags(build):
    """Course + flags share the first line (the flags take what the course leaves, so two of them do not wrap), a
    break starts the second line with the grade and the rate; from the small breakpoint on it is one line again."""
    card = grades(build, [sub(9, 10)])
    row = card.split('<div class="list-group-item grade-row">')[1]
    assert re.findall(r'<div class="(col[^"]*|w-100[^"]*)">', row)[:3] == ["col-auto col-sm-3", "col text-end col-sm-2 order-sm-1", "w-100 d-sm-none mt-0"]
    assert '<div class="col-12 order-sm-2"><div class="progress progress-sm"' in card          # the bar stays under both
    assert card.count("col-6 col-sm-3 d-flex") == 2 and card.count("col-6 col-sm-4 d-flex") == 2      # two courses
    assert card.count("text-nowrap") == 4                                                      # a label never wraps away from its value


def test_the_visible_labels_are_short_in_both_languages(build):
    """They are what lets the value sit beside its label on a 320 px phone; the bar's name keeps the long wording."""
    zh, en = grades(build, [sub(9, 10)]), grades(build, [sub(9, 10)], lang="en")
    assert ">总成绩<" in zh and ">得分率<" in zh and ">老师未公开<" in zh and ">暂无批改<" in zh
    assert ">Total<" in en and ">Rate<" in en and ">Hidden<" in en and ">Not yet<" in en and not re.search(r"[一-鿿]", en)
    assert 'aria-label="已批改作业得分率 90.0%（9/10 分，1 项）"' in zh and 'aria-label="Graded work: 90.0% (9/10 points, 1 graded)"' in en


# ---------------------------------------------------------------- the phone layout, measured in Chrome

ROWS = ("[].map.call(document.querySelectorAll('.grade-row'), function (r) {"
        " var beside = [].every.call(r.querySelectorAll('.d-flex.align-items-baseline'), function (b) {"
        "   return b.lastElementChild.getBoundingClientRect().top < b.firstElementChild.getBoundingClientRect().bottom - 2; });"
        " return {h: Math.round(r.getBoundingClientRect().height), beside: beside, flags: r.querySelector('.col.text-end').getBoundingClientRect().height}; })")


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 360, 390, 412])
def test_a_phone_row_is_about_110_px_and_every_value_is_beside_its_label(build, tmp_path, width, lang):
    """The widest row there is: full marks (100.0%) with both flags, and a hidden total with a rate. English rows were
    120 to 160 px, with the label above the value in some rows and beside it in others."""
    courses = [{**COURSES[0], "enrollments": [{"type": "student", "computed_current_score": 100}]}, *COURSES[1:]]
    subs = {1001: [sub(10, 10), sub(None, 10, missing=True), sub(5, 5, late=True)], 1002: [sub(9, 10, late=True)]}
    page = build(NOW, FakeCanvas(courses=courses, submissions=subs), lang=lang)
    got = run_page(page, tmp_path, NOW, ROWS, size=(width, 900), cdn=True)
    assert len(got) == 2
    for row in got:
        assert row["h"] <= 112 and row["beside"], (width, lang, got)
        assert row["flags"] <= 24, (width, lang, got)                          # both flags on one line, not wrapped
