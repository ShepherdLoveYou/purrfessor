"""Snapshots and memory. 快照与记忆。

Each build embeds its state in the (encrypted) page. The next build fetches the live page, decrypts it on the
CI runner and diffs against it ("since last update"), carries the agent's memory forward, and archives one
snapshot per day. No cache, no commits, no plaintext left anywhere.
每次生成都把状态嵌进（加密的）页面；下次运行取回线上页面、在 CI 机器上解密，算出"和上次比的变化"，
把智能体的记忆传下去，每天归档一份快照。不用缓存、不产生提交、不留明文。

CLI (used by GitHub Actions):
  python -m purrfessor.snapshot fetch --base URL --prev-dir _prev --archive-dir _site/archive
  python -m purrfessor.snapshot add   --site-dir _site --date 2026-09-29 --keep 30
`fetch` tries a hiccup again 3 times; a 404 is "none yet" (the first deploy); any other failure exits with status 1, so
that the workflow stops before it publishes a site without its archive. A page with no list of snapshots is asked for again and
then warned about, not failed (a site from before the archive could never deploy again). `fetch` 遇到小故障会重试 3 次；404 表示
还没有；其他失败以状态 1 退出，工作流就不会发布一个没有归档的网站。有页面却没有快照列表：再问两次，仍没有就醒目地警告，不让它失败。
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import shutil
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from .model import Task
from .schedule import FEEDBACK_KEPT

TRACKED = {"Canvas", "announcement"}   # weekly off-Canvas tasks are generated, never "new"
TERM_KEYS = ("name", "week1_monday", "last_class_day")     # the term as the page shows it


# ---------- state and diff ----------

def make_state(now, tasks, announcements, classes, schedule=None, data_at=None, canvas_read=False) -> dict:
    """What this build knows, embedded in the page. `schedule` is what the class registry said (see schedule_entry) and
    `data_at` when Canvas was last really read: a build that cannot read them falls back on what the last one stored.
    `canvas_read` says there is Canvas data in this state at all (read now, or carried over from an earlier build): an empty
    to-do list is still data, and `data_at` is only a time when it is true (see had_canvas).
    All three stay out of the diff. 记下这次生成时知道的一切；读不到选课系统或 Canvas 的那次生成就用上一次存下的。"""
    state = {
        "generated": now.isoformat(),
        "data_at": (data_at or now).isoformat(),
        "tasks": {t.id: {"title": t.display_title, "course": t.course, "due": t.due.isoformat(),
                         "done": t.done, "source": t.source, "graded": t.graded, "score": t.score,
                         "points": t.points} for t in tasks if t.source in TRACKED},
        # only for work the page can still show (unfinished, or finished within FEEDBACK_KEPT): the rest only adds bytes
        "detail": {t.id: d for t in tasks if t.source in TRACKED and (not t.done or t.due >= now - FEEDBACK_KEPT)
                   and (d := task_detail(t))},
        "announcements": {str(a["id"]): {"title": a.get("ai_title") or a["title"], "course": a["course"]}
                          for a in announcements},
        "classes": sorted({f'{c["course"]}|{c.get("kind", "")}|{",".join(c.get("days", []))}|'
                           f'{c.get("start", "")}-{c.get("end", "")}|{c.get("where", "")}' for c in classes}),
    }
    if schedule:
        state["schedule"] = schedule
    if canvas_read:
        state["canvas"] = True
    return state


def had_canvas(prev: dict | None) -> bool:
    """Did the last build have Canvas data, read then or earlier? An empty to-do list (the end of a term, nothing due) is data
    too: a build that cannot read Canvas has to say that its list is old and from when, also when the list is empty. A state
    from before the mark was written is judged as it was: it has Canvas data if it tracked a task.
    上一次生成有没有 Canvas 数据（待办为空也算）。没有这个标记的旧状态：有跟踪的任务就算有。"""
    if not prev:
        return False
    return bool(prev.get("canvas") or prev.get("tasks"))


# ---------- what a build falls back on when the registry or Canvas cannot be read ----------

def task_detail(t: Task) -> dict:
    """What the page shows about a task beyond what the diff compares, so that a build which cannot read Canvas can show the
    task again. Only what is set: the state is in every page and every snapshot. The feedback itself is private and is
    never kept: only the fact that there is some. `orig` is the Canvas title under a translated one (the state's own title is
    what the page shows, the translation): the row says both, and the student searches Canvas for the second.
    页面上除了对比用的内容之外还显示的东西；读不到 Canvas 的那次生成靠它把任务再显示出来。orig 是译名下面那行 Canvas 原标题。"""
    given = {"url": t.url, "kind": "" if t.kind == "assignment" else t.kind, "feedback": t.feedback,
             "lock": t.lock_at.isoformat() if t.lock_at else "", "note": t.note, "ai": t.ai_note,
             "orig": t.title if t.translated and t.translated != t.title else ""}
    return {k: v for k, v in given.items() if v}


def data_time(prev: dict, tz) -> datetime | None:
    """When the last build's data was read (a state from before that was kept: when its page was made); None if unreadable."""
    try:
        return datetime.fromisoformat(prev.get("data_at") or prev["generated"]).astimezone(tz)
    except (KeyError, TypeError, ValueError):
        return None


