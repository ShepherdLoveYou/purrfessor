"""The page's own changelog: what changed on the page, in words a student reads (purrfessor/changelog.toml).
页面自己的更新日志：页面本身有什么变化，用学生看得懂的话写（purrfessor/changelog.toml）。

The strip under the header ("What's new") shows it. The file lives inside the package, so the non-editable `pip install` of the
workflow ships it (a CHANGELOG.md next to the README would not be there); it is written by hand, one entry for each change
someone would notice, in the same commit as the change (git log is no help: the workflow's checkout has one commit, and a commit
subject is in a developer's English). It holds text, which render.py's "all text comes from i18n.py" would put in i18n.py: this
is history, not interface text, and i18n.py is the file every new label touches. A copy that merges the template gets the
changelog with the code that makes it true. 文件放在包里，工作流里的 pip install 才带得上；一个改动一条，和改动同一个提交里写。
文字不放 i18n.py：这是历史，不是界面文字。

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
ID = re.compile(r"(\d{4})-(\d{2})-(\d{2})\.(\d{2})")
LIMITS = {"zh": (24, 140), "en": (56, 260)}        # (title, body) in characters: the strip is one line, a row is two
HAN = re.compile(r"[一-鿿]")


@dataclass(frozen=True)
class Entry:
    id: str                                        # "2026-11-23.04": the day, and a number for that day; newer = bigger, as text
    tag: str                                       # one of TAGS, or "" (counts as new, shows no badge)
    texts: dict[str, tuple[str, str]]              # language → (title, body)

    @property
    def date(self) -> date:
        return date.fromisoformat(self.id[:10])

    @property
    def counts(self) -> bool:
        """Does it make the strip say "new"? What nobody can see on the page does not."""
        return self.tag != "infra"

    def title(self, lang: str) -> str:
        return self.texts[lang][0]

    def body(self, lang: str) -> str:
        return self.texts[lang][1]


def load(path: Path = FILE) -> list[Entry]:
    """The entries, newest first. A mistake in the file is a ValueError that names the entry."""
    with open(path, "rb") as f:
        raw = tomllib.load(f).get("entry", [])
    entries, seen = [], set()
    for n, item in enumerate(raw, 1):
        where = f"entry {n} ({item.get('id', '?')})"
        if not isinstance(item, dict) or not ID.fullmatch(str(item.get("id", ""))):
            raise ValueError(f"{where}: id must look like 2026-11-23.04")
        eid, tag = item["id"], item.get("tag", "")
        try:
            date.fromisoformat(eid[:10])
        except ValueError:
            raise ValueError(f"{where}: {eid[:10]} is not a date") from None
        if eid in seen:
            raise ValueError(f"{where}: id used twice")
        if seen and eid >= min(seen):
            raise ValueError(f"{where}: newest first, so ids go down the file")
        if tag and tag not in TAGS:
            raise ValueError(f"{where}: tag must be one of {', '.join(TAGS)}")
        texts = {}
        for lang, (title_max, body_max) in LIMITS.items():
            part = item.get(lang)
            if not isinstance(part, dict) or not str(part.get("title", "")).strip() or not str(part.get("body", "")).strip():
                raise ValueError(f"{where}: needs a {lang} title and a {lang} body")
            title, body = str(part["title"]).strip(), str(part["body"]).strip()
            if len(title) > title_max or len(body) > body_max:
                raise ValueError(f"{where}: {lang} title up to {title_max} and body up to {body_max} characters")
            if bool(HAN.search(title + body)) != (lang == "zh"):
                raise ValueError(f"{where}: the {lang} text {'has no Chinese' if lang == 'zh' else 'has Chinese in it'}")
            if "{{" in title + body:
                raise ValueError(f"{where}: {{{{ would be taken for a placeholder of the page template")
            texts[lang] = (title, body)
        seen.add(eid)
        entries.append(Entry(eid, tag, texts))
    return entries


def load_safe(path: Path = FILE) -> list[Entry]:
    """What the build uses: a file that cannot be read or fails the checks gives no strip, and a line in the log."""
    try:
        return load(path)
    except (OSError, ValueError) as e:          # tomllib.TOMLDecodeError is a ValueError
        print(f"  · changelog: not shown ({type(e).__name__}: {e})")
        return []


def as_of(entries: list[Entry], day: date) -> list[Entry]:
    """The entries written by `day`: `--now` in the past builds the page as it was then."""
    return [e for e in entries if e.date <= day]
