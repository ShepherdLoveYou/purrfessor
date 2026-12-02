"""The page's release log: what each version of the page changed, in words a student reads (purrfessor/changelog.toml).
页面的版本更新日志：每个版本改了什么，用学生看得懂的话写（purrfessor/changelog.toml）。

A release is a day on which something someone could see went live, with a version (MAJOR.MINOR.PATCH), its date and the entries
of that day. The date belongs to the release alone: an entry has none, so everything a version brought has one date by
construction. The newest release is the version of the page; pyproject.toml and purrfessor.__version__ say the same
(tests/test_changelog.py checks the three). The log lists changes to the page and its data, never itself.
一个版本 = 某一天上线了别人看得到的改动：版本号、日期、当天的条目。日期只属于版本，条目没有日期。最新的版本就是页面的版本，
pyproject.toml 和 purrfessor.__version__ 要写一样的，由测试检查。日志只写页面和数据的变化，不写日志自己。

The strip under the header ("What's new") shows it. The file lives inside the package, so the non-editable `pip install` of the
workflow ships it (a CHANGELOG.md next to the README would not be there); it is written by hand, in the same commit as the change
(git log is no help: the workflow's checkout has one commit, and a commit subject is in a developer's English). It holds text,
which render.py's "all text comes from i18n.py" would put in i18n.py: this is history, not interface text, and i18n.py is the file
every new label touches. A copy that merges the template gets the log with the code that makes it true.
文件放在包里，工作流里的 pip install 才带得上；改动和它的条目写在同一个提交里。文字不放 i18n.py：这是历史，不是界面文字。

load() is strict (tests/test_changelog.py runs it on the real file); load_safe() is what a build calls: a broken file costs the page
its strip, never the page.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

FILE = Path(__file__).resolve().parent / "changelog.toml"
TAGS = ("new", "fix", "tweak", "infra")           # "infra" = behind the scenes: in the history, never "new"
ORDER = {"new": 0, "": 0, "fix": 1, "tweak": 2, "infra": 3}   # in a list of a release: what is new first, behind the scenes last
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", re.ASCII)       # ASCII: the page script reads digits with \d too
DAY = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
LIMITS = {"zh": (24, 140), "en": (56, 260)}        # (title, body) in characters: a row of the history is two lines
# A Chinese text has ideographs (HAN); an English one has Chinese in no form (CJK): the ranges of the English page's own test
# (tests/test_english.py): ideographs, CJK punctuation and the ideographic space (U+3000-303F), full-width forms (，Ｈ)
HAN = re.compile(r"[一-鿿]")
CJK = re.compile(r"[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uff00-\uffef]")
RELEASE_KEYS = {"version", "date", "entry"}
ENTRY_KEYS = {"tag", "zh", "en"}


def version_key(version: str) -> tuple[int, int, int]:
    """'0.10.0' → (0, 10, 0): versions compare by number, component by component, never as text ('0.10.0' is above '0.9.0')."""
    m = VERSION.fullmatch(version)
    if not m:
        raise ValueError(f"{version!r} is not a version like 0.4.0")
    return int(m[1]), int(m[2]), int(m[3])


@dataclass(frozen=True)
class Entry:
    tag: str                                       # one of TAGS, or "" (counts as new, shows no badge)
    texts: dict[str, tuple[str, str]]              # language → (title, body); no date: the release has it

    @property
    def counts(self) -> bool:
        """Does it make the page say "new"? What nobody can see on the page does not."""
        return self.tag != "infra"

    def title(self, lang: str) -> str:
        return self.texts[lang][0]

    def body(self, lang: str) -> str:
        return self.texts[lang][1]


@dataclass(frozen=True)
class Release:
    version: str                                   # "0.4.0"
    date: date                                     # the day it went live on the page
    entries: tuple[Entry, ...]

    @property
    def key(self) -> tuple[int, int, int]:
        return version_key(self.version)

    @property
    def counts(self) -> bool:
        """Is there anything in it a student can see? A release of only behind-the-scenes entries never makes the page say new."""
        return any(e.counts for e in self.entries)

    def listed(self) -> list[Entry]:
        """The entries in the order of the page: what is new, then fixes, then changes, behind the scenes last (the file's order within each)."""
        return sorted(self.entries, key=lambda e: ORDER[e.tag])

    def tally(self) -> dict[str, int]:
        """How many new / fix / tweak entries (untagged ones count as new; behind-the-scenes ones are not counted), without the zeros."""
        n = {"new": 0, "fix": 0, "tweak": 0}
        for e in self.entries:
            if e.counts:
                n[e.tag or "new"] += 1
        return {k: v for k, v in n.items() if v}


def check_entry(item, where: str) -> Entry:
    if not isinstance(item, dict):
        raise ValueError(f"{where}: must be a table with a zh and an en text")
    if set(item) - ENTRY_KEYS:
        raise ValueError(f"{where}: unknown key {', '.join(sorted(set(item) - ENTRY_KEYS))} (an entry has tag, zh and en: its date is its release's)")
    tag = item.get("tag", "")
    if not isinstance(tag, str) or (tag and tag not in TAGS):          # false, 0 or [] is no tag: listed() would not know where to put it
        raise ValueError(f"{where}: tag must be one of {', '.join(TAGS)}")
    texts = {}
    for lang, (title_max, body_max) in LIMITS.items():
        part = item.get(lang)
        if (not isinstance(part, dict) or not isinstance(part.get("title"), str) or not isinstance(part.get("body"), str)
                or not part["title"].strip() or not part["body"].strip()):
            raise ValueError(f"{where}: needs a {lang} title and a {lang} body (text)")
        title, body = part["title"].strip(), part["body"].strip()
        if len(title) > title_max or len(body) > body_max:
            raise ValueError(f"{where}: {lang} title up to {title_max} and body up to {body_max} characters")
        if lang == "zh" and not HAN.search(title + body):
            raise ValueError(f"{where}: the zh text has no Chinese")
        if lang == "en" and CJK.search(title + body):
            raise ValueError(f"{where}: the en text has Chinese in it (CJK punctuation, the ideographic space and full-width forms too)")
        texts[lang] = (title, body)
    return Entry(tag, texts)


def load(path: Path = FILE) -> list[Release]:
    """The releases, newest first. A mistake in the file is a ValueError that names the release (and the entry)."""
    with open(path, "rb") as f:
        return parse(tomllib.load(f))


def parse(data: dict) -> list[Release]:
    """What load() does with the file once TOML has read it: every value of any type is checked, so a ValueError is the only way out."""
    if set(data) - {"release"}:
        raise ValueError(f"unknown top-level key {', '.join(sorted(set(data) - {'release'}))}: the file is a list of [[release]] tables, newest first")
    items = data.get("release", [])
    if not isinstance(items, list):                       # release = 5, or release = { ... }: not a list of [[release]] tables
        raise ValueError("release must be a list of [[release]] tables, newest first")
    releases, seen = [], set()
    for n, item in enumerate(items, 1):
        where = f"release {n} ({item.get('version', '?') if isinstance(item, dict) else '?'})"
        if not isinstance(item, dict):
            raise ValueError(f"{where}: must be a table")
        if set(item) - RELEASE_KEYS:
            raise ValueError(f"{where}: unknown key {', '.join(sorted(set(item) - RELEASE_KEYS))}")
        version, day = item.get("version", ""), item.get("date", "")
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            raise ValueError(f"{where}: version must look like 0.4.0 (three numbers, in quotes)")
        if not isinstance(day, str) or not DAY.fullmatch(day):
            raise ValueError(f"{where}: date must look like 2026-11-27 (in quotes)")
        try:
            when = date.fromisoformat(day)
        except ValueError:
            raise ValueError(f"{where}: {day} is not a date") from None
        if version in seen:
            raise ValueError(f"{where}: version used twice")
        if releases and version_key(version) >= releases[-1].key:
            raise ValueError(f"{where}: newest first, so versions go down the file")
        if releases and when > releases[-1].date:
            raise ValueError(f"{where}: newest first, so dates never go up down the file")
        rows = item.get("entry", [])
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{where}: a release needs at least one [[release.entry]]")
        entries = tuple(check_entry(row, f"{where}, entry {i}") for i, row in enumerate(rows, 1))
        seen.add(version)
        releases.append(Release(version, when, entries))
    return releases


def load_safe(path: Path = FILE) -> list[Release]:
    """What the build uses: a file that cannot be read or fails the checks gives no strip, and a line in the log."""
    try:
        return load(path)
    except Exception as e:          # OSError, ValueError (tomllib.TOMLDecodeError too), and whatever a check missed: the log is never worth the page
        print(f"  · changelog: not shown ({type(e).__name__}: {e})")
        return []


def as_of(releases: list[Release], day: date) -> list[Release]:
    """The releases dated by `day`: `--now` in the past builds the page as it was then, with the version it had."""
    return [r for r in releases if r.date <= day]
