"""When the class registry or Canvas cannot be read, the build falls back on what the last good build stored: the week,
the overdue work and today's classes stay what they were, the warning says which data is old and from when, and the next
comparison does not report everything as withdrawn and then new. On 11/21 the registry failed three builds in a row:
the page said "Week 1 / 11" and the oldest overdue task was gone. 选课系统或 Canvas 读不到时，用上一次成功的数据。"""
from __future__ import annotations

import html
import json
import re
import urllib.error
from datetime import timedelta

from conftest import BANNER, CONFIG, COURSES, FakeCanvas, announcement, item, meeting, parse, pt
from test_memory import A, agent_that, brief

from purrfessor import snapshot as sn

GOOD = pt("2026-11-24 06:00")
LATER = GOOD + timedelta(hours=6)
CONFIG_TERM = '\n[term]\nweek1_monday = "2026-10-05"\nlast_class_day = "2026-12-11"\n'


def canvas(**kw) -> FakeCanvas:
    """An old overdue task (before the week 1 a build without the registry would invent), a recent one, two ahead."""
    return FakeCanvas(planner=[item(1, 1001, "Old overdue", pt("2026-10-05 12:30")),
                               item(2, 1001, "Recent overdue", pt("2026-11-20 23:59")),
                               item(3, 1002, "Tomorrow", pt("2026-11-25 23:59")),
                               item(4, 1002, "With feedback", pt("2026-11-30 23:59"), feedback=True, points=50)],
                      announcements=[announcement(90, 1001, "Quiz news", "The quiz is on Friday", GOOD - timedelta(hours=1))],
                      **kw)


def facts(page) -> dict:
    """What a student reads off the page first."""
    return {"week": page.week, "overdue": page.stats["逾期未交"], "today": page.today_classes, "states": page.states,
            "tomorrow": page.tomorrow, "calendar": page.data["calendar"], "classes": page.data["classes"]}


def old_state(page, *keys):
    """The page as an older build wrote it: the state has none of these keys."""
    m = re.search(r'(<script type="application/json" id="data">)(.*?)(</script>)', page.html, re.S)
    data = json.loads(m.group(2).replace("<\\/", "</"))
    for k in keys:
        data["state"].pop(k, None)
    return parse(page.html[:m.start(2)] + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + page.html[m.end(2):])


# ---------------------------------------------------------------- the registry cannot be read

def test_without_a_stored_schedule_a_registry_failure_still_dates_the_term_from_today(build):
    """The behaviour this fixes, and what stays when there is nothing to fall back on (a first run)."""
    good = build(GOOD, canvas())
    bare = build(GOOD, canvas(), banner_fail=True)
    assert good.week == "Week 9 / 10" and bare.week != good.week
    assert bare.stats["逾期未交"] < good.stats["逾期未交"]                       # the oldest overdue task is gone
    assert bare.warnings == ["没读到选课系统的课表（URLError），课表只显示配置里手填的部分"]


def test_a_registry_failure_keeps_the_week_the_overdue_work_and_todays_classes(build):
    good = build(GOOD, canvas())
    failed = build(GOOD, canvas(), banner_fail=True, prev=good)
    assert facts(failed) == facts(good)
    assert failed.week == "Week 9 / 10" and failed.stats["逾期未交"] == 2 and failed.today_classes == ["DEMO 002A 大课"]
    assert failed.warnings == ["没读到选课系统的课表（URLError），先用 11/24 06:00 PST 最后一次读到的课表和学期日期"]
    assert "Fall 2026" in failed.html                                          # the term's name was not derived from nothing


def test_the_warning_is_in_english_too_and_has_no_chinese(build):
    good = build(GOOD, canvas(), lang="en")
    failed = build(LATER, canvas(), lang="en", banner_fail=True, prev=good)
    assert [html.unescape(w) for w in failed.warnings] == [
        "Couldn't read the class schedule (URLError); showing the timetable and term dates from the last successful read (11/24 06:00 PST)"]
    assert not re.search(r"[一-鿿]", failed.html.split('<script type="application/json"')[0])


def test_the_schedule_goes_on_through_a_second_failed_build_and_says_the_original_time(build):
    good = build(GOOD, canvas())
    first = build(GOOD + timedelta(hours=3), canvas(), banner_fail=True, prev=good)
    second = build(LATER, canvas(), banner_fail=True, prev=first)
    assert facts(second) == facts(good)
    assert "11/24 06:00 PST" in second.warnings[0]                              # not the time of the build in between
    assert second.data["state"]["schedule"] == good.data["state"]["schedule"]


