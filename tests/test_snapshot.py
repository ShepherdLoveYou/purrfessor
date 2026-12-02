"""Snapshots: what changed since the previous one, and the daily archive. 快照：变化对比与归档。"""
from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest
from conftest import FakeCanvas, announcement, item, parse, pt

from purrfessor import snapshot as sn
from purrfessor.model import Task, number

T0 = pt("2026-10-05 06:00")
T1 = pt("2026-10-05 12:00")


def test_diff_detects_every_kind_of_change(build):
    before = FakeCanvas(planner=[item(1, 1001, "Stays", pt("2026-10-09 23:59")),
                                 item(2, 1001, "Will submit", pt("2026-10-08 23:59")),
                                 item(3, 1002, "Will move", pt("2026-10-07 23:59")),
                                 item(4, 1002, "Will vanish", pt("2026-10-20 23:59"))])
    prev = build(T0, before)
    after = FakeCanvas(planner=[item(1, 1001, "Stays", pt("2026-10-09 23:59")),
                                item(2, 1001, "Will submit", pt("2026-10-08 23:59"), submitted=True),
                                item(3, 1002, "Will move", pt("2026-10-14 23:59")),
                                item(5, 1002, "Brand new", pt("2026-10-12 23:59"))],
                       announcements=[announcement(90, 1001, "Fresh news", "hello", T1 - timedelta(hours=1))])
    page = build(T1, after, prev=prev)
    assert 'id="changes"' in page.html
    for text in ["新作业", "Brand new", "已交", "Will submit", "截止改了", "Will move", "被撤下", "Will vanish",
                 "新公告", "Fresh news"]:
        assert text in page.html, text
    assert "Stays" not in page.html.split('id="changes"')[1].split("</section>")[0]


def test_no_prev_or_no_change_shows_no_changes_card(build):
    canvas = FakeCanvas(planner=[item(1, 1001, "Same", pt("2026-10-09 23:59"))])
    assert 'id="changes"' not in build(T0, canvas).html
    prev = build(T0, canvas)
    assert 'id="changes"' not in build(T1, canvas, prev=prev).html


def test_recurring_tasks_and_natural_expiry_are_not_reported(build):
    prev = build(pt("2026-10-02 06:00"), FakeCanvas(planner=[item(1, 1001, "Due today", pt("2026-10-02 23:59"), submitted=True)]))
    page = build(pt("2026-10-09 06:00"), FakeCanvas(), prev=prev)   # a week later: old recurring tasks expire, new ones appear
    body = page.html.split('id="changes"')[1] if 'id="changes"' in page.html else ""
    assert "Online homework" not in body and "Due today" not in body


def test_state_is_embedded_for_the_next_run(build):
    page = build(T0, FakeCanvas(planner=[item(7, 1001, "HW", pt("2026-10-09 23:59"))]))
    assert "canvas-assignment-7" in page.data["state"]["tasks"]
    assert page.data["state"]["classes"]


def test_diff_function_edge_cases():
    cur = {"generated": "2026-10-05T12:00:00-07:00", "tasks": {}, "announcements": {}, "classes": []}
    assert sn.diff(None, cur) == {}
    assert sn.diff({"generated": "x"}, cur) == {"since": "x"} or sn.diff({"generated": "x"}, cur) == {}


def test_archive_add_keeps_last_30_days(tmp_path):
    site = tmp_path / "today"
    (site / "archive").mkdir(parents=True)
    (site / "index.html").write_text("today")
    for d in ["2026-08-01", "2026-09-01", "2026-09-28"]:
        (site / "archive" / f"{d}.html").write_text(d)
    sn.add(site, "2026-10-05", keep=30)
    manifest = json.loads((site / "archive" / "index.json").read_text())
    assert manifest["dates"] == ["2026-10-05", "2026-09-28"]
    assert not (site / "archive" / "2026-08-01.html").exists()
    assert (site / "archive" / "2026-10-05.html").read_text() == "today"


def test_history_links_render(build):
    page = build(T1, archive=["2026-10-04", "2026-10-03"])
    assert "历史快照" in page.html and 'href="archive/2026-10-04.html"' in page.html