def tasks_from_state(prev: dict, tz, t) -> list[Task]:
    """The tasks of the last build, as that build stored them (an old state has no `detail`: no link, the plain kind, and no
    Canvas title under a translated one). An entry that cannot be read is left out: a build never fails because of the
    state it fell back on."""
    out = []
    for tid, e in (prev.get("tasks") or {}).items():
        try:
            d = (prev.get("detail") or {}).get(tid, {})
            orig = str(d.get("orig") or "")            # the stored title is the translation: the Canvas one goes back under it
            out.append(Task(
                id=tid, title=orig or e["title"], translated=e["title"] if orig else "", course=e["course"],
                due=datetime.fromisoformat(e["due"]).astimezone(tz),
                url=d.get("url", ""), source=e["source"], kind=d.get("kind", "assignment"), points=e.get("points"),
                done=bool(e.get("done")), note=d.get("note", ""), ai_note=bool(d.get("ai")),
                check=t("ann_check_ai" if d.get("ai") else "ann_check_rule") if e["source"] == "announcement" else "",
                graded=bool(e.get("graded")), score=e.get("score"), feedback=bool(d.get("feedback")),
                lock_at=datetime.fromisoformat(d["lock"]).astimezone(tz) if d.get("lock") else None))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out


def announcement_tasks_from_state(prev: dict, tz, t, canvas_tasks: list[Task], now: datetime) -> list[Task]:
    """The to-dos the last build took from announcements, for a build that read the tasks but not the announcements: they
    would be gone from the page and from the state for one build. The rules are those of canvas.announcement_tasks: the
    deadline is still ahead, and Canvas has no task of the same course that day.
    上一次从公告读出的待办：这次读到了任务却没读到公告时用它们顶上，规则和新读的一样（还没过期，同一天同一门课 Canvas 没有任务）。"""
    taken = {(x.course, x.due.date()) for x in canvas_tasks}
    return [x for x in tasks_from_state(prev, tz, t)
            if x.source == "announcement" and x.due >= now and (x.course, x.due.date()) not in taken]


def _plain(v):
    return v.isoformat() if isinstance(v, date) else v


def schedule_entry(timed: list[dict], online: list[dict], term: dict, sections: set, at: datetime) -> dict:
    """The class meetings the registry listed (before the config's notes are applied: those are applied again every
    build), the term dates, the Banner terms they belong to, and when they were read."""
    return {"at": at.isoformat(), "terms": sorted({s[3] for s in sections}),
            "timed": [{k: _plain(v) for k, v in c.items()} for c in timed],
            "online": [{k: _plain(v) for k, v in c.items()} for c in online],
            "term": {k: _plain(term[k]) for k in TERM_KEYS if term.get(k)}}