def test_a_registry_that_lists_nothing_for_sections_canvas_has_is_treated_as_down(build):
    """Banner answers, but the answer is empty: the same wrong week and the same lost overdue work."""
    good = build(GOOD, canvas())
    failed = build(LATER, canvas(), banner={}, prev=good)
    assert facts(failed)["week"] == good.week and facts(failed)["overdue"] == good.stats["逾期未交"]
    assert failed.warnings[0].startswith("没读到选课系统的课表（empty reply），先用 11/24 06:00 PST")
    assert not build(GOOD, canvas(), banner={}).warnings                        # no earlier build: nothing is hidden, as before


def test_a_read_that_works_replaces_what_was_stored(build):
    """The registry moved the lecture: the next good build stores (and shows) the new time, with no warning."""
    good = build(GOOD, canvas())
    moved = {**BANNER, ("TEST", "101"): [{**BANNER[("TEST", "101")][0], "meetingsFaculty": [meeting("MWF", "1100", "1150")]},
                                         *BANNER[("TEST", "101")][1:]]}
    changed = build(LATER, canvas(), banner=moved, prev=good)
    assert changed.warnings == [] and changed.data["state"]["schedule"]["at"] == LATER.isoformat()
    assert {c["start"] for c in changed.data["state"]["schedule"]["timed"] if c["course"] == "TEST 101"} == {"11:00", "14:00"}
    assert good.data["state"]["schedule"]["at"] == GOOD.isoformat()


def test_a_term_the_config_sets_wins_over_the_stored_one(build):
    config = CONFIG + CONFIG_TERM
    good = build(GOOD, canvas(), config=config)
    assert good.week == "Week 8 / 10"
    failed = build(LATER, canvas(), config=config, banner_fail=True, prev=good)
    assert facts(failed) == facts(good)
    assert build(LATER, canvas(), config=config, banner_fail=True).week == "Week 8 / 10"      # also with nothing stored


def test_another_terms_schedule_is_not_reused(build):
    """A new term's courses (Winter 2027) with the registry down: last term's classes would be wrong, so the old behaviour."""
    good = build(GOOD, canvas())
    winter = [{**c, "course_code": c["course_code"].replace("26F", "27W")} for c in COURSES]
    page = build(pt("2027-01-05 06:00"), FakeCanvas(courses=winter), banner_fail=True, prev=good)
    assert page.warnings == ["没读到选课系统的课表（URLError），课表只显示配置里手填的部分"]
    assert page.today_classes == []


def test_an_old_state_without_a_stored_schedule_behaves_as_before(build):
    good = old_state(build(GOOD, canvas()), "schedule", "detail", "data_at")
    page = build(LATER, canvas(), banner_fail=True, prev=good)
    assert page.warnings == ["没读到选课系统的课表（URLError），课表只显示配置里手填的部分"]
    assert "schedule" not in page.data["state"]


# ---------------------------------------------------------------- Canvas cannot be read

def test_a_canvas_failure_keeps_the_week_the_overdue_work_and_todays_classes(build):
    good = build(GOOD, canvas())
    failed = build(GOOD, FakeCanvas(fail=503), prev=good)
    assert facts(failed) == facts(good)
    assert failed.stats["逾期未交"] == 2 and failed.week == "Week 9 / 10"
    assert failed.warnings == ["没读到 Canvas：返回 HTTP 503",
                               "待办用的是 11/24 06:00 PST 最后一次读到的 Canvas 数据，之后的变化这里还看不到；公告和成绩暂时没有"]


def rows(page) -> dict:
    """task id → the HTML of its row"""
    found = re.findall(r'(<div class="list-group-item task.*?data-id="([^"]+)".*?</div></div></div>)', page.html, re.S)
    return {tid: html for html, tid in found}


def test_a_stale_to_do_list_has_the_same_rows_with_their_links_and_badges(build):
    good = build(GOOD, canvas())
    failed = build(GOOD, FakeCanvas(fail=401), prev=good)
    assert "token 失效" in failed.warnings[0]
    assert rows(failed) == rows(good) and len(rows(good)) >= 4
    assert 'href="https://elearn.ucr.edu/courses/1002/assignments/4"' in rows(failed)["canvas-assignment-4"]
    assert "有评语" in rows(failed)["canvas-assignment-4"]


