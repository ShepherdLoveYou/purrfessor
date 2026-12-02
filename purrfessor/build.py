"""Build the dashboard page. 生成页面。

  python -m purrfessor.build --config purrfessor.toml --out _build/index.html [--prev _prev/plain/index.html]

Environment: CANVAS_TOKEN (required for Canvas data), GEMINI_API_KEY (optional: translation, announcement reading,
the brief agent). The page is still generated when anything fails; the reason shows at the top.
环境变量：CANVAS_TOKEN（读 Canvas 必需）、GEMINI_API_KEY（可选：翻译、理解公告、今日简报）。任何一步失败页面照常生成。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

from . import agent as brief_agent
from . import banner, canvas, picture_card, themes
from .changelog import as_of, load_safe as load_changelog
from .config import Settings, load
from .enrich import enrich, parse_due
from .i18n import T
from .model import Task, elapsed
from .render import render
from .schedule import apply_notes, classes_on, classify, label, recurring_tasks
from .snapshot import (announcement_tasks_from_state, carry_memory, data_time, diff, had_canvas, load_prev_state,
                       load_schedule, make_state, schedule_entry, tasks_from_state)


DEFAULT_SECTION_PATTERN = r"^([A-Z]+)_(\w+?)_(\d{3})_(\d{2})([WSUF])"   # for a [banner] url given without a pattern


def make_canvas(S: Settings):
    """Factory kept separate so tests can swap in a fake Canvas."""
    return canvas.Canvas(S.canvas_url, os.environ.get("CANVAS_TOKEN", ""))


def strip_course_prefix(title: str, course: str) -> str:
    """'CS 005：Lab 0' → 'Lab 0' (the course is already shown as a badge)."""
    pattern = r"^\s*" + r"\s*".join(map(re.escape, course.split())) + r"\s*[:：\-–·|]?\s*"
    return re.sub(pattern, "", title, flags=re.I) or title


def apply_ai(ai: dict, tasks: list[Task], announcements: list[dict], tz) -> None:
    """Merge the Gemini result: translated titles (Chinese UI), announcement titles and summaries;
    AI-read deadlines replace the regex ones."""
    titles = {str(x.get("id")): x.get("title", "") for x in ai.get("tasks") or [] if isinstance(x, dict)}
    for t in tasks:
        t.translated = strip_course_prefix((titles.get(t.id) or "").strip(), t.course)
    by_id = {str(x.get("id")): x for x in ai.get("announcements") or [] if isinstance(x, dict)}
    for a in announcements:
        x = by_id.get(str(a["id"]))
        if not x:
            continue
        a["ai_title"], a["summary"] = str(x.get("title", "")), str(x.get("summary", ""))
        mentions = []
        for d in x.get("deadlines") or []:
            due = parse_due(str(d.get("due", "")), tz) if isinstance(d, dict) else None
            if due:
                mentions.append({"due": due, "what": str(d.get("what", ""))[:80], "quote": str(d.get("quote", ""))[:200]})
        a["mentions"] = mentions


def agent_deps(now: datetime, S: Settings, tasks: list[Task], classes: list[dict], announcements: list[dict],
               changes: dict, get, t: T) -> brief_agent.Deps:
    holidays = {str(h) for h in S.term.get("holidays", [])}
    overdue, pending, _ = classify(now, tasks, S.term)
    by_id = {x.id: x for x in overdue + pending}
    views = [{"id": x.id, "title": x.display_title, "course": x.course, "due": x.due.isoformat(), "points": x.points,
              "source": x.source, "state": "overdue" if x in overdue else "pending",
              "hours_left": round(elapsed(x.due, now).total_seconds() / 3600, 1)} for x in overdue + pending]

    def cls(day):
        return [{"course": c["course"], "kind": label(c, t), "where": c.get("where", ""),
                 "start": f"{c['start_dt']:%H:%M}", "end": f"{c['end_dt']:%H:%M}"}
                for c in classes_on(day, classes, holidays, S.tz)]
    anns = [{"id": str(a["id"]), "course": a["course"], "title": a.get("ai_title") or a["title"],
             "summary": a.get("summary") or a["preview"], "text": a.get("text", "")[:3000], "posted": a["when"].isoformat()}
            for a in announcements if a["when"] and a["when"] >= now - timedelta(days=10)]
    return brief_agent.Deps(now=now, name=S.name, school=S.school, language=S.language, tasks=views,
                            classes_today=cls(now.date()), classes_tomorrow=cls(now.date() + timedelta(days=1)),
                            announcements=anns, changes=changes,
                            details=lambda tid: canvas.details(get, by_id[tid]) if tid in by_id else "")


def class_meetings(S: Settings, sections: set, last: dict | None, canvas_read: bool, t: T, warnings: list
                   ) -> tuple[list[dict], list[dict], bool, dict | None]:
    """→ (class meetings, online sections, read from the registry?, the stored schedule that stands in, if one does).
    The registry is down sometimes (11/21: three builds in a row, 8 hours), and a build without its schedule dates the
    term from today: it said "Week 1 / 11" and hid the oldest overdue work. So a registry that cannot be read, or says
    nothing for sections Canvas lists, is replaced by what the last build read, with a warning that says when.
    Also when Canvas itself could not be read: no sections to ask for, the same schedule is still right. No stored
    schedule (a first run, an older state, another term): as before, the config's own classes only."""
    if not S.banner.get("url"):
        return [], [], False, None
    problem, timed, online = "", [], []
    if sections:
        try:
            timed, online = banner.classes(sections, S.banner["url"], banner.opener())
        except Exception as e:  # noqa: BLE001 - the registrar site is sometimes down
            problem = type(e).__name__
        else:
            if not (timed or online) and last and (last["timed"] or last["online"]):
                problem = "empty reply"         # Canvas lists sections, the registry knows none of them
    usable = last and (not sections or {s[3] for s in sections} <= last["terms"])      # not another term's schedule
    if usable and (problem or (not sections and not canvas_read)):
        if problem:
            warnings.append(t("warn_banner_reused", err=problem, when=t.stamp(last["at"].astimezone(S.tz))))
        return last["timed"], last["online"], True, last
    if problem:
        warnings.append(t("warn_banner", err=problem))
        return [], [], False, None
    return timed, online, bool(sections), None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the Purrfessor dashboard page")
    ap.add_argument("--config", default="purrfessor.toml")
    ap.add_argument("--out", default="_build/index.html")
    ap.add_argument("--now", help="debug: pretend it is this time (ISO 8601)")
    ap.add_argument("--prev", help="previous (decrypted) page, for 'since last update' and the agent's memory")
    ap.add_argument("--archive-dates", help='JSON {"dates": [...]} of snapshots already online')
    ap.add_argument("--archive-base", default="archive/")
    ap.add_argument("--home-url", default="", help="optional link back to a home page")
    ap.add_argument("--vendor-base", default="", help="where the page finds Tabler and FullCalendar on its own site, as an absolute "
                    "path ('/repo/today/vendor/'); empty = the pinned jsDelivr URLs")
    args = ap.parse_args(argv)
    if args.vendor_base and not re.match(r"/(?!/)|https://", args.vendor_base):
        ap.error("--vendor-base must be an absolute path ('/repo/today/vendor/') or an https URL: the archive pages are one "
                 "folder deeper, a relative path would be wrong for one of them")

    S = load(args.config)
    t = T(S.language)
    now = datetime.fromisoformat(args.now).astimezone(S.tz) if args.now else datetime.now(S.tz)
    warnings = [t(w) for w in S.warnings]
    # only a school preset knows its course-code format: without one, nothing below assumes any
    section_pattern = re.compile(S.banner["section_pattern"]) if S.banner.get("section_pattern") else None

    prev_state = load_prev_state(args.prev)         # what the last build knew: also what to fall back on
    client = make_canvas(S)
    courses, tasks, announcements, ai_model, grades, undated = [], [], [], "", [], []
    read_tasks = read_news = False                  # really read from Canvas in this build
    no_token = not os.environ.get("CANVAS_TOKEN")
    if not no_token:
        try:
            courses = client.get("courses", {"enrollment_state": "active", "include[]": ["sections", "total_scores"],
                                             "per_page": 100})
            tasks = canvas.tasks(client.get, now, S.courses, S.tz, S.canvas_url, t)
            read_tasks = True
            announcements = canvas.announcements(client.get, now, S.courses, courses, S.tz)
            read_news = True
            # announcements are always summarized in the UI language; titles are translated only for a Chinese UI
            ai = enrich(now, tasks if S.translate else [], announcements, S.language)
            if ai:
                apply_ai(ai, tasks, announcements, S.tz)
                ai_model = ai["model"]
            tasks += canvas.announcement_tasks(announcements, tasks, now, t)
            if S.on("grades") or S.on("undated"):
                try:
                    fetched = canvas.submissions(client.get, courses, section_pattern)   # one request per course, shared
                    if S.on("grades"):
                        grades = canvas.grades(fetched, S.courses)
                    canvas.attach_submissions(tasks, fetched, S.tz, scores=S.on("grades"))
                    if S.on("undated"):
                        undated = canvas.undated(fetched, S.courses, now, S.tz, S.canvas_url, t, S.undated_min_points,
                                                 {x.aid for x in tasks if x.aid})
                except Exception as e:  # noqa: BLE001 - grades and unscheduled work are optional
                    print(f"  · grades unavailable: {type(e).__name__}")
        except urllib.error.HTTPError as e:
            warnings.append(t("warn_token") if e.code == 401 else t("warn_http", code=e.code))
        except Exception as e:  # noqa: BLE001 - network trouble must not break the page
            warnings.append(t("warn_net", err=type(e).__name__))
    # Canvas could not be read, but the last build did: its tasks stand in (they are in the state anyway, so the next
    # comparison is with the real last data, not a list that looks as if everything was withdrawn and then came back)
    stale_at = data_time(prev_state, S.tz) if not read_tasks and had_canvas(prev_state) else None
    if no_token:        # the to-do list of the last read stands in (below): then this does not also say it is only the timetable
        warnings.append(t("warn_no_token" if stale_at is None else "warn_no_token_reused"))
    if stale_at:
        tasks = tasks_from_state(prev_state, S.tz, t)
        warnings.append(t("warn_canvas_reused", when=t.stamp(stale_at)))
    elif read_tasks and not read_news and prev_state:
        # the tasks were read but the announcements were not: the deadlines the last build took from announcements stand in
        # (without them the page and the state lose those rows for one build; the generic warning above says nothing of it)
        kept = announcement_tasks_from_state(prev_state, S.tz, t, tasks, now)
        if kept:
            tasks += kept
            warnings.append(t("warn_news_reused"))
    tasks += recurring_tasks(now, S.recurring, S.tz)

    sections = set()
    if S.banner.get("url"):
        sections = banner.enrolled_sections(courses, section_pattern or re.compile(DEFAULT_SECTION_PATTERN),
                                            S.banner.get("term_suffix", {}))
    timed, online, from_banner, stored = class_meetings(S, sections, load_schedule(prev_state), read_tasks, t, warnings)
    S.term = banner.derive_term(S.term, timed, sections, now.date(), S.banner.get("term_names", {}),
                                last=stored["term"] if stored else None)
    classes = apply_notes(timed, S.notes, t) + S.classes
    online = apply_notes(online, S.notes, t)

    schedule = prev_state["schedule"] if stored else (
        schedule_entry(timed, online, S.term, sections, now) if from_banner and (timed or online) else None)
    state = make_state(now, tasks, announcements, classes, schedule=schedule, data_at=stale_at,
                       canvas_read=read_tasks or stale_at is not None)
    if not read_news and prev_state and prev_state.get("announcements"):
        state["announcements"] = prev_state["announcements"]       # not "new" again when Canvas is back
    changes = diff(prev_state, state)
    kinds = [k for k in changes if k != "since"]
    print(f"  · snapshot: {'no previous one' if not prev_state else ', '.join(kinds) if kinds else 'unchanged'}")

    today = now.date().isoformat()
    brief, brief_info = None, "disabled"
    if S.on("agent") and stale_at:
        brief_info = "skipped (Canvas data is from an earlier build)"       # a brief of old tasks would read as today's
    elif S.on("agent"):
        memory = carry_memory(prev_state, state, today)
        deps = agent_deps(now, S, tasks, classes, announcements, changes, client.get, t)
        deps.feedback = {"lessons": memory["lessons"], "evaluations": memory["feedback"]}
        deps.grades = grades
        brief, brief_info = brief_agent.run_brief(deps)
    state.update(carry_memory(prev_state, state, today, brief))
    last = state["feedback"][-1] if state["feedback"] else None
    print(f"  · brief: {brief_info}")
    print(f"  · memory: {len(state['lessons'])} lessons" + (
        f"; {last['brief_date']} follow-through: done {last['done']} · missed {last['missed']} · open {last['open']}"
        if last else ""))

    changelog = load_changelog() if S.on("whatsnew") else []
    if args.now:
        changelog = as_of(changelog, now.date())             # a page built for a day in the past knows only the versions of its day
    print(f"  · changelog: {len(changelog)} versions" + (f", the page is v{changelog[0].version}" if changelog else ""))

    archive = []
    if args.archive_dates and Path(args.archive_dates).exists():
        archive = [d for d in json.loads(Path(args.archive_dates).read_text()).get("dates", []) if d != today]
    look = themes.prepare(S, t)
    card = picture_card.prepare(S, t, look)
    warnings += look.problems + card.problems    # already translated, and last: nothing earlier moves
    print(f"  · look: {look.log} · picture card: {card.log}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(now, S, classes, online, tasks, announcements, warnings, ai_model, brief=brief,
                          changes=changes, state=state, archive=archive, archive_base=args.archive_base,
                          grades=grades, undated=undated, home_url=args.home_url, from_banner=from_banner,
                          vendor_base=args.vendor_base, changelog=changelog, look=look, card=card),
                   encoding="utf-8")
    count = lambda src: sum(x.source == src for x in tasks)  # noqa: E731
    print(f"✓ {out} · {S.school} · {S.language} · Canvas {count('Canvas')} · from announcements {count('announcement')}"
          f" · recurring {len(tasks) - count('Canvas') - count('announcement')} · announcements {len(announcements)}"
          f" · class meetings {len(timed)} + online {len(online)} · no due date {len(undated)}"
          + (f" · AI {ai_model}" if ai_model else "")
          + "".join(f"\n  ⚠ {w}" for w in warnings))


if __name__ == "__main__":
    main()