def load_schedule(prev: dict | None) -> dict | None:
    """The schedule the last build stored, with dates as dates; None when there is none (a first run, a state from before
    this was kept) or it cannot be read: then nothing is reused and the build behaves as it always did."""
    s = (prev or {}).get("schedule")
    try:
        if not isinstance(s, dict) or not (s.get("timed") or s.get("online")):
            return None
        meeting = lambda c: {**c, **{k: date.fromisoformat(c[k]) for k in ("from", "until") if k in c}}  # noqa: E731
        term = {k: (date.fromisoformat(v) if k != "name" else str(v)) for k, v in (s.get("term") or {}).items()
                if k in TERM_KEYS}
        return {"at": datetime.fromisoformat(s["at"]), "terms": set(s.get("terms") or []), "term": term,
                "timed": [meeting(c) for c in s["timed"]], "online": [meeting(c) for c in s["online"]]}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def newly_graded(old: dict, new: dict) -> bool:
    """A grade appeared, or its score changed, since the previous snapshot. A snapshot written before grades were
    tracked has no "graded" key: then nothing is announced, or every graded item would be "new" once."""
    if "graded" not in old or not new.get("graded"):
        return False
    if not old["graded"]:
        return True
    return None not in (old.get("score"), new.get("score")) and old["score"] != new["score"]


def _mapping(v) -> dict:
    return v if isinstance(v, dict) else {}


def diff(prev: dict | None, cur: dict) -> dict:
    """Compare with the previous snapshot: new tasks, just submitted, due date changed, withdrawn, newly graded,
    new announcements, timetable changes. The previous state was read back from a page (an old one, maybe damaged or edited by
    hand), the current one was just made: an entry of the previous one that is not a task with a due time, a title and a
    course is left out, as tasks_from_state leaves it out, and a build never fails because of it."""
    if not prev:
        return {}
    # Only real Canvas assignments are compared. Items read out of announcements are AI-extracted and may vary
    # slightly between runs, which would show up as false "withdrawn"; new announcements are reported on their own.
    p = {k: v for k, v in _mapping(prev.get("tasks")).items()
         if isinstance(v, dict) and v.get("source") == "Canvas" and all(isinstance(v.get(f), str) for f in ("due", "title", "course"))}
    c = {k: v for k, v in cur["tasks"].items() if v.get("source") == "Canvas"}
    now = cur["generated"]
    graded = [dict(id=k, old_score=p[k].get("score"), **v) for k, v in c.items() if k in p and newly_graded(p[k], v)]
    announced = {x["id"] for x in graded}
    classes_before = [x for x in prev.get("classes") or [] if isinstance(x, str)]
    out = {
        "since": prev.get("data_at") or prev.get("generated", ""),     # when its data was read, not when the page was made
        "new_tasks": [dict(id=k, **v) for k, v in c.items() if k not in p and not v["done"]],
        # graded work without a hand-in turns "done" at the very moment it is graded: one notice (the grade), not two
        "completed": [dict(id=k, **v) for k, v in c.items()
                      if k in p and v["done"] and not p[k].get("done") and k not in announced],
        "due_changed": [dict(id=k, old_due=p[k]["due"], **v) for k, v in c.items()
                        if k in p and v["due"] != p[k]["due"]],
        "graded": graded,
        # only items that vanished before their due time (withdrawn by the instructor), not ones that simply expired
        "removed": [dict(id=k, **v) for k, v in p.items()
                    if k not in c and not v.get("done") and v["due"] > now],
        "new_announcements": [dict(id=k, **v) for k, v in cur["announcements"].items()
                              if k not in _mapping(prev.get("announcements"))],
        "classes_added": [x for x in cur["classes"] if x not in set(classes_before)],
        "classes_removed": [x for x in classes_before if x not in set(cur["classes"])],
    }
    return {k: v for k, v in out.items() if v}


# ---------- self-improvement: check whether the last advice was followed, carry lessons forward ----------

MAX_LESSONS, LESSON_LEN, KEEP_BRIEF_DAYS, KEEP_FEEDBACK = 5, 160, 7, 14


def evaluate(prev: dict | None, cur: dict, today: str) -> dict | None:
    """What happened to the priorities of the latest brief before today? Judged by code, not by the AI.
    done = submitted · missed = past due, not submitted · open = not due yet · unverifiable = off-Canvas task"""
    briefs = (prev or {}).get("briefs", {})
    past = sorted(d for d in briefs if d < today)
    if not past:
        return None
    day = past[-1]
    items = []
    for tid in briefs[day].get("priorities", []):
        t = cur["tasks"].get(tid) or _mapping((prev or {}).get("tasks")).get(tid)
        if not isinstance(t, dict) or t.get("source") != "Canvas" or not isinstance(t.get("due"), str):
            outcome = "unverifiable"
        elif cur["tasks"].get(tid, {}).get("done"):
            outcome = "done"
        elif t["due"] < cur["generated"]:
            outcome = "missed"
        else:
            outcome = "open"
        t = t if isinstance(t, dict) else {}
        items.append({"task_id": tid, "title": t.get("title", tid), "due": t.get("due", ""),
                      "outcome": outcome})
    count = {k: sum(i["outcome"] == k for i in items) for k in ("done", "missed", "open", "unverifiable")}
    return {"brief_date": day, "checked_at": cur["generated"], "items": items, **count}