AI = {"model": "test-model", "tasks": [{"id": "canvas-assignment-3", "title": "DEMO 002A：明天要交的"}]}     # one task translated


def test_a_canvas_failure_keeps_the_canvas_name_under_a_translated_title(build):
    """With the AI translating titles (a Chinese page and a Gemini key) a row shows the translation and, under it, the name
    the student searches for on Canvas. A build that cannot read Canvas used to show the translation alone."""
    good = build(GOOD, canvas(), ai=AI)
    assert "明天要交的" in rows(good)["canvas-assignment-3"] and "Tomorrow" in rows(good)["canvas-assignment-3"]
    failed = build(GOOD, FakeCanvas(fail=503), ai=AI, prev=good)
    assert "Tomorrow" in rows(failed)["canvas-assignment-3"]
    assert rows(failed) == rows(good)
    assert failed.data["state"]["tasks"] == good.data["state"]["tasks"] and failed.data["state"]["detail"] == good.data["state"]["detail"]
    second = build(LATER, FakeCanvas(fail=503), ai=AI, prev=failed)               # and through another failed build
    assert "Tomorrow" in rows(second)["canvas-assignment-3"] and second.data["state"]["detail"] == good.data["state"]["detail"]


def test_the_state_keeps_the_canvas_name_only_where_a_translation_made_it_differ(build):
    good = build(GOOD, canvas(), ai=AI).data["state"]
    assert good["tasks"]["canvas-assignment-3"]["title"] == "明天要交的"           # what the diff and the agent read, as before
    assert good["detail"]["canvas-assignment-3"]["orig"] == "Tomorrow"
    assert not any("orig" in d for tid, d in good["detail"].items() if tid != "canvas-assignment-3")
    plain = build(GOOD, canvas()).data["state"]
    assert not any("orig" in d for d in plain["detail"].values())                    # no AI, nothing to keep
    same = build(GOOD, canvas(), ai={"model": "m", "tasks": [{"id": "canvas-assignment-3", "title": "Tomorrow"}]}).data["state"]
    assert "orig" not in same["detail"]["canvas-assignment-3"]                       # a translation that changed nothing
    translate_what_it_gets = lambda now, tasks, anns, lang: {"model": "m", "tasks": [{"id": x.id, "title": "译名"} for x in tasks]}  # noqa: E731
    english = build(GOOD, canvas(), lang="en", ai=translate_what_it_gets).data["state"]        # an English page hands it no task
    assert not any("orig" in d for d in english["detail"].values())
    assert any("orig" in d for d in build(GOOD, canvas(), ai=translate_what_it_gets).data["state"]["detail"].values())


def test_a_state_from_before_the_canvas_name_was_kept_still_gives_the_translated_row(build):
    from purrfessor.i18n import T
    state = json.loads(json.dumps(build(GOOD, canvas(), ai=AI).data["state"]))
    state["detail"]["canvas-assignment-3"].pop("orig")
    row = next(x for x in sn.tasks_from_state(state, GOOD.tzinfo, T("zh")) if x.id == "canvas-assignment-3")
    assert (row.title, row.translated, row.display_title) == ("明天要交的", "", "明天要交的")        # no original line, as before


def test_a_canvas_failure_in_english(build):
    good = build(GOOD, canvas(), lang="en")
    failed = build(LATER, FakeCanvas(fail=503), lang="en", prev=good)
    assert html.unescape(failed.warnings[1]) == ("The to-do list is from the last successful read of Canvas (11/24 06:00 PST). "
                                                 "Anything that changed since is not here yet; announcements and grades are missing for now")
    assert not re.search(r"[一-鿿]", failed.html.split('<script type="application/json"')[0])


def test_the_state_of_a_failed_build_is_the_last_good_one_so_the_next_comparison_is_honest(build):
    good = build(GOOD, canvas())
    failed = build(LATER, FakeCanvas(fail=503), prev=good)
    g, f = good.data["state"], failed.data["state"]
    assert f["tasks"] == g["tasks"] and f["announcements"] == g["announcements"] and f["classes"] == g["classes"]
    assert f["detail"] == g["detail"] and f["schedule"] == g["schedule"]
    assert f["generated"] == LATER.isoformat() and f["data_at"] == GOOD.isoformat()      # the data is as old as the good build
    assert 'id="changes"' not in failed.html                                      # nothing "withdrawn" while Canvas is down
    assert sn.diff(g, f) == {"since": GOOD.isoformat()}


