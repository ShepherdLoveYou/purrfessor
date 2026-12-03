"""HTML rendering with Tabler (UI kit) + FullCalendar (timetable); the page shell is templates/page.html.
页面渲染：Tabler（UI 套件）+ FullCalendar（课程表）；外壳在 templates/page.html。All text comes from i18n.
"""
from __future__ import annotations

import base64
import html
import json
import re
import urllib.parse
from datetime import date, datetime, timedelta
from pathlib import Path

from . import picture_card, themes
from .i18n import JS, T
from .changelog import Release
from .icons import ICONS
from .vendor import head_tags
from .model import Task, as_date, elapsed, half_up
from .schedule import classes_on, classify, label, week_number

PKG = Path(__file__).resolve().parent
TEMPLATE = PKG / "templates" / "page.html"
CAT = PKG / "assets" / "cat.jpg"
LOGO = PKG / "assets" / "logo.svg"

# Tabler color names; one per course, shared by badges and the calendar (which needs real hex values)
COLORS = ["blue", "pink", "teal", "orange", "purple", "green", "indigo", "red", "cyan", "yellow", "lime", "azure"]
HEX = {"blue": "#066fd1", "pink": "#d6336c", "teal": "#0ca678", "orange": "#f76707", "purple": "#ae3ec9",
       "green": "#2fb344", "indigo": "#4263eb", "red": "#d63939", "cyan": "#17a2b8", "yellow": "#f59f00",
       "lime": "#74b816", "azure": "#4299e1", "secondary": "#667382"}
FRESH_HOURS = 8       # the data time under the header turns amber when the page's data is older than this
URGENCY_BADGE = {"u-over": "bg-red-lt", "u-24": "bg-red-lt", "u-72": "bg-orange-lt", "u-week": "bg-blue-lt",
                 "u-later": "bg-secondary-lt"}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def svg_icon(name: str, cls: str = "") -> str:
    """An inline icon (Tabler Icons, see icons.py; the page's CSS, svg.ti, sizes and draws it like the font glyph it replaced).
    An unknown name is a KeyError at build time, so a typo cannot reach the page. 内联图标；名字写错会在生成页面时直接报错。"""
    if name not in ICONS:
        raise KeyError(f"no icon called {name!r}: add it where it is used and run scripts/gen_icons.py")
    return f'<svg class="ti ti-{name}{" " + cls if cls else ""}" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def icon(name: str, cls: str = "") -> str:
    """svg_icon for a call in the code: the name has to be a string literal, because scripts/gen_icons.py (and
    tests/test_icons.py) find the icons the page needs by reading the code. A name that is only known at run time goes through
    svg_icon, and has to be found some other way (the page template's {{icon:name}} is). 写在代码里的图标：名字必须是字符串字面量。"""
    return svg_icon(name, cls)


def fill(template: str, values: dict[str, str]) -> str:
    """The page template with its {{NAME}} and {{icon:name}} placeholders filled in ONE pass: what goes in is never searched for
    placeholders again. (A chain of .replace() read the body for {{DATA}}, so a Canvas title that said {{DATA}} became the JSON blob, whose "<"
    is not escaped, and every other title in it became live markup.) A placeholder without a value is a KeyError at build time.
    页面模板的占位符一次填完：填进去的文字不会再被当成占位符（以前链式 replace 会让标题里的 {{DATA}} 变成 JSON，别的标题就成了标签）。"""
    def one(m: re.Match) -> str:
        key = m.group(1)
        return svg_icon(key[5:]) if key.startswith("icon:") else values[key]
    return re.sub(r"\{\{(icon:[a-z0-9-]+|[A-Z_]+)\}\}", one, template)


def same_words(s: str) -> str:
    """'Lab 1：Hello, World' and 'Lab 1: Hello, World' are the same title — no need to show the original."""
    return re.sub(r"[\W_]+", "", s.casefold())


def shorten(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n].rstrip() + "…"


def course_colors(names) -> dict[str, str]:
    return {n: COLORS[i % len(COLORS)] for i, n in enumerate(sorted(set(names)))}


def urgency(delta: timedelta) -> str:
    s = delta.total_seconds()
    return "u-over" if s < 0 else "u-24" if s < 86400 else "u-72" if s < 3 * 86400 else "u-week" if s < 7 * 86400 else "u-later"


def course_badge(course: str, colors: dict) -> str:
    return f'<span class="badge bg-{colors.get(course, "secondary")}-lt">{esc(course)}</span>'


def link(text: str, url: str, cls: str = "text-reset") -> str:
    return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>' if url else esc(text)


def link_badge(inner: str, url: str, color: str) -> str:
    """A small badge that opens `url` (plain badge when there is none). `inner` is trusted HTML."""
    return (f'<a class="badge {color}" href="{esc(url)}" target="_blank" rel="noopener">{inner}</a>' if url
            else f'<span class="badge {color}">{inner}</span>')


def where_html(c: dict, t: T) -> str:
    where, url = c.get("where", ""), c.get("link", "")
    if where.startswith("http"):
        where, url = "", where
    parts = [f'{icon("map-pin")} {esc(where)}'] if where else []
    if url:
        parts.append(f'<a href="{esc(url)}" target="_blank" rel="noopener">{icon("video")} '
                     f'{t("zoom") if "zoom" in url else t("link")}</a>')
    return " · ".join(parts)


def class_note(c: dict, t: T) -> str:
    who = ""
    if c.get("teacher"):
        who = f'{t("ta") if c.get("type") in ("discussion", "lab") else t("instructor")} {c["teacher"]}'
    return " · ".join(x for x in (who, c.get("note", "")) if x)


# ---------------------------------------------------------------- pieces

def expandable(text: str, cls: str = "") -> str:
    """Text clamped to a few lines; a tap, or Enter / Space on the keyboard, shows the rest (the page script toggles .open).
    It is a button only when the clamp really cuts something off, which depends on the screen: the script then adds
    tabindex, role and aria-expanded (and the class .cut), so short notes are not tab stops that do nothing."""
    return f'<div class="text-secondary small {cls} preview">{esc(text)}</div>'