def clean_lessons(lessons) -> list[str]:
    """Guardrails for lessons: strings only, trimmed, de-duplicated, LESSON_LEN chars each, MAX_LESSONS at most."""
    out = []
    for x in lessons or []:
        x = " ".join(str(x).split())[:LESSON_LEN] if isinstance(x, str) else ""
        if x and x not in out:
            out.append(x)
    return out[:MAX_LESSONS]


def carry_memory(prev: dict | None, cur: dict, today: str, brief=None) -> dict:
    """The memory stored in this snapshot: briefs of the last KEEP_BRIEF_DAYS days, the last KEEP_FEEDBACK
    evaluations and the current lessons. If the agent failed this time (brief=None), nothing is lost."""
    prev = prev or {}
    briefs = {d: b for d, b in prev.get("briefs", {}).items()
              if d >= (date.fromisoformat(today) - timedelta(days=KEEP_BRIEF_DAYS)).isoformat()}
    if brief is not None:
        briefs[today] = {"priorities": [p.task_id for p in brief.priorities], "generated": cur["generated"]}
    feedback = [f for f in prev.get("feedback", []) if isinstance(f, dict)]
    ev = evaluate(prev, cur, today)
    if ev:
        feedback = [f for f in feedback if f.get("brief_date") != ev["brief_date"]] + [ev]
    lessons = clean_lessons(brief.lessons) if brief is not None and brief.lessons else clean_lessons(prev.get("lessons"))
    return {"briefs": briefs, "feedback": feedback[-KEEP_FEEDBACK:], "lessons": lessons}


def load_prev_state(path: str | None) -> dict | None:
    """The state embedded in the previous (decrypted) page, or None (first run, decryption failed, …)."""
    if not path or not Path(path).exists():
        return None
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>',
                  Path(path).read_text(encoding="utf-8", errors="ignore"), re.S)
    try:
        state = json.loads(m.group(1).replace("<\\/", "</")).get("state") if m else None
    except (ValueError, AttributeError):          # not JSON, or JSON that is not an object
        return None
    return state if isinstance(state, dict) else None


# ---------- online archive: fetch, add, prune ----------

RETRIES, PAUSES = 3, (2, 6, 18)     # a fetch that failed is tried again this many times, after waiting this many seconds
MANIFEST_PAUSES = (2, 6)            # the list of snapshots, 404 beside a page that is there: asked for again after these pauses


class FetchError(RuntimeError):
    """The published page or the archive could not be read, and it was not a plain "not there". Carrying on would publish
    an empty archive and an agent with no memory: the 30 snapshots would be gone from the site for good.
    线上的页面或归档读不到（不是"还没有"）：继续发布会把 30 份快照和智能体的记忆一起清空，所以在这里停下。"""


def _problem(e: Exception) -> str:
    return f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else f"{type(e).__name__}: {e}"


def _transient(e: Exception) -> bool:
    """May the next try work? A timeout, a DNS or connection error, a body cut short, or the server having a bad moment (5xx,
    408, 429). Any other HTTP answer (403, 410…) would be the same again.
    再试一次有没有用：超时、断线、内容被截断、服务器一时出错；其他 HTTP 回答（403、410……）再问也一样。"""
    if isinstance(e, urllib.error.HTTPError):
        return e.code in (408, 429) or e.code >= 500
    return True