def test_when_canvas_is_back_only_what_really_changed_is_reported(build):
    """No flood of "new" / "withdrawn" after an outage; a real change during it is reported, since the data's own time."""
    good = build(GOOD, canvas())
    failed = build(GOOD + timedelta(hours=3), FakeCanvas(fail=503), prev=good)
    unchanged = build(LATER, canvas(), prev=failed)
    assert 'id="changes"' not in unchanged.html
    done = FakeCanvas(planner=[item(1, 1001, "Old overdue", pt("2026-10-05 12:30"), submitted=True),
                               *canvas().planner[1:]], announcements=canvas().announcements)
    changed = build(LATER, done, prev=failed)
    box = changed.section("changes")
    assert "已交" in box and "Old overdue" in box and "新作业" not in box and "被撤下" not in box and "新公告" not in box
    assert "上次更新：11/24 周二 06:00" in box                                      # the good build's time, not the failed one's


def test_an_old_state_without_details_still_gives_a_list(build):
    """A state from before the details were kept: the rows come back without links, the count is right."""
    good = old_state(build(GOOD, canvas()), "detail", "schedule", "data_at")
    failed = build(LATER, FakeCanvas(fail=503), prev=good)
    assert {"canvas-assignment-2", "canvas-assignment-3", "canvas-assignment-4"} <= set(failed.states)
    assert failed.stats["逾期未交"] >= 1 and "11/24 06:00 PST" in failed.warnings[1]     # the time of the old state's page


def test_no_earlier_build_means_the_page_as_before(build):
    page = build(GOOD, FakeCanvas(fail=401))
    assert page.warnings == ["没读到 Canvas：token 失效或过期（401），需要重新生成"]
    assert {k for k in page.states if not k.startswith("HW-")} == set()


def test_no_token_with_an_earlier_build_keeps_its_tasks_too(build):
    good = build(GOOD, canvas())
    page = build(LATER, canvas(), token=False, prev=good)
    assert page.stats["逾期未交"] == 2 and "CANVAS_TOKEN" in page.warnings[0] and "最后一次读到" in page.warnings[1]


def test_no_token_with_an_earlier_build_does_not_say_two_things_that_contradict(build):
    """"Showing only your timetable and recurring tasks" and, right under it, "the to-do list is from the last read" were both on
    the page, and the second one was true. With the old list standing in, the first alert only says what is wrong."""
    good = build(GOOD, canvas())
    zh = build(LATER, canvas(), token=False, prev=good)
    assert zh.warnings[0] == "没读到 Canvas：没有设置 CANVAS_TOKEN" and "下面只有课表" not in " ".join(zh.warnings)
    assert len(zh.warnings) == 2 and zh.warnings[1].startswith("待办用的是 11/24 06:00 PST 最后一次读到的 Canvas 数据")
    en = build(LATER, canvas(), token=False, prev=build(GOOD, canvas(), lang="en"), lang="en")
    assert [html.unescape(w) for w in en.warnings][0] == "Couldn't read Canvas: CANVAS_TOKEN is not set"
    assert "Showing only" not in " ".join(en.warnings) and len(en.warnings) == 2


def test_no_token_and_nothing_to_fall_back_on_still_says_the_page_is_only_the_timetable(build):
    first = build(GOOD, canvas(), token=False)                                    # a first run
    assert first.warnings == ["没读到 Canvas：没有设置 CANVAS_TOKEN。下面只有课表和固定作业"]
    again = build(LATER, canvas(), token=False, prev=first)                         # and the one after it: Canvas was never read
    assert again.warnings == first.warnings and "canvas" not in again.data["state"]
    assert again.data["state"]["data_at"] == LATER.isoformat()                      # nothing old to date: the page is made now


def test_the_state_says_when_it_has_canvas_data_and_a_failed_build_keeps_the_mark(build):
    good = build(GOOD, canvas())
    failed = build(LATER, FakeCanvas(fail=503), prev=good)
    assert good.data["state"]["canvas"] is True and failed.data["state"]["canvas"] is True
    assert build(GOOD, FakeCanvas(fail=503)).data["state"].get("canvas") is None     # a first run that read nothing has none
    assert sn.had_canvas(good.data["state"]) and sn.had_canvas({"tasks": {"x": {}}}) and not sn.had_canvas({"tasks": {}}) \
        and not sn.had_canvas(None) and sn.had_canvas({"tasks": {}, "canvas": True})