def test_ai_extracted_announcement_items_do_not_cause_false_changes():
    base = {"generated": "2026-10-05T12:00:00-07:00", "announcements": {"1": {"title": "x", "course": "TEST 101"}},
            "classes": [], "tasks": {"ann-1-1009": {"title": "Fill in survey", "course": "TEST 101",
                                                    "due": "2026-10-09T23:59:00-07:00", "done": False, "source": "announcement"}}}
    cur = {**base, "generated": "2026-10-05T18:00:00-07:00", "tasks": {}}    # this time the AI didn't extract it
    assert sn.diff(base, cur) == {"since": base["generated"]}


def test_snapshot_cli_add(tmp_path):
    (tmp_path / "index.html").write_text("page")
    sn.cli(["add", "--site-dir", str(tmp_path), "--date", "2026-10-05"])
    assert (tmp_path / "archive" / "2026-10-05.html").read_text() == "page"


# ---------------------------------------------------------------- a previous state that cannot be read

CUR = {"generated": "2026-10-05T12:00:00-07:00", "announcements": {}, "classes": ["TEST 101|lecture|Mon|10:00-10:50|"],
       "tasks": {"canvas-assignment-1": {"title": "Essay", "course": "TEST 101", "due": "2026-10-09T23:59:00-07:00", "done": False,
                                        "source": "Canvas", "graded": False, "score": None, "points": 10}}}
GOOD_ENTRY = {"title": "Old", "course": "TEST 101", "due": "2026-10-20T23:59:00-07:00", "done": False, "source": "Canvas"}
BAD_ENTRIES = {"no due": {k: v for k, v in GOOD_ENTRY.items() if k != "due"}, "a string": "oops", "nothing": None, "a list": [1, 2],
               "a number": 7, "due is a number": {**GOOD_ENTRY, "due": 5}, "no title": {k: v for k, v in GOOD_ENTRY.items() if k != "title"},
               "no course": {k: v for k, v in GOOD_ENTRY.items() if k != "course"}}


@pytest.mark.parametrize("bad", BAD_ENTRIES.values(), ids=BAD_ENTRIES.keys())
def test_diff_leaves_out_a_task_of_the_previous_state_it_cannot_read(bad):
    """tasks_from_state always said it leaves such an entry out; diff() right after it raised KeyError / AttributeError, and the
    build failed. The entry is left out of the comparison, and the rest is compared as before."""
    prev = {"generated": "2026-10-05T06:00:00-07:00", "announcements": {}, "classes": CUR["classes"],
            "tasks": {"canvas-assignment-9": bad, "canvas-assignment-1": {**CUR["tasks"]["canvas-assignment-1"], "due": "2026-10-08T23:59:00-07:00"}}}
    out = sn.diff(prev, CUR)
    assert [x["id"] for x in out["due_changed"]] == ["canvas-assignment-1"] and "removed" not in out and "new_tasks" not in out


def test_a_task_without_a_done_flag_is_not_done_and_a_withdrawn_one_is_reported():
    gone = {k: v for k, v in GOOD_ENTRY.items() if k != "done"}
    prev = {"generated": "2026-10-05T06:00:00-07:00", "announcements": {}, "classes": [], "tasks": {"canvas-assignment-9": gone}}
    assert [x["id"] for x in sn.diff(prev, {**CUR, "tasks": {}}).get("removed", [])] == ["canvas-assignment-9"]


@pytest.mark.parametrize("field,bad", [("tasks", "garbage"), ("tasks", [1]), ("tasks", None), ("announcements", [1, 2]),
                                       ("announcements", 5), ("classes", "garbage"), ("classes", [{"a": 1}, 5]), ("classes", None)])
def test_diff_survives_a_previous_state_with_a_field_of_the_wrong_kind(field, bad):
    prev = {"generated": "2026-10-05T06:00:00-07:00", "announcements": {}, "classes": [], "tasks": {}, field: bad}
    out = sn.diff(prev, CUR)
    assert out["since"] == prev["generated"] and out["new_tasks"][0]["id"] == "canvas-assignment-1"