def _get(url: str, opener=None, sleep=None) -> bytes | None:
    """The body of `url`, or None when the site answers 404: "none yet" (the first deploy, a snapshot that was never made).
    Every other failure is tried again RETRIES times with a longer pause each time and then raises FetchError: a page that
    could not be fetched must not look like a page that does not exist. `opener` and `sleep` are for the tests.
    404 = 还没有，返回 None；其他错误按 PAUSES 的间隔重试 RETRIES 次，仍失败就抛 FetchError，不能当成"没有"。"""
    for attempt in range(RETRIES + 1):
        try:
            with (opener or urllib.request.urlopen)(url, timeout=30) as r:
                return r.read()
        except (OSError, http.client.HTTPException) as e:        # URLError, HTTPError, TimeoutError, IncompleteRead…
            if isinstance(e, urllib.error.HTTPError) and e.code == 404:
                return None
            if attempt == RETRIES or not _transient(e):
                raise FetchError(f"{url}: {_problem(e)}" + (f" (tried {attempt + 1} times)" if attempt else "")) from e
            print(f"  · {url}: {_problem(e)}; trying again in {PAUSES[attempt]} s")
            (sleep or time.sleep)(PAUSES[attempt])


def fetch(base: str, prev_dir: Path, archive_dir: Path, opener=None, sleep=None) -> None:
    """Download the previous (encrypted) page and all archived snapshots so the next deploy keeps them. A site that answers
    404 has none yet (the first deploy); any other failure, after the retries in _get, raises FetchError."""
    base = base.rstrip("/")
    prev_dir.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)
    page = _get(f"{base}/index.html", opener, sleep)
    if page:
        (prev_dir / "index.html").write_bytes(page)
    manifest = _get(f"{base}/archive/index.json", opener, sleep)
    for pause in MANIFEST_PAUSES if page and manifest is None else ():
        # A page but no list of snapshots. A deploy writes both, so this is a site older than the archive (it must still be able to
        # deploy: it is how the archive starts) or a CDN that answered 404 for a file that is there: ask again before deciding
        print(f"  · {base}/archive/index.json: 404 beside a page that is there; asking again in {pause} s")
        (sleep or time.sleep)(pause)
        manifest = _get(f"{base}/archive/index.json", opener, sleep)
        if manifest is not None:
            break
    if page and manifest is None:
        print("::warning::The published page has no list of snapshots (archive/index.json answers 404), so the archive starts over with "
              "today's snapshot. Expected only once, for a site that had no archive yet; if it had one, this deploy replaces it.")
    dates = json.loads(manifest).get("dates", []) if manifest else []
    kept = []
    for d in dates:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and (body := _get(f"{base}/archive/{d}.html", opener, sleep)):
            (archive_dir / f"{d}.html").write_bytes(body)
            kept.append(d)
    (prev_dir / "archive.json").write_text(json.dumps({"dates": kept}), encoding="utf-8")
    print(f"previous page: {'found' if page else 'none'} · archived snapshots: {len(kept)}")


def add(site_dir: Path, day: str, keep: int) -> None:
    """Save this (encrypted) page as today's snapshot and keep only the last `keep` days."""
    archive = site_dir / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(site_dir / "index.html", archive / f"{day}.html")
    cutoff = (date.fromisoformat(day) - timedelta(days=keep)).isoformat()
    dates = sorted((f.stem for f in archive.glob("*.html") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.stem)), reverse=True)
    for d in dates:
        if d <= cutoff:
            (archive / f"{d}.html").unlink()
    dates = [d for d in dates if d > cutoff]
    (archive / "index.json").write_text(json.dumps({"dates": dates}), encoding="utf-8")
    print(f"archived snapshots: {len(dates)} (last {keep} days)")


def cli(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="purrfessor snapshot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--base", required=True)
    f.add_argument("--prev-dir", default="_prev")
    f.add_argument("--archive-dir", default="_site/archive")
    a = sub.add_parser("add")
    a.add_argument("--site-dir", default="_site")
    a.add_argument("--date", help="YYYY-MM-DD (default: today in the school's time zone, from --config)")
    a.add_argument("--config", default="purrfessor.toml")
    a.add_argument("--keep", type=int, default=30)
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        try:
            fetch(args.base, Path(args.prev_dir), Path(args.archive_dir))
        except FetchError as e:
            # the step fails and nothing is published: the live site keeps its page and its snapshots, the next run tries again
            print(f"::error::Could not read the published site, so nothing was published: {e}")
            raise SystemExit(1) from e
    else:
        if not args.date:
            from datetime import datetime

            from .config import load
            args.date = datetime.now(load(args.config).tz).date().isoformat()
        add(Path(args.site_dir), args.date, args.keep)


if __name__ == "__main__":
    cli()