def test_an_empty_to_do_list_is_still_data_so_a_failed_build_says_how_old_it_is(build):
    """The end of a term, nothing due: the list is empty. Canvas down 6 hours later: the header said "Data updated <now> · just now"
    and the amber "older than 8 hours" never came, because only a state with tasks counted as data."""
    good = build(GOOD, FakeCanvas())
    assert good.data["state"]["tasks"] == {}                                        # (the weekly homework is not tracked)
    failed = build(LATER, FakeCanvas(fail=503), prev=good)
    assert failed.data["state"]["data_at"] == GOOD.isoformat() and f'data-at="{GOOD.isoformat()}"' in failed.html
    assert "数据更新于 11/24 06:00 PST" in re.sub(r"<[^>]+>", " ", failed.html) and failed.data["state"]["generated"] == LATER.isoformat()
    assert failed.warnings == ["没读到 Canvas：返回 HTTP 503", "待办用的是 11/24 06:00 PST 最后一次读到的 Canvas 数据，之后的变化这里还看不到；公告和成绩暂时没有"]
    again = build(LATER + timedelta(hours=6), FakeCanvas(fail=503), prev=failed)       # still the good build's time, not the failed one's
    assert again.data["state"]["data_at"] == GOOD.isoformat()
    back = build(LATER + timedelta(hours=7), FakeCanvas(), prev=again)
    assert back.data["state"]["data_at"] == (LATER + timedelta(hours=7)).isoformat() and back.warnings == []


def test_a_state_from_before_the_mark_with_an_empty_list_is_judged_as_it_was(build):
    """Nothing says that build read Canvas: it behaves as it always did (the page is made now), and the next build has the mark."""
    old = old_state(build(GOOD, FakeCanvas()), "canvas")
    page = build(LATER, FakeCanvas(fail=503), prev=old)
    assert page.warnings == ["没读到 Canvas：返回 HTTP 503"] and page.data["state"]["data_at"] == LATER.isoformat()


def test_a_failed_canvas_build_does_not_run_the_brief_agent_on_old_data(build):
    """A brief of last night's tasks would read as today's. Its memory is kept for the next day."""
    day1 = build(pt("2026-10-05 12:30"), canvas(), model=agent_that(brief([A], lessons=["start early"])))
    assert "id=\"brief\"" in day1.html
    seen = {}
    day2 = build(pt("2026-10-06 12:30"), FakeCanvas(fail=503), prev=day1, model=agent_that(brief([A]), seen))
    assert 'id="brief"' not in day2.html and seen == {}                           # the model was never asked
    assert day2.data["state"]["briefs"] == day1.data["state"]["briefs"]
    assert day2.data["state"]["lessons"] == ["start early"]


# ---------------------------------------------------------------- what is stored

def test_the_state_keeps_the_schedule_as_the_registry_gave_it_and_the_term(build):
    page = build(GOOD, canvas())
    s = page.data["state"]["schedule"]
    assert s["at"] == GOOD.isoformat() and s["terms"] == ["202640"]
    assert s["term"] == {"name": "Fall 2026", "week1_monday": "2026-09-28", "last_class_day": "2026-12-04"}
    lecture = next(c for c in s["timed"] if c["course"] == "TEST 101" and c["type"] == "lecture")
    assert lecture["days"] == ["Mon", "Wed", "Fri"] and lecture["from"] == "2026-09-24" and lecture["until"] == "2026-12-04"
    assert lecture["start"] == "10:00" and lecture["teacher"] == "Ada Prof"
    assert [c["course"] for c in s["online"]] == ["DEMO 002A"]
    assert json.loads(json.dumps(s)) == s                                          # plain JSON: no dates, no objects


def test_the_config_s_notes_and_classes_apply_again_to_the_stored_meetings(build):
    """The stored meetings are the registry's, before the config's [[notes]]: a note edited since still shows."""
    good = build(GOOD, canvas())
    s = good.data["state"]["schedule"]
    assert not any("note" in c for c in s["timed"])
    config = CONFIG + '\n[[notes]]\ncourse = "DEMO 002A"\nkind = "lecture"\nnote = "bring a laptop"\n'
    failed = build(LATER, canvas(), config=config, banner_fail=True, prev=good)
    assert "bring a laptop" in failed.html