def page_with_state(page, edit):
    """The page as a damaged or hand-edited one: `edit(state)` changes the state embedded in it."""
    m = re.search(r'(<script type="application/json" id="data">)(.*?)(</script>)', page.html, re.S)
    data = json.loads(m.group(2))
    edit(data["state"])
    return parse(page.html[:m.start(2)] + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + page.html[m.end(2):])


def test_a_build_goes_on_when_the_previous_page_has_a_task_entry_it_cannot_read(build):
    good = build(T0, FakeCanvas(planner=[item(1, 1001, "Stays", pt("2026-10-09 23:59")), item(2, 1001, "Other", pt("2026-10-10 23:59"))]))
    def damage(state):
        del state["tasks"]["canvas-assignment-2"]["due"]
        state["tasks"]["canvas-assignment-1"] = "oops"
    page = build(T1, FakeCanvas(planner=[item(1, 1001, "Stays", pt("2026-10-09 23:59")), item(2, 1001, "Other", pt("2026-10-10 23:59"))]),
                 prev=page_with_state(good, damage))
    assert page.state("canvas-assignment-1") == "soon" and page.state("canvas-assignment-2") == "soon"
    failed = build(T1, FakeCanvas(fail=503), prev=page_with_state(good, damage))      # and a build that falls back on it
    assert failed.state("canvas-assignment-1") is None and failed.state("canvas-assignment-2") is None   # both entries left out, nothing raised


@pytest.mark.parametrize("data", ["[]", '"x"', '{"state": []}', '{"state": "x"}', '{"state": null}', "{broken"])
def test_a_previous_page_whose_state_is_not_an_object_is_no_previous_page(tmp_path, data):
    f = tmp_path / "prev.html"
    f.write_text(f'<script type="application/json" id="data">{data}</script>', encoding="utf-8")
    assert sn.load_prev_state(str(f)) is None
    f.write_text('<script type="application/json" id="data">{"state": {"generated": "x"}}</script>', encoding="utf-8")
    assert sn.load_prev_state(str(f)) == {"generated": "x"}


def test_the_brief_check_survives_a_task_entry_that_is_not_a_task():
    prev = {"briefs": {"2026-10-04": {"priorities": ["a", "b", "c"]}}, "tasks": {"a": "oops", "b": {"source": "Canvas", "title": "B"}, "c": 5}}
    ev = sn.evaluate(prev, {"generated": "2026-10-05T12:00:00-07:00", "tasks": {}}, "2026-10-05")
    assert [i["outcome"] for i in ev["items"]] == ["unverifiable"] * 3          # no due time, no verdict: not "missed" either


# ---------------------------------------------------------------- points that are not numbers

@pytest.mark.parametrize("sent,wanted", [(10, 10), (12.5, 12.5), ("10", 10.0), (" 7.5 ", 7.5), ("ten", None), ("", None), (None, None), (True, None),
                                         (float("nan"), None), (float("inf"), None), ([1], None), ({"a": 1}, None)])
def test_points_are_a_number_or_nothing(sent, wanted):
    assert number(sent) == wanted
    assert Task(id="x", title="t", course="c", due=T0, url="", source="Canvas", points=sent).points == wanted


@pytest.mark.parametrize("points,shown", [("10", "10 分"), ("ten", None), (True, None)])
def test_a_school_that_sends_points_as_text_does_not_stop_the_build(build, points, shown):
    """points_possible = "10" raised "Unknown format code 'g' for object of type 'str'" and nothing was built."""
    page = build(T0, FakeCanvas(planner=[item(1, 1001, "HW", pt("2026-10-09 23:59"), points=points)]))
    row = re.search(r'data-id="canvas-assignment-1".*?</div></div></div>', page.html, re.S).group(0)
    assert page.state("canvas-assignment-1") == "soon" and (shown in row if shown else " 分 " not in row)
    assert page.data["state"]["tasks"]["canvas-assignment-1"]["points"] == (10.0 if shown else None)