def group_header(fmt: str, n: int, key: str, cls: str = "") -> str:
    """A heading of the to-do list. `fmt` is plain text with {n} where the count goes: the page script writes the new
    count into it when a row moves to another group, and hides the heading at 0."""
    text, hidden, cls = fmt.replace("{n}", str(n)), "" if n else " hidden", f"list-group-header {cls}".strip()
    return f'<div class="{cls}" data-group="{esc(key)}" data-fmt="{esc(fmt)}"{hidden}>{esc(text)}</div>'


def task_html(task: Task, now: datetime, colors: dict, t: T, state: str = "") -> str:
    color = colors.get(task.course, "secondary")
    # What the row says about when: the day heading above a "soon" row already says the day, so only the time; every other
    # row has no such heading ("overdue", "later", "done"), so it gets the date ("10/5 Mon 12:30", not "Monday 12:30").
    when = f"{task.due:%H:%M}" if state == "soon" else t.when(task.due)
    if state == "soon" and not task.manual:     # if its time passes while the page is open the script moves the row to "overdue": with the date
        when = f'<span class="when" data-full="{esc(t.when(task.due))}">{when}</span>'
    text = [esc(task.source if task.manual and task.source != "announcement" else t.kind(task.kind))]
    if task.points:
        text.append(esc(t("pts", p=f"{task.points:g}")))
    text.append(when)
    meta = course_badge(task.course, colors) + f'<span>{" · ".join(text)}</span>'     # no text node starts with a "·"
    if task.check:         # a date a program or the AI read from an announcement: the warning is not part of the clamped quote
        meta += f'<span class="badge bg-yellow-lt">{icon("calendar-question")} {esc(task.check)}</span>'
    if task.feedback:      # the comment itself stays on Canvas: the badge only links to where it is
        meta += link_badge(f'{icon("message-dots")} {t("has_feedback")}', task.url, "bg-blue-lt")
    # the weekly homework is the same title every week: the name a screen reader says carries the course and the due date too
    name = t("tick_title", title=task.display_title, course=task.course, when=t.when(task.due))
    lead = (f'<label class="tick-hit"><input class="form-check-input m-0 tick" type="checkbox" data-key="{esc(task.id)}" '
            f'aria-label="{esc(name)}"></label>' if task.manual or not task.done
            else f'<span class="status-dot status-{"green" if task.done else color} d-block" aria-hidden="true"></span>')
    original = (f'<div class="text-secondary small original">{esc(task.title)}</div>'
                if task.translated and same_words(task.translated) != same_words(task.title) else "")
    note = expandable(task.note, "mt-1 preview-2") if task.note else ""       # a long quote from an announcement: two lines, tap for the rest
    window = task.late_window(now)           # past the due time but Canvas still takes the work
    if task.done:
        badge = f'<span class="badge bg-green-lt cd-done">{icon("check")} {t("submitted")}</span>'
    elif window and task.due <= now:
        badge = f'<span class="badge bg-orange-lt cd">{esc(t("late_open", t=t.countdown(elapsed(window, now))))}</span>'
    else:
        badge = f'<span class="badge {URGENCY_BADGE[urgency(elapsed(task.due, now))]} cd">{esc(t.countdown(elapsed(task.due, now)))}</span>'
    lock = f' data-lock="{window.isoformat()}"' if window else ""
    late = " late" if window and task.due <= now and not task.done else ""      # the wide "Still open · 6d 20h" badge: under the title on a phone
    manual = ' data-manual="1"' if task.manual else ""     # not on Canvas: the page script never calls it overdue
    lock_note = (f'<div class="text-secondary small mt-1 lock-note">{icon("lock-open")} '
                 f'{esc(t("late_until", when=t.when(window)))}</div>' if window else "")
    return (f'<div class="list-group-item task{" done" if task.done else ""}{late}" data-due="{task.due.isoformat()}" '
            f'data-id="{esc(task.id)}" data-state="{state}"{lock}{manual}>'
            f'<div class="row align-items-center g-3"><div class="col-auto">{lead}</div>'
            f'<div class="col min-w-0"><div class="fw-medium title">{link(task.display_title, task.url)}</div>{original}'
            f'<div class="text-secondary small mt-1 d-flex flex-wrap gap-2 align-items-center">{meta}</div>'
            f'{note}{lock_note}</div><div class="col-auto">{badge}</div></div></div>')


UNDATED_SHOWN, UNDATED_PER_COURSE = 8, 3      # at most 8 rows, and no course (31 placeholders…) fills them alone


def undated_row(u: dict, colors: dict, t: T) -> str:
    """Work with no due date: no tick box and no countdown (it is not a deadline); a date found in the
    description is shown as a hint to check, never as a fact."""
    pts = t("pts", p=f"{u['points']:g}")
    hints = "".join(f'<div class="text-secondary small mt-1">{icon("calendar-question")} '
                    f'{esc(t("undated_hint", when=t.when(h["due"]), quote=shorten(h["quote"], 140)))}</div>' for h in u["hints"])
    return (f'<div class="list-group-item undated-item"><div class="fw-medium title">{link(u["title"], u["url"])}</div>'
            f'<div class="text-secondary small mt-1 d-flex flex-wrap gap-2 align-items-center">'
            f'{" · ".join([course_badge(u["course"], colors), pts, t("no_due")])}</div>{hints}</div>')


def undated_html(items: list[dict], colors: dict, t: T, min_points: float) -> str:
    """Collapsed list inside the to-do card: biggest points first, the same course at most UNDATED_PER_COURSE times,
    UNDATED_SHOWN rows in all, then "+N more"."""
    if not items:
        return ""
    shown, per_course = [], {}
    for u in items:
        if len(shown) < UNDATED_SHOWN and per_course.get(u["course"], 0) < UNDATED_PER_COURSE:
            shown.append(u)
            per_course[u["course"]] = per_course.get(u["course"], 0) + 1
    rows = "".join(undated_row(u, colors, t) for u in shown)
    if len(items) > len(shown):
        rows += f'<div class="list-group-item text-secondary small">{t("undated_more", n=len(items) - len(shown))}</div>'
    return (f'<details class="card-footer" id="undated"><summary class="text-primary fw-medium">{t("undated_n", n=len(items))}'
            f'</summary><div class="text-secondary small mt-2">{esc(t("undated_help", pts=f"{min_points:g}"))}</div>'
            f'<div class="list-group list-group-flush mt-2">{rows}</div></details>')