def test_the_state_stays_small_and_keeps_no_private_text(build):
    page = build(GOOD, canvas())
    state = page.data["state"]
    assert "PRIVATE-COMMENT-TEXT" not in json.dumps(state) and state["detail"]["canvas-assignment-4"]["feedback"] is True
    assert state["detail"]["canvas-assignment-1"] == {"url": "https://elearn.ucr.edu/courses/1001/assignments/1"}   # only what is set
    assert len(json.dumps(state, ensure_ascii=False)) < 9000


def test_details_are_kept_only_for_work_the_page_can_still_show(build):
    """A term of finished work would be most of the state: the page drops done work after 3 days (14 with feedback)."""
    page = build(GOOD, FakeCanvas(planner=[item(1, 1001, "Done long ago", pt("2026-10-05 12:30"), submitted=True),
                                           item(2, 1001, "Done last week", pt("2026-11-20 23:59"), submitted=True),
                                           item(3, 1001, "Missed", pt("2026-10-06 23:59")),
                                           item(4, 1001, "Ahead", pt("2026-11-30 23:59"))]))
    state = page.data["state"]
    assert set(state["tasks"]) >= {f"canvas-assignment-{i}" for i in (1, 2, 3, 4)}          # the diff still sees all of them
    assert {k.rsplit("-", 1)[1] for k in state["detail"]} == {"2", "3", "4"}


def test_load_schedule_ignores_what_it_cannot_read():
    assert sn.load_schedule(None) is None and sn.load_schedule({}) is None
    assert sn.load_schedule({"schedule": "x"}) is None
    assert sn.load_schedule({"schedule": {"at": "not a time", "timed": [{"from": "2026-09-24"}]}}) is None
    assert sn.load_schedule({"schedule": {"at": GOOD.isoformat(), "timed": [{"from": "soon"}], "online": []}}) is None
    assert sn.load_schedule({"schedule": {"at": GOOD.isoformat(), "timed": [], "online": []}}) is None   # nothing to reuse
    got = sn.load_schedule({"schedule": {"at": GOOD.isoformat(), "timed": [{"from": "2026-09-24", "until": "2026-12-04"}],
                                         "online": [], "term": {"week1_monday": "2026-09-28", "name": "Fall 2026", "x": 1}}})
    assert got["timed"][0]["from"].isoformat() == "2026-09-24" and got["term"]["week1_monday"].isoformat() == "2026-09-28"
    assert set(got["term"]) == {"week1_monday", "name"} and got["terms"] == set()


def test_derive_term_prefers_the_config_then_the_stored_term_then_a_guess():
    from datetime import date

    from purrfessor import banner as bn
    last = {"week1_monday": date(2026, 9, 28), "last_class_day": date(2026, 12, 4), "name": "Fall 2026"}
    today = date(2026, 11, 24)
    assert bn.derive_term({}, [], set(), today, {}, last=last) == last
    assert bn.derive_term({"week1_monday": date(2026, 10, 5)}, [], set(), today, {}, last=last)["week1_monday"] == date(2026, 10, 5)
    assert bn.derive_term({}, [], set(), today, {})["week1_monday"] == date(2026, 11, 23)       # no schedule at all: this week


class NoNews(FakeCanvas):
    """Canvas answers, except for the announcements."""
    def get(self, path, params=None):
        if path == "announcements":
            raise urllib.error.HTTPError("https://canvas.test/announcements", 502, "bad gateway", {}, None)
        return super().get(path, params)


def test_announcements_that_cannot_be_read_are_not_reported_as_new_when_they_come_back(build):
    good = build(GOOD, canvas())
    partial = build(LATER, NoNews(planner=canvas().planner), prev=good)
    assert partial.warnings == ["没读到 Canvas：返回 HTTP 502"]                       # the tasks are fresh: no "old data" warning
    assert partial.data["state"]["announcements"] == good.data["state"]["announcements"]
    assert partial.data["state"]["data_at"] == LATER.isoformat()
    back = build(LATER + timedelta(hours=6), canvas(), prev=partial)
    assert "新公告" not in back.html


