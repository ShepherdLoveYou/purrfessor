"""Shared data model and small helpers. 共用的数据结构和小工具。"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


LATE_MIN = timedelta(hours=1)    # a lock this close to the due time is the same deadline, not a late window


@dataclass
class Task:
    id: str
    title: str
    course: str
    due: datetime
    url: str
    source: str               # "Canvas", "announcement", or a platform name like "Top Hat"
    kind: str = "assignment"  # Canvas planner type; localized when rendered
    points: float | None = None
    done: bool = False
    note: str = ""
    translated: str = ""      # AI translation of the title (Chinese UI only)
    ai_note: bool = False     # note came from the AI reading an announcement
    check: str = ""           # "read by AI, please check": said next to the date, not inside the (clamped) note
    aid: int | None = None    # Canvas assignment id behind this item (a quiz's differs from its own id)
    graded: bool = False      # graded and the grade is posted (excused work is not "graded")
    score: float | None = None  # points earned, when graded and Canvas shows them
    feedback: bool = False    # the grader left comments (only the fact: the text is private and never kept)
    lock_at: datetime | None = None   # Canvas closes submissions then (None: never, or unknown)
    submittable: bool = False         # Canvas takes work for it (the planner item came with a submissions record)

    def __post_init__(self):
        self.points = number(self.points)

    @property
    def manual(self) -> bool:
        """Not on Canvas → completion can't be read; the student ticks it off on the page."""
        return self.source != "Canvas"

    @property
    def display_title(self) -> str:
        return self.translated or self.title

    def late_window(self, now: datetime) -> datetime | None:
        """Until when unfinished work can still be handed in after its due time: lock_at, if it is more than an hour
        after the due time (a quiz that locks when it is due has no window) and has not passed. Else None."""
        if self.done or self.lock_at is None or self.lock_at <= now or elapsed(self.lock_at, self.due) <= LATE_MIN:
            return None
        return self.lock_at


def number(v) -> int | float | None:
    """A number from what Canvas (or a state read back from a page) holds: a number as it is, a numeric string as the number it
    says, anything else (nothing, text, true, NaN) as None. A school whose API sends "10" must not stop the build at a format
    that takes only numbers. Canvas 或旧状态里的数字：数字照旧，数字字符串转成数字，其他都当没有。"""
    if isinstance(v, str):
        try:
            v = float(v)
        except ValueError:
            return None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def elapsed(later: datetime, earlier: datetime) -> timedelta:
    """How long from `earlier` to `later`, by the clock: Python subtracts two datetimes that share a time zone by their wall times, so
    across a daylight-saving change the answer is an hour off ("6h 0m" for 7 hours on the night the clocks go back). Both go through UTC.
    两个时刻之间真实过去了多久：同一时区的两个 datetime 相减，Python 只看墙上的钟点，跨夏令时会差一小时。"""
    return later.astimezone(timezone.utc) - earlier.astimezone(timezone.utc)


def half_up(x, digits: int = 1) -> float:
    """x rounded to `digits` decimals, a tie going up: 98.25 is 98.3. Python's round() and format() take the nearest binary number
    and then the even digit (98.25 → 98.2, 31.25 → 31.2), while Canvas shows its own two decimals and a student rounds like school.
    Canvas 给两位小数；四舍五入按学校里的算法（98.25 → 98.3），不用 Python 默认的"偶数优先"。"""
    return float(Decimal(str(x)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def percent(part, whole, digits: int = 1) -> float:
    """part / whole as a percentage, from the decimals as written (97.85 stays 97.85, not 97.8499…), a tie rounded up."""
    return half_up(Decimal(str(part)) / Decimal(str(whole)) * 100, digits)


def as_date(v) -> date:
    return v if isinstance(v, date) and not isinstance(v, datetime) else date.fromisoformat(str(v)[:10])


def hm(s: str) -> time:
    h, m = map(int, s.split(":"))
    return time(h, m)


def parse_iso(s: str | None, tz: ZoneInfo) -> datetime | None:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(tz) if s else None