def class_html(c: dict, colors: dict, t: T) -> str:
    warn = (f' <a class="badge bg-orange-lt" href="{esc(c["warn_url"])}" target="_blank" rel="noopener">'
            f'{icon("alert-triangle")} {t("maybe_cancelled")}</a>' if c.get("warn_url") else "")
    note = class_note(c, t)
    return (f'<div class="list-group-item cls" data-start="{c["start_dt"].isoformat()}" data-end="{c["end_dt"].isoformat()}">'
            f'<div class="row align-items-center g-3">'
            f'<div class="col-auto text-center time-col"><div class="fw-bold">{c["start_dt"]:%H:%M}</div>'
            f'<div class="text-secondary small">{c["end_dt"]:%H:%M}</div></div>'
            f'<div class="col-auto"><span class="status-dot status-{colors.get(c["course"], "secondary")} d-block" aria-hidden="true"></span></div>'
            f'<div class="col min-w-0"><div class="fw-medium">{course_badge(c["course"], colors)} {esc(label(c, t))}{warn}</div>'
            f'<div class="text-secondary small mt-1">{where_html(c, t)}{" · " + esc(note) if note else ""}</div></div>'
            f'<div class="col-auto"><span class="badge bg-secondary-lt cd"></span></div></div></div>')


def stat_card(glyph: str, color: str, value: int, label_: str, href: str, key: str = "") -> str:
    # the counters the script updates are polite live regions (they change when a task is ticked or its time passes);
    # not inline: a nested same-type quote is a syntax error before Python 3.12
    stat = f' data-stat="{key}" aria-live="polite" aria-atomic="true"' if key else ""
    return (f'<div class="col-6 col-lg-3"><a class="card card-sm card-link text-reset" href="{href}"><div class="card-body">'
            f'<div class="row align-items-center"><div class="col-auto"><span class="bg-{color} text-white avatar">'
            f'{glyph}</span></div><div class="col"><div class="h1 mb-0 lh-1"{stat}>{value}</div>'
            f'<div class="text-secondary small">{esc(label_)}</div></div></div></div></a></div>')


def next_card(id_: str, label_: str, glyph: str, t: T) -> str:
    return (f'<div class="col-md-6"><div class="card next" id="{id_}"><div class="card-status-start"></div>'
            f'<div class="card-body"><div class="subheader">{glyph} {esc(label_)}</div>'
            f'<div class="h1 my-2 next-big">—</div><div class="fw-medium next-title">{t("loading")}</div>'
            f'<div class="text-secondary small next-meta"></div></div></div></div>')