def with_a_deadline(**kw) -> FakeCanvas:
    """canvas() and an announcement that names a deadline: the page makes a to-do of it (source "announcement")."""
    c = canvas(**kw)
    c.announcements.append(announcement(91, 1001, "Homework news", "Homework 5 is due 12/2 at 11:59 pm.", GOOD - timedelta(hours=2)))
    return c


DEADLINE = "ann-91-1202"
NEWS_LOST = "公告没读到：待办里从公告读出的截止日期用的是上一次读到的，之后新发的公告这里还看不到"


def test_a_to_do_taken_from_an_announcement_stays_when_only_the_announcements_cannot_be_read(build):
    """The tasks were read, the announcements were not: the deadlines read out of announcements used to vanish for a build
    (from the page and from the state) and come back on the next good one."""
    good = build(GOOD, with_a_deadline())
    assert DEADLINE in good.states
    partial = build(GOOD, NoNews(planner=canvas().planner), prev=good)
    assert partial.states == good.states and rows(partial) == rows(good)
    assert "Homework 5 is due 12/2" in rows(partial)[DEADLINE]                         # the quote and the "please check" badge too
    assert partial.warnings == ["没读到 Canvas：返回 HTTP 502", NEWS_LOST]                 # said, not just there
    g, p = good.data["state"], partial.data["state"]
    assert p["tasks"] == g["tasks"] and p["detail"] == g["detail"]
    back = build(LATER, with_a_deadline(), prev=partial)
    assert 'id="changes"' not in back.html and back.states[DEADLINE] == good.states[DEADLINE]


def test_the_deadlines_go_on_through_a_second_build_without_announcements(build):
    good = build(GOOD, with_a_deadline())
    first = build(GOOD + timedelta(hours=3), NoNews(planner=canvas().planner), prev=good)
    second = build(LATER, NoNews(planner=canvas().planner), prev=first)
    assert DEADLINE in second.states and second.warnings[-1] == NEWS_LOST
    assert second.data["state"]["tasks"][DEADLINE] == good.data["state"]["tasks"][DEADLINE]


def test_nothing_is_said_when_there_is_no_deadline_to_carry(build):
    assert build(GOOD, NoNews(planner=canvas().planner)).warnings == ["没读到 Canvas：返回 HTTP 502"]                # a first run
    good = build(GOOD, canvas())                                                                                    # no deadline in it
    assert build(GOOD, NoNews(planner=canvas().planner), prev=good).warnings == ["没读到 Canvas：返回 HTTP 502"]


def test_a_carried_deadline_follows_the_rules_of_a_fresh_one(build):
    """Only while it is still ahead, and not on a day Canvas has a task of the same course (announcement_tasks drops both)."""
    good = build(GOOD, with_a_deadline())
    after = build(pt("2026-12-03 06:00"), NoNews(planner=canvas().planner), prev=good)
    assert DEADLINE not in after.states and after.warnings == ["没读到 Canvas：返回 HTTP 502"]
    covered = build(GOOD, NoNews(planner=[*canvas().planner, item(5, 1001, "Homework 5", pt("2026-12-02 23:59"))]), prev=good)
    assert DEADLINE not in covered.states and "canvas-assignment-5" in covered.states and len(covered.warnings) == 1


def test_the_announcements_warning_is_in_english_too(build):
    good = build(GOOD, with_a_deadline(), lang="en")
    partial = build(GOOD, NoNews(planner=canvas().planner), lang="en", prev=good)
    assert DEADLINE in partial.states
    assert [html.unescape(w) for w in partial.warnings][1:] == [
        "Couldn't read the announcements: the deadlines taken from announcements are from the last successful read, "
        "and newer announcements are not here yet"]
    assert not re.search(r"[一-鿿]", partial.html.split('<script type="application/json"')[0])


def test_a_state_entry_that_cannot_be_read_is_left_out_not_a_crash(build):
    good = build(GOOD, canvas())
    broken = json.loads(json.dumps(good.data["state"]))
    broken["tasks"]["canvas-assignment-1"].pop("due")
    broken["tasks"]["canvas-assignment-2"]["due"] = "tomorrow-ish"
    broken["data_at"] = "not a time"
    from purrfessor.i18n import T
    assert sn.data_time(broken, GOOD.tzinfo) is None
    got = sn.tasks_from_state(broken, GOOD.tzinfo, T("zh"))
    assert {x.id for x in got} == {"canvas-assignment-3", "canvas-assignment-4"}