def meme_card(now: datetime, t: T, tz, slot: bool = False) -> tuple[str, dict]:
    """The wizard-cat meme: whole weeks since Jan 1 00:00 in the school's time zone; caption in the UI language. `slot` = the picture card
    shares this place with it (a theme chooses which one shows): its column gets an id for the style rule that hides it in the card's themes.
    Without it the markup is, byte for byte, what it has always been."""
    if not CAT.exists():
        return "", {}
    start, nxt = datetime(now.year, 1, 1, tzinfo=tz), datetime(now.year + 1, 1, 1, tzinfo=tz)
    gone = elapsed(now, start).total_seconds()
    weeks, days = int(gone // (7 * 86400)), int(gone % (7 * 86400) // 86400)
    pct = gone / elapsed(nxt, start).total_seconds() * 100
    img = "data:image/jpeg;base64," + base64.b64encode(CAT.read_bytes()).decode()
    line1 = esc(t("meme_line1", year="\x00")).replace("\x00", f'<span class="meme-year">{now.year}</span>')
    line2 = esc(t("meme_line2", n="\x00")).replace("\x00", f'<span class="meme-num">{weeks}</span>')
    wrap = '<div class="col-12" id="meme-col">' if slot else '<div class="col-12">'
    card = (f'{wrap}<div class="card"><div class="card-body">'
            f'<div class="meme meme-{t.lang} mx-auto" style="--cat:url({img})" role="img" id="meme" '
            f'aria-label="{esc(t("meme_alt", year=now.year, n=weeks))}">'
            f'<div class="meme-cap" aria-hidden="true"><div>{line1}</div><div>{line2}</div></div></div>'
            f'<div class="meme-foot mx-auto mt-3"><div class="d-flex justify-content-between text-secondary small mb-1">'
            f'<span class="meme-elapsed">{esc(t("meme_elapsed", w=weeks, d=days, year=now.year))}</span>'
            f'<span>{t("meme_progress")} <b class="meme-pct text-body">{pct:.1f}%</b></span></div>'
            f'<div class="progress progress-sm" role="progressbar" aria-label="{esc(t("meme_progress"))}" aria-valuenow="{pct:.1f}" '
            f'aria-valuemin="0" aria-valuemax="100"><div class="progress-bar meme-bar" style="width:{pct:.2f}%"></div></div></div>'
            f'</div></div></div>')
    return card, {"year": now.year, "start": int(start.timestamp() * 1000), "next": int(nxt.timestamp() * 1000)}


def calendar_payload(today: date, term: dict, classes: list[dict], tasks: list[Task], colors: dict,
                     holidays: set[str], tz, t: T) -> dict:
    """FullCalendar data: every class meeting this term (holidays excluded) + deadlines in the all-day row.
    Saturday and Sunday are hidden unless a class meets then or a deadline falls on one in the next two weeks."""
    start = as_date(term["week1_monday"]) - timedelta(days=7)
    end = as_date(term.get("last_class_day", today + timedelta(days=90))) + timedelta(days=14)
    events, hours, weekend = [], [], False
    day = start
    while day <= end:
        for c in classes_on(day, classes, holidays, tz):
            events.append({"title": f"{c['course']} {label(c, t)}", "start": c["start_dt"].isoformat(),
                           "end": c["end_dt"].isoformat(), "color": HEX[colors.get(c["course"], "secondary")]})
            hours += [c["start_dt"].hour, c["end_dt"].hour + (1 if c["end_dt"].minute else 0)]
            weekend |= day.weekday() >= 5
        day += timedelta(days=1)
    shown = today - timedelta(days=today.weekday()), today + timedelta(days=14)     # this week and the next two
    for x in tasks:
        if not x.done:
            events.append({"title": f"{x.due:%H:%M} {x.course} {x.display_title}", "start": x.due.date().isoformat(),
                           "allDay": True, "url": x.url, "classNames": ["deadline"],
                           "color": HEX[colors.get(x.course, "secondary")]})
            # a Saturday or Sunday deadline in the weeks the calendar opens on needs those columns too (a far-off one
            # does not: it would keep seven columns for the whole term)
            weekend |= x.due.weekday() >= 5 and shown[0] <= x.due.date() <= shown[1]
    lo, hi = (min(hours), max(hours)) if hours else (8, 18)
    return {"events": events, "slotMinTime": f"{max(lo - 1, 0):02d}:00:00", "slotMaxTime": f"{min(hi + 1, 24):02d}:00:00",
            "hiddenDays": [] if weekend else [0, 6]}


def brief_card(brief, tasks: list[Task], colors: dict, memory: dict, t: T) -> str:
    """The agent's brief. Every task id it references has been validated."""
    by_id = {x.id: x for x in tasks}
    pri = "".join(
        f'<div class="list-group-item"><div class="row g-3 align-items-start">'
        f'<div class="col-auto"><span class="brief-num">{i}</span></div><div class="col min-w-0">'
        f'<div class="fw-medium d-flex flex-wrap align-items-center gap-2">{course_badge(by_id[p.task_id].course, colors)}'
        f'<span>{link(by_id[p.task_id].display_title, by_id[p.task_id].url)}</span></div>'
        f'<div class="text-secondary mt-2">{esc(p.why)}</div>'
        f'<div class="brief-step mt-2">{icon("arrow-right")}<span>{esc(p.first_step)}</span></div>'
        f'</div></div></div>' for i, p in enumerate(brief.priorities, 1) if p.task_id in by_id)
    lessons = "".join(f'<div class="list-group-item"><div class="brief-step">{icon("bulb")}'
                      f'<span>{esc(x)}</span></div></div>' for x in memory.get("lessons", []))
    last = (memory.get("feedback") or [None])[-1]
    follow = ""
    if last and last.get("items"):
        text = t("brief_follow", n=len(last["items"]), day=t.md(date.fromisoformat(last["brief_date"])),
                 done=last["done"], missed=last["missed"], open=last["open"])
        if last.get("unverifiable"):
            text += t("brief_follow_unv", n=last["unverifiable"])
        follow = f'<div class="list-group-item text-secondary small">{icon("checklist", "me-1")}{esc(text)}</div>'
    risks = "".join(f'<div class="alert alert-warning mb-2">{icon("alert-triangle", "me-1")}{esc(r)}</div>'
                    for r in brief.risks)
    groups = ""
    if pri:
        groups += f'<div class="brief-section">{icon("target")}{t("brief_first")}</div>{pri}'
    if lessons or follow:
        groups += f'<div class="brief-section">{icon("bulb")}{t("brief_lessons")}</div>{follow}{lessons}'
    return (f'<div class="col-12"><section id="brief" class="card" aria-labelledby="brief-title"><div class="card-header">'
            f'<h2 class="card-title" id="brief-title">{icon("compass", "me-1")}{t("brief")}</h2>'
            f'<div class="card-actions"><span class="badge bg-purple-lt">{t("brief_badge")}</span></div></div>'
            f'<div class="card-body"><p class="brief-headline">{esc(brief.headline)}</p></div>'
            + (f'<div class="list-group list-group-flush">{groups}</div>' if groups else "")
            + (f'<div class="card-body">{risks}</div>' if risks else "")
            + (f'<div class="card-footer text-secondary">{icon("history", "me-1")}{esc(brief.changes)}</div>'
               if brief.changes else "")
            + '</section></div>')


def grade_html(x: dict, t: T) -> str:
    """' · 144/150' (and the old score when a grade changed) for a newly graded task; nothing if no score is shown."""
    if x.get("score") is None:
        return ""
    text = f'{x["score"]:g}/{x["points"]:g}' if x.get("points") else f'{x["score"]:g}'
    if x.get("old_score") is not None:
        text += " " + t("ch_graded_was", old=f'{x["old_score"]:g}')
    return f' · <b>{esc(text)}</b>'


GRADED_SHOWN = 5       # grades are often posted in bulk (a term of 1-point participation): list the biggest, fold the rest


def changes_card(changes: dict, colors: dict, t: T) -> str:
    """What changed since the last snapshot — computed by code, not by the AI."""
    if not changes:
        return ""
    def when(iso):
        return t.when(datetime.fromisoformat(iso))
    rows = []
    for x in changes.get("new_tasks", []):
        rows.append((icon("plus"), "green", t("ch_new"), f'{course_badge(x["course"], colors)} {esc(x["title"])} · {esc(t("due_on", when=when(x["due"])))}'))
    for x in changes.get("completed", []):
        rows.append((icon("check"), "green", t("ch_done"), f'{course_badge(x["course"], colors)} {esc(x["title"])}'))
    for x in changes.get("due_changed", []):
        rows.append((icon("calendar-event"), "orange", t("ch_due"),
                     f'{course_badge(x["course"], colors)} {esc(x["title"])} · {esc(when(x["old_due"]))} → <b>{esc(when(x["due"]))}</b>'))
    graded = sorted(changes.get("graded", []), key=lambda x: (-(x.get("points") or 0), x["course"], x["title"]))
    for x in graded[:GRADED_SHOWN]:
        rows.append((icon("award"), "green", t("ch_graded"), f'{course_badge(x["course"], colors)} {esc(x["title"])}{grade_html(x, t)}'))
    if len(graded) > GRADED_SHOWN:
        rows.append((icon("award"), "green", t("ch_graded"), esc(t("ch_graded_more", n=len(graded) - GRADED_SHOWN))))
    for x in changes.get("removed", []):
        rows.append((icon("trash"), "secondary", t("ch_removed"), f'{course_badge(x["course"], colors)} {esc(x["title"])}'))
    for a in changes.get("new_announcements", []):
        rows.append((icon("speakerphone"), "blue", t("ch_news"), f'{course_badge(a["course"], colors)} {esc(a["title"])}'))
    for c in changes.get("classes_added", []):
        rows.append((icon("calendar-plus"), "orange", t("ch_class_add"), esc(c.replace("|", " · "))))
    for c in changes.get("classes_removed", []):
        rows.append((icon("calendar-minus"), "orange", t("ch_class_del"), esc(c.replace("|", " · "))))
    if not rows:
        return ""
    since = t("changes_since", when=when(changes["since"])) if changes.get("since") else ""
    items = "".join(f'<div class="list-group-item py-2"><div class="row g-2 align-items-center"><div class="col-auto">'
                    f'<span class="badge bg-{c}-lt">{g} {esc(lbl)}</span></div>'
                    f'<div class="col min-w-0 small">{body}</div></div></div>' for g, c, lbl, body in rows)
    return (f'<div class="col-12"><section id="changes" class="card" aria-labelledby="changes-title"><div class="card-header"><h2 class="card-title" id="changes-title">'
            f'{icon("arrows-diff", "me-1")}{t("changes")}</h2><div class="card-actions card-note text-secondary small">'
            f'{esc(since)}</div></div><div class="list-group list-group-flush">{items}</div></section></div>')


def below_100(pct: float) -> float:
    """Canvas's total, which has two decimals, printed with one: below 100 it must not print as "100.0" (99.96 reads 99.9).
    The rate has the same rule, decided by the points (see grades_card)."""
    return min(pct, 99.9) if pct < 100 else pct


def one_decimal(pct: float) -> str:
    """A grade or a rate with one decimal, a tie rounded up (Canvas's 98.25 is "98.3", as it is when a student rounds it)."""
    return f"{half_up(pct):.1f}"


def grades_card(grades: list[dict], colors: dict, t: T) -> str:
    """One row per course: course and missing / late flags on top, then the grade Canvas shows and the rate on graded
    work (one decimal each), with a thin bar for that rate and the points under it. On a phone a row is about 107 px, at any width from 320 up:
    the labels are short and never wrap, so the value always sits beside its label."""
    if not grades:
        return ""
    rows = []
    for g in grades:
        cur = (f'<span class="h3 mb-0">{one_decimal(below_100(g["current"]))}%</span>' if g["current"] is not None
               else f'<span class="text-secondary">{t("grade_hidden")}</span>')
        rate, bar = f'<span class="text-secondary">{t("grade_none")}</span>', ""
        if g["rate"] is not None:
            pct = min(g["rate"], 99.9) if g["earned"] < g["possible"] else g["rate"]     # 1459.25/1460 is not "100%"
            points = {"earned": f"{g['earned']:g}", "possible": f"{g['possible']:g}", "n": g["graded"]}
            label = t("grade_rate_val", rate=one_decimal(pct), **points)
            detail = t("grade_rate_detail", **points)
            rate = f'<span class="h3 mb-0">{one_decimal(pct)}%</span>'
            bar = (f'<div class="col-12 order-sm-2"><div class="progress progress-sm" role="progressbar" aria-label="{esc(label)}" '
                   f'aria-valuenow="{min(pct, 100):.1f}" aria-valuemin="0" aria-valuemax="100">'      # extra credit: the text says 105, the bar is full
                   f'<div class="progress-bar" style="width:{min(pct, 100):.1f}%"></div></div>'
                   f'<div class="text-secondary small mt-1">{esc(detail)}</div></div>')
        flags = ((f'<span class="badge bg-red-lt">{t("missing_n", n=g["missing"])}</span> ' if g["missing"] else "")
                 + (f'<span class="badge bg-orange-lt">{t("late_n", n=g["late"])}</span>' if g["late"] else "")
                 or f'<span class="badge bg-green-lt">{t("no_missing")}</span>')
        rows.append(f'<div class="list-group-item grade-row"><div class="row g-2 align-items-center">'
                    f'<div class="col-auto col-sm-3">{course_badge(g["course"], colors)}</div>'
                    f'<div class="col text-end col-sm-2 order-sm-1">{flags}</div>'
                    f'<div class="w-100 d-sm-none mt-0"></div>'                  # a phone: the grade and the rate start the second line
                    f'<div class="col-6 col-sm-3 d-flex align-items-baseline column-gap-2">'
                    f'<span class="text-secondary small text-nowrap">{t("grade_total")}</span>{cur}</div>'
                    f'<div class="col-6 col-sm-4 d-flex align-items-baseline column-gap-2">'
                    f'<span class="text-secondary small text-nowrap">{t("grade_rate")}</span>{rate}</div>'
                    f'{bar}</div></div>')
    return (f'<div class="col-12"><section id="grades" class="card" aria-labelledby="grades-title"><div class="card-header"><h2 class="card-title" id="grades-title">'
            f'{icon("chart-bar", "me-1")}{t("grades")}</h2><div class="card-actions card-note text-secondary small">'
            f'{t("grades_aside")}</div></div><div class="list-group list-group-flush">{"".join(rows)}</div></section></div>')


# ---------------------------------------------------------------- what's new

WHATSNEW_DAYS = 14      # a version is "new" for a device that has not seen it for this many days after the day it went live
FRESH_SHOWN = 3         # the panel names at most this many entries of the newest version, and counts the rest
HISTORY_SHOWN = 12      # the history: the newest 12 versions
TAG_BADGE = {"new": "bg-green-lt", "fix": "bg-orange-lt", "tweak": "bg-blue-lt", "infra": "bg-secondary-lt"}


def whatsnew_card(releases: list[Release], built: date, t: T) -> str:
    """The changelog (an <aside>, not a <section>: the nav's scroll tracking watches section[id]). Always one quiet line, built
    that way for everybody: the title, the page's version, the full date of that version and (on a wide screen) what it brought.
    Behind it, the history, a <details> for each version with its entries, their text open to read; the newest is open. The date
    is written once for a version, in its heading: an entry has none. The page script knows what this device has seen and, for a
    version it has not seen that went live within WHATSNEW_DAYS of the day the page was built, shows a panel above the line that
    says so and has a "Got it" button. Only the page's language is written. A snapshot page keeps the log of its own day.
    页面顶部的更新日志：默认只有一行（版本号、这一版的完整日期）；点开是按版本分组的历史，日期只在版本标题里写一次，条目自己没有日期；
    这台设备没看过的新版本，由页面脚本在上面展开一个带“知道了”的面板。"""
    if not releases:
        return ""
    shown, lang, newest = releases[:HISTORY_SHOWN], t.lang, releases[0]
    head = lambda r: f"v{r.version} · {t.full(r.date)}"  # noqa: E731
    badge = lambda e: f'<span class="badge {TAG_BADGE[e.tag]}">{esc(t("wn_tag_" + e.tag))}</span>' if e.tag else ""  # noqa: E731

    def tally(r: Release, cls: str) -> str:
        counts = t.tally(r.tally())                  # "" for a version of only behind-the-scenes entries
        return f'<span class="{cls}">{esc(counts)}</span>' if counts else ""

    def rows(r: Release) -> str:
        return "".join(f'<li class="wn-row" data-tag="{e.tag}"><div class="wn-line">{badge(e)}<b class="wn-et">{esc(e.title(lang))}</b></div>'
                       f'<div class="wn-text small text-secondary">{esc(e.body(lang))}</div></li>' for e in r.listed())

    history = "".join(f'<details class="wn-rel" data-version="{esc(r.version)}" data-date="{r.date.isoformat()}"{" open" if r is newest else ""}>'
                      f'<summary class="wn-rh"><span class="wn-head">{esc(head(r))}</span>{tally(r, "wn-tally small text-secondary")}'
                      f'{icon("chevron-down", "wn-chev")}</summary><ul class="wn-rows">{rows(r)}</ul></details>' for r in shown)
    if len(releases) > HISTORY_SHOWN:
        total = t("wn_all_cut", shown=len(shown), n=len(releases))
    else:
        total = t("wn_all_one" if len(releases) == 1 else "wn_all", n=len(releases))
    older = " ".join(r.version for r in releases[HISTORY_SHOWN:])      # not listed below, but a device that missed them is told how many
    older_attr = f' data-older="{esc(older)}"' if older else ""
    return (f'<aside id="whatsnew" data-built="{built.isoformat()}" data-window="{WHATSNEW_DAYS}" data-shown="{FRESH_SHOWN}" '
            f'data-latest="{esc(newest.version)}"{older_attr} '
            f'aria-label="{esc(t("wn_aria"))}">'
            f'<div class="wn-fresh" hidden><div class="d-flex align-items-baseline gap-2"><span class="badge bg-blue">{esc(t("wn_new"))}</span>'
            f'<b class="wn-fresh-head"></b></div><ul class="wn-list"></ul>'
            f'<div class="wn-more small text-secondary" hidden><div class="wn-rest"></div><div class="wn-earlier"></div></div>'
            f'<div class="wn-buttons"><button type="button" class="btn btn-sm btn-primary wn-ack">{esc(t("wn_ack"))}</button>'
            f'<button type="button" class="btn btn-sm btn-link wn-open">{esc(t("wn_see_all"))}</button></div></div>'
            f'<details class="wn-hist"><summary class="wn-sum">{icon("sparkles")}<b class="wn-name">{esc(t("wn_title"))}</b>'
            f'<span class="badge bg-blue-lt wn-ver">v{esc(newest.version)}</span><span class="wn-when">{esc(t.full(newest.date))}</span>'
            f'{tally(newest, "wn-count small")}{icon("chevron-down", "wn-chev")}</summary>'
            f'<div class="wn-all"><div class="wn-all-head small text-secondary">{esc(total)}</div>{history}</div>'
            f'</details></aside>')


# ---------------------------------------------------------------- page

def freshness(now: datetime, state: dict | None, tz, t: T) -> str:
    """When the data on the page was read, under the header ("Data updated 11/27 15:11 PST"). The page script adds how long
    ago, live, and turns the line amber after FRESH_HOURS: the countdowns tick, so an old page looks as fresh as a new one.
    It is the time Canvas was last read, not when the page was made: a build that fell back on older data says so here.
    A snapshot page keeps just this fixed time. 页头下面写数据是什么时候读的；脚本接着写"N 小时前"，超过 8 小时变琥珀色。"""
    try:
        at = datetime.fromisoformat((state or {})["data_at"]).astimezone(tz)
    except (KeyError, TypeError, ValueError):
        at = now
    return (f'<div class="fresh small mt-2" id="fresh" data-at="{at.isoformat()}" data-hours="{FRESH_HOURS}">'
            f'{icon("clock")} <span>{esc(t("fresh_at", when=t.stamp(at)))}</span>'
            f'<span class="fresh-age"></span></div>')


def render(now: datetime, S, classes: list[dict], online: list[dict], tasks: list[Task], announcements: list[dict],
           warnings: list[str], ai_model: str = "", brief=None, changes=None, state=None, archive=(),
           archive_base: str = "archive/", grades=(), undated=(), home_url: str = "", from_banner: bool = True,
           vendor_base: str = "", changelog=(), look=None, card=None) -> str:
    t, tz, today = T(S.language), S.tz, now.date()
    look = look if look is not None else themes.prepare(S, t)         # a caller that has not read the theme settings gets them read here (the alerts are dropped)
    card = card if card is not None else picture_card.prepare(S, t, look)
    holidays = {str(h) for h in S.term.get("holidays", [])}
    colors = course_colors([c["course"] for c in classes + online] + [x.course for x in tasks]
                           + [u["course"] for u in undated])
    week = week_number(today, S.term)
    first, last = as_date(S.term["week1_monday"]), as_date(S.term["last_class_day"])
    total_weeks = (last - first).days // 7 + 1
    term_pct = max(0, min(100, round((today - first).days / max((last - first).days, 1) * 100)))
    overdue, pending, done = classify(now, tasks, S.term)
    horizon = today + timedelta(days=14)
    soon = [x for x in pending if x.due.date() <= horizon]
    later = [x for x in pending if x.due.date() > horizon]
    cancelled = {a["course"]: a["url"] for a in announcements
                 if a["when"] and a["when"].date() == today
                 and re.search(r"cancel", a["title"] + a.get("text", a["preview"])[:220], re.I)}
    today_cls = [{**c, "warn_url": cancelled.get(c["course"], "")} for c in classes_on(today, classes, holidays, tz)]

    logo = urllib.parse.quote(LOGO.read_text(encoding="utf-8")) if LOGO.exists() else ""
    p = [f'<div class="page-header"><div class="row g-2 align-items-center">'
         f'<div class="col-auto"><img class="brand-logo" src="data:image/svg+xml,{logo}" alt="" width="52" height="52">{look.logos_html}</div>'
         f'<div class="col">'
         f'<div class="page-pretitle" id="greet">&nbsp;</div><h1 class="page-title">{esc(t("title", name=S.name))}</h1>'
         f'<div class="text-secondary mt-1">{esc(t.long(today))} · {esc(S.term.get("name", ""))} · {esc(S.school)}</div></div>'
         f'<div class="col-auto term-col"><div class="term-week text-end small text-secondary">{t("week", n=week, total=total_weeks)}</div>'
         f'<div class="progress progress-sm term-progress" role="progressbar" '
         f'aria-label="{esc(t("term_progress", n=week, total=total_weeks))}" aria-valuenow="{term_pct}" aria-valuemin="0" '
         f'aria-valuemax="100"><div class="progress-bar" style="width:{term_pct}%"></div></div>'
         f'</div></div></div>']
    if look.switch:
        p.insert(0, look.picker_html)            # the switch of two themes: a slim bar at the very top, before the header
    p.append(freshness(now, state, tz, t))
    p += [f'<div class="alert alert-warning mt-3 mb-0" role="alert">{icon("alert-triangle")} {esc(w)}</div>'
          for w in warnings]
    try:
        p.append(whatsnew_card(list(changelog), today, t))    # between the warnings and the nav: not a <section>, not .alert
    except Exception as e:      # changelog.load() has checked the file; whatever it missed costs the strip, never the page
        print(f"  · changelog: not shown ({type(e).__name__}: {e})")
    nav = [("#todo", icon("checklist"), "nav_todo"), ("#today", icon("sun"), "nav_today"), ("#grades", icon("chart-bar"), "nav_grades"),
           ("#timetable", icon("calendar-week"), "nav_timetable"), ("#news", icon("speakerphone"), "nav_news")]
    links = "".join(f'<a class="nav-link" href="{h}">{g} {t(k)}</a>' for h, g, k in nav)
    if home_url:
        links += f'<a class="nav-link" href="{esc(home_url)}">{icon("home")} {t("nav_home")}</a>'
    p.append(f'<nav class="nav-sticky"><div class="nav nav-pills">{links}</div></nav>')

    p.append('<div class="row row-cards">')
    p.append(stat_card(icon("school", "fs-2"), "blue", len(today_cls), t("stat_classes"), "#today"))
    ahead = [x for x in pending if x.due >= now]     # off-Canvas work stays 12 h after its time, counted nowhere (as in the script)
    p.append(stat_card(icon("alarm", "fs-2"), "red", sum(x.due.date() == today for x in ahead), t("stat_due_today"), "#todo", "due_today"))
    p.append(stat_card(icon("hourglass-high", "fs-2"), "orange", sum(elapsed(x.due, now) <= timedelta(days=3) for x in ahead),
                       t("stat_due_3d"), "#todo", "due_3d"))
    p.append(stat_card(icon("alert-triangle", "fs-2"), "red" if overdue else "green", len(overdue), t("stat_overdue"), "#todo", "overdue"))
    p.append(next_card("next-class", t("next_class"), icon("clock"), t))
    p.append(next_card("next-due", t("next_due"), icon("flag"), t))
    swap = card.ok and bool(card.show)                                    # the theme chooses: both blocks are in the page, one rule of CSS shows one of them
    cat_on = S.on("meme") and not (card.ok and not card.show)             # a card for every theme takes the cat's place for good: no cat on the page
    meme_html, meme_data = meme_card(now, t, tz, swap) if cat_on else ("", {})
    p.append(meme_html)
    if card.ok:
        p.append(card.column())                                          # the cat's place: below the two "next" cards, above the brief
    if brief:
        p.append(brief_card(brief, tasks, colors, state or {}, t))
    p.append(changes_card(changes or {}, colors, t))

    rows = "".join(class_html(c, colors, t) for c in today_cls) or \
        f'<div class="list-group-item text-secondary">{t("no_classes_today")}</div>'
    tmr = classes_on(today + timedelta(days=1), classes, holidays, tz)
    tmr_html = ("、" if t.lang == "zh" else ", ").join(
        f'{c["start_dt"]:%H:%M} {esc(c["course"])} {esc(label(c, t))}' for c in tmr) if tmr else t("no_classes")
    today_html = (f'<div class="col-12"><section id="today" class="card" aria-labelledby="today-title"><div class="card-header"><h2 class="card-title" id="today-title">'
             f'{icon("sun", "me-1")}{t("today_classes")}</h2><div class="card-actions text-secondary small">'
             f'{esc(t("classes_count", weekday=t.weekday(today), n=len(today_cls)))}</div></div>'
             f'<div class="list-group list-group-flush">{rows}</div>'
             f'<div class="card-footer text-secondary small">{icon("arrow-right")} {t("tomorrow", items=tmr_html)}</div>'
             f'</section></div>')

    # The "overdue" heading is always there (hidden while empty): the page script moves a row under it when its time passes.
    body = [group_header(t("overdue_group", n="{n}"), len(overdue), "overdue", "text-danger")]
    body += [task_html(x, now, colors, t, "overdue") for x in overdue]
    groups: dict[date, list[Task]] = {}
    for x in soon:
        groups.setdefault(x.due.date(), []).append(x)
    for day, xs in groups.items():
        body.append(group_header(f'{t.day_heading(day, today)} · {{n}}', len(xs), day.isoformat(), "text-primary" if day == today else ""))
        body += [task_html(x, now, colors, t, "soon") for x in xs]
    if not (overdue or soon):
        body.append(f'<div class="list-group-item text-secondary">{t("nothing_due")}</div>')
    extra = ""
    if later:
        extra += (f'<details class="card-footer"><summary class="text-primary fw-medium">{t("later_n", n=len(later))}</summary>'
                  f'<div class="list-group list-group-flush mt-2">{"".join(task_html(x, now, colors, t, "later") for x in later)}</div></details>')
    extra += undated_html(list(undated), colors, t, S.undated_min_points)
    if done:
        extra += (f'<details class="card-footer"><summary class="text-success fw-medium">{t("done_n", n=len(done))}</summary>'
                  f'<div class="list-group list-group-flush mt-2">{"".join(task_html(x, now, colors, t, "done") for x in done)}</div></details>')
    p.append(f'<div class="col-12"><section id="todo" class="card" aria-labelledby="todo-title"><div class="card-header"><h2 class="card-title" id="todo-title">'
             f'{icon("checklist", "me-1")}{t("todo_title")}</h2><div class="card-actions card-note text-secondary small">'
             f'{t("todo_aside")}</div></div><div class="list-group list-group-flush">{"".join(body)}</div>{extra}</section></div>')
    p.append(today_html)   # what is due comes first; today's classes sit right below it

    p.append(grades_card(list(grades), colors, t))

    online_note = ""
    if online:
        names = ("、" if t.lang == "zh" else ", ").join(sorted({f'{c["course"]} {label(c, t)}' for c in online}))
        online_note = f'<div class="card-footer text-secondary small">{icon("world")} {esc(t("online_note", names=names))}</div>'
    p.append(f'<div class="col-12"><section id="timetable" class="card" aria-labelledby="timetable-title"><div class="card-header"><h2 class="card-title" id="timetable-title">'
             f'{icon("calendar-week", "me-1")}{t("timetable")}</h2><div class="card-actions card-note text-secondary small">'
             f'{t("timetable_aside" if from_banner else "timetable_manual")}</div></div>'
             f'<div class="card-body"><div id="calendar"></div></div>{online_note}</section></div>')

    recent = [a for a in announcements if a["when"] and a["when"] >= now - timedelta(days=10)]
    items = []
    for a in recent:
        dot = "status-dot status-blue status-dot-animated" if a["unread"] else "status-dot status-secondary"
        unread = f' <span class="badge bg-blue-lt ms-1">{t("unread")}</span>' if a["unread"] else ""
        summary = (f'<div class="mt-2">{esc(a["summary"])}</div>'
                   + (f'<div class="text-secondary small mt-1 original">{esc(t("orig_title", title=a["title"]))}</div>'
                      if a.get("ai_title") and a["ai_title"] != a["title"] else "")) if a.get("summary") else ""
        mentions = "".join(f'<div class="alert alert-warning py-2 px-3 mb-0 mt-2 small">{icon("calendar-due")} '
                           f'<b class="me-2">{esc(t.when(m["due"]))}</b> {esc(m["what"] or m["quote"])}</div>' for m in a["mentions"])
        items.append(f'<div class="list-group-item"><div class="row g-3"><div class="col-auto pt-1"><span class="{dot} d-block" aria-hidden="true"></span></div>'
                     f'<div class="col min-w-0"><div class="fw-medium">{link(a.get("ai_title") or a["title"], a["url"])}{unread}</div>'
                     f'<div class="text-secondary small mt-1 d-flex gap-2 align-items-center">{course_badge(a["course"], colors)}'
                     f'{esc(t.when(a["when"], today))}</div>{summary}'
                     f'{expandable(a["preview"], "mt-2") if a["preview"] else ""}{mentions}</div></div></div>')
    if items:
        p.append(f'<div class="col-12"><section id="news" class="card" aria-labelledby="news-title"><div class="card-header"><h2 class="card-title" id="news-title">'
                 f'{icon("speakerphone", "me-1")}{t("news")}</h2><div class="card-actions card-note text-secondary small">'
                 f'{t("news_aside")}</div></div><div class="list-group list-group-flush">{"".join(items)}</div></section></div>')
    p.append('</div>')
    if archive:
        snaps = " · ".join(f'<a href="{esc(archive_base)}{d}.html">{int(d[5:7])}/{int(d[8:10])}</a>' for d in archive[:14])
        p.append(f'<div class="text-center small mt-4">{icon("history")} {t("history")} {snaps}</div>')
    if look.picker_html and not look.switch:
        p.append(look.picker_html)               # a quiet row above the footer: the theme of the page, chosen on this device
    foot = [t("footer_updated", when=t.stamp(now)), t("footer_auto"), t("footer_live")]       # the same stamp as under the header
    if ai_model:
        foot.append(t("footer_ai", model=ai_model))
    built = t("footer_built", tabler='<a href="https://tabler.io" target="_blank" rel="noopener">Tabler</a>',
              fc='<a href="https://fullcalendar.io" target="_blank" rel="noopener">FullCalendar</a>')
    p.append(f'<footer class="text-center text-secondary small mt-4">{esc(" · ".join(foot))}<br>{built} · '
             f'<a href="https://github.com/ShepherdLoveYou/purrfessor" target="_blank" rel="noopener">{t("footer_project")}</a></footer>')

    template = TEMPLATE.read_text(encoding="utf-8")
    script_icons = sorted(set(re.findall(r'\bicon\("([a-z0-9-]+)"', template)))              # the page script draws these itself
    upcoming = []
    for i in range(8):
        upcoming += classes_on(today + timedelta(days=i), classes, holidays, tz)
    data = {
        "tz": str(tz), "lang": t.lang, "fcLocale": t("fc_locale"), "i18n": {**JS[t.lang], "fcDue": t("fc_due"),
                                                                            "snapNote": t("snapshot_note", date="{date}"),
                                                                            "lateOpen": t("late_open", t="{t}")},
        "classes": [{"course": c["course"], "kind": label(c, t), "where": c.get("where", ""),
                     "start": c["start_dt"].isoformat(), "end": c["end_dt"].isoformat(),
                     "color": HEX[colors.get(c["course"], "secondary")]} for c in upcoming],
        "tasks": [{"id": x.id, "title": x.display_title, "course": x.course, "due": x.due.isoformat(), "url": x.url,
                   "manual": x.manual, "color": HEX[colors.get(x.course, "secondary")]} for x in pending],
        "calendar": calendar_payload(today, S.term, classes, tasks, colors, holidays, tz, t),
        "meme": meme_data, "state": state or {}, "icons": {n: ICONS[n] for n in script_icons},
    }
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")     # no "<" at all: "</script>" or "<!--<script>" in a title cannot end the block or confuse it
    return fill(template, {"LANG": t("html_lang"), "FAVICON": logo, "TITLE": esc(t("page_title", name=S.name)),
                           "ASSETS": head_tags(t("fc_locale"), vendor_base), "SNAP_LATEST": esc(t("snapshot_latest")),
                           "BODY": "\n".join(p), "DATA": blob, "LOOK": themes.head(look, card.css(bool(meme_html)))})
