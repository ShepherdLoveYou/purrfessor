"""The release log: the file is a valid list of versions that ships with the package, the page's version is the newest release's
everywhere it is written, the line at the top and the history behind it say one language and one date for each version, and the
page script decides what is new from the version this device has seen (the decision is pure functions, tested on a table of
cases; the rest runs in Chrome). 版本更新日志：文件格式、随包发布、版本号全页一致、顶部一行和历史（每个版本只有一个日期、只有一种语言）；
“什么算新”是纯函数，用一张表测试，其余在 Chrome 里跑。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from importlib import resources
from pathlib import Path

import pytest
from browser import needs_cdn, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, pt
from test_contrast import MEASURE
from test_dark_mode import FAKE_SCHEME
from test_english import CJK, visible_text

import purrfessor
from purrfessor import changelog
from purrfessor import render as render_module
from purrfessor.changelog import Entry, Release
from purrfessor.i18n import JS, STRINGS, T
from purrfessor.render import FRESH_SHOWN, HISTORY_SHOWN, WHATSNEW_DAYS, whatsnew_card

ROOT = Path(__file__).resolve().parent.parent
NOW = pt("2026-12-01 12:00")
KEY = "purrfessor-whatsnew-seen"
# A test that reads the real file builds the page on the day its newest release went live (noon): the owner changes that date when shipping
# slips, and no test may have it written in (a page built on an earlier day does not have the release: the log is the log of that day).
NEWEST = changelog.load()[0]
REAL_NOW = pt(f"{NEWEST.date.isoformat()} 12:00")


def entry(tag: str = "new", title: str = "", body: str = "") -> Entry:
    return Entry(tag, {"zh": (title or f"中文标题 {tag}", body or "说明"), "en": (title or f"English title {tag}", body or "Body")})


def release(version: str, day: str, *entries: Entry) -> Release:
    return Release(version, date.fromisoformat(day), entries or (entry(),))


# Newest first, built on 12/1 (the window starts 11/17). 0.12.0 is the page's version and its file order is not its page order;
# 0.10.0 has only behind-the-scenes entries; 0.9.0 is the last day of the window and 0.8.0 the first day outside it. The versions are
# chosen so that a comparison as text (0.9.0 above 0.12.0) gives other answers than one by number.
LOG = [release("0.12.0", "2026-12-01", entry("infra", "I1"), entry("tweak", "T1"), entry("new", "N1"), entry("fix", "F1"), entry("fix", "F2")),
       release("0.11.0", "2026-11-27", entry("new", "N2")),
       release("0.10.0", "2026-11-20", entry("infra", "I2")),
       release("0.9.0", "2026-11-17", entry("tweak", "T3")),
       release("0.8.0", "2026-11-16", entry("new", "N4")),
       release("0.2.0", "2026-10-01", entry("", "N5"))]
LATEST = "0.12.0"


def strip(html: str) -> str:
    return html[html.index('<aside id="whatsnew"'):html.index("</aside>") + len("</aside>")]


def words(markup: str) -> str:
    import html as h
    return re.sub(r"\s+", " ", h.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


# ---------------------------------------------------------------- the file

def test_the_real_changelog_is_valid_and_has_both_languages():
    releases = changelog.load()
    assert len(releases) >= 5
    assert [r.key for r in releases] == sorted((r.key for r in releases), reverse=True) and len({r.version for r in releases}) == len(releases)
    assert [r.date for r in releases] == sorted((r.date for r in releases), reverse=True)
    assert all(r.entries for r in releases)
    entries = [e for r in releases for e in r.entries]
    assert any(not e.counts for e in entries) and any(e.counts for e in entries)
    for e in entries:
        assert CJK.search(e.title("zh") + e.body("zh")) and not CJK.search(e.title("en") + e.body("en")), e.title("en")
    assert {e.tag for e in entries} <= {*changelog.TAGS, ""}


def test_the_version_of_the_page_is_the_newest_release_in_the_log_in_pyproject_and_in_the_package(build):
    """Three places say it; they used to say 0.2.0 and 0.1.0 and the page said nothing."""
    newest = changelog.load()[0].version
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert newest == project == purrfessor.__version__
    html = build(REAL_NOW).html
    assert f'data-latest="{newest}"' in html and f"v{newest}" in strip(html)


def test_no_release_is_dated_later_than_tomorrow():
    """Tomorrow is allowed because the day of whoever wrote the date can be a day ahead of the runner's (UTC). The clock is the
    real one, not a date written into this file: this test is part of the deploy gate, and a fixed bound would stop every deploy
    at the first release dated after it, and the owner changes the date of the newest release when shipping slips."""
    releases = changelog.load()
    assert releases[0].date <= date.today() + timedelta(days=1)


def one_entry(tag: str = "fix", zt: str = "标题", zb: str = "说明", et: str = "Title", eb: str = "Body", extra: str = "") -> str:
    return ("[[release.entry]]\n" + (f'tag = "{tag}"\n' if tag else "") + extra
            + f'zh = {{ title = "{zt}", body = "{zb}" }}\nen = {{ title = "{et}", body = "{eb}" }}\n')


def one_release(version: str = '"0.4.0"', day: str = '"2026-11-27"', entries: list[str] | None = None, extra: str = "") -> str:
    """A release as TOML text; version and day are TOML values as written (so a test can leave the quotes off)."""
    return f"[[release]]\nversion = {version}\ndate = {day}\n{extra}" + "".join(one_entry() if entries is None else entries)


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "log.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_release_added_on_top_of_the_real_file_passes_the_same_checks_and_a_typo_in_the_date_does_not(tmp_path):
    """The README tells whoever changes the template to add the change to a release, or start the next one, in the same commit: the
    first release dated after the file was written must not stop the deploy (it did, while the check had a date written into it)."""
    real = changelog.FILE.read_text(encoding="utf-8")
    day = max(date.today(), NEWEST.date)                                     # a release on top is never dated before the one below it
    major, minor, patch = NEWEST.key
    new = f'"{major}.{minor + 1}.{patch}"'
    top = changelog.load(write(tmp_path, one_release(new, f'"{day.isoformat()}"') + real))
    assert top[0].date == day and top[0].key > top[1].key and len(top) == len(changelog.load()) + 1
    ahead = changelog.load(write(tmp_path, one_release(new, f'"{(day + timedelta(days=10)).isoformat()}"') + real))
    assert ahead[0].date > date.today() + timedelta(days=1)                   # what test_no_release_is_dated_later_than_tomorrow catches


def test_the_changelog_file_is_inside_the_package_so_that_a_plain_pip_install_ships_it():
    """The workflow installs with `pip install .` (not editable): a file next to the README would be missing there."""
    shipped = resources.files("purrfessor") / "changelog.toml"
    assert shipped.is_file() and shipped.read_text(encoding="utf-8") == changelog.FILE.read_text(encoding="utf-8")


# A shipped release is history: its day, and what it held, is not changed afterwards. (version → day it went live on the production page,
# number of entries, the last template commit it holds.) A change that really has to touch one edits this table and says why.
SHIPPED = {"0.1.0": ("2026-09-29", 9, "7428b56"), "0.2.0": ("2026-11-04", 1, "2e2f13e"),
           "0.3.0": ("2026-11-23", 5, "a1850fe"), "0.4.0": ("2026-11-27", 13, "3b4aed9")}


def test_a_release_that_has_shipped_keeps_its_day_and_its_entries():
    by_version = {r.version: r for r in changelog.load()}
    for version, (day, n, _) in SHIPPED.items():
        assert (by_version[version].date.isoformat(), len(by_version[version].entries)) == (day, n), version


def test_a_shipped_release_is_not_dated_before_the_last_commit_it_holds():
    """Where there is history to ask (a full clone of the template or of a copy that merged it; the workflow's one-commit checkout
    has none): the day of a release is not earlier than the commit of the newest work in it, so a change that was not live yet
    is not put into a release of an earlier day."""
    git = shutil.which("git")
    if not git:
        pytest.skip("no git")
    for version, (day, _, sha) in SHIPPED.items():
        done = subprocess.run([git, "-C", str(ROOT), "show", "-s", "--format=%cs", sha], capture_output=True, text=True)
        if done.returncode:
            pytest.skip("this checkout does not have the template's history")
        assert done.stdout.strip() <= day, (version, sha, done.stdout)


# The log lists changes to the page and its data, never itself (what its title says, its button, its version numbers).
SELF = ["更新日志", "changelog", "change log", "what's new", "got it", "知道了", "release notes", "release log", "version number", "版本号", "版本记录"]


def test_no_entry_is_about_the_log_itself():
    forbidden = {w.lower() for w in SELF} | {STRINGS[lang][key].lower() for lang in STRINGS for key in ("wn_title", "wn_ack", "wn_see_all")}
    for r in changelog.load():
        for e in r.entries:
            for lang in ("zh", "en"):
                text = (e.title(lang) + " " + e.body(lang)).lower()
                assert not [w for w in forbidden if w in text], (r.version, e.title(lang))


# Quotes in an entry that are not one string of i18n.py, and why. Every other quote is checked against the page's own words below.
NOT_PAGE_TEXT = {
    "数据更新于 11/27 15:11 PST · 3 小时前", "Data updated 11/27 15:11 PST · 3 hours ago",   # the header line, and the age the page script writes after it
    "10/5 周一 12:30", "Mon 10/5 12:30",                      # a date as the page writes it (made by code)
    "提交",                                                    # Canvas's own word for a submission
    "下周五前填问卷", "survey due next Friday",                  # an example of an announcement
}


def page_strings(lang: str) -> list[str]:
    """Every string of i18n.py (the page's, and the ones its script writes) in a language."""
    flat = []
    for table in (STRINGS[lang], JS[lang]):
        for value in table.values():
            flat += [value] if isinstance(value, str) else [v for v in value if isinstance(v, str)]
    return flat


def is_page_text(quote: str, strings: list[str]) -> bool:
    """The quote is a whole string whose {placeholders} are something with a number in it ("Still open · 6d 20h" for "Still open · {t}", not
    "Still open · until when"), or a piece of one in which a number may be any number ("please check" in "Read by AI, please check")."""
    quote = re.sub(r"(?<![A-Za-z])N(?![A-Za-z])", "1", quote)                       # an entry writes N for "some number"
    piece = r"\d+".join(re.escape(part) for part in re.split(r"\d+", quote))
    return any(re.fullmatch(re.sub(r"\\\{\w+\\\}", r"(?=.*\\d).+", re.escape(t)), quote) or re.search(piece, re.sub(r"\{\w+\}", "0", t)) for t in strings)


def test_a_quoted_label_in_an_entry_is_text_the_page_really_has():
    """A zh entry once called a card "下一个截止" (the page says "最近的截止"), quoted a badge "还能交 · 到几点关闭" that does not exist and a
    grade line the page does not write. Whatever an entry puts between quotes is a piece of the page's own text, or is listed above."""
    strings = {lang: page_strings(lang) for lang in ("zh", "en")}
    for r in changelog.load():
        for e in r.entries:
            for lang, quote in (("zh", r"“([^”]+)”"), ("en", r'"([^"]+)"')):
                for q in re.findall(quote, e.title(lang) + " " + e.body(lang)):
                    assert q in NOT_PAGE_TEXT or is_page_text(q, strings[lang]), (r.version, lang, q)


@pytest.mark.parametrize("lang, quote", [("zh", "下一个截止"), ("zh", "还能交 · 到几点关闭"), ("en", "next deadline"), ("en", "Lab 5 graded: 144/150"),
                                         ("zh", "第一周"), ("en", "Due today"), ("zh", "Lab 5 出分了：144/150"), ("en", "Still open · until when")])
def test_the_quote_check_catches_a_label_the_page_does_not_have(lang, quote):
    assert not is_page_text(quote, page_strings(lang))


@pytest.mark.parametrize("lang, quote", [("zh", "最近的截止"), ("zh", "还能交 · 6天20小时"), ("en", "Still open · 6d 20h"), ("en", "Next deadline"),
                                         ("zh", "出分了"), ("en", "Week 1"), ("en", "please check"), ("en", "No due date yet · 3")])
def test_the_quote_check_accepts_the_page_s_own_words_with_any_number(lang, quote):
    assert is_page_text(quote, page_strings(lang))


def test_an_entry_has_a_tag_a_title_and_a_body_in_each_language_and_no_date_of_its_own(tmp_path):
    [r] = changelog.load(write(tmp_path, one_release()))
    [e] = r.entries
    assert (r.version, r.date, e.tag, e.counts, e.title("zh"), e.body("en")) == ("0.4.0", date(2026, 11, 27), "fix", True, "标题", "Body")
    assert not hasattr(e, "date") and not hasattr(e, "id")
    [untagged] = changelog.load(write(tmp_path, one_release(entries=[one_entry(tag="")])))[0].entries
    assert untagged.tag == "" and untagged.counts                             # no tag: it still counts as new
    assert not changelog.load(write(tmp_path, one_release(entries=[one_entry(tag="infra")])))[0].entries[0].counts


@pytest.mark.parametrize("text, why", [
    (one_release(version='"0.4"'), "version must look like"),
    (one_release(version='"v0.4.0"'), "version must look like"),
    (one_release(version='"0.04.0"'), "version must look like"),
    (one_release(version="4"), "version must look like"),
    (one_release(version='""'), "version must look like"),
    (one_release(day='"2026-11-2"'), "date must look like"),
    (one_release(day='"20261127"'), "date must look like"),
    (one_release(day="2026-11-27"), "date must look like"),                       # a TOML date written without quotes
    (one_release(day='"2026-13-40"'), "is not a date"),
    (one_release() + one_release(), "version used twice"),
    (one_release('"0.3.0"') + one_release('"0.4.0"'), "versions go down"),
    (one_release('"0.9.0"') + one_release('"0.10.0"'), "versions go down"),         # by number: as text 0.9.0 is above 0.10.0
    (one_release('"0.4.0"', '"2026-11-26"') + one_release('"0.3.0"', '"2026-11-27"'), "dates never go up"),
    (one_release('"0.4.0"') + one_release('"0.3.0"'), None),                        # fine: the same day twice
    (one_release('"0.10.0"') + one_release('"0.9.0"', '"2026-11-20"'), None),     # fine: numbers
    (one_release(entries=[]), "at least one"),
    (one_release(entries=[]) + "entry = []\n", "at least one"),
    (one_release(extra='notes = "x"\n'), "unknown key notes"),
    (one_release(entries=[one_entry(extra='id = "2026-11-27.01"\n')]), "unknown key id"),
    (one_release(entries=[one_entry(extra='date = "2026-11-27"\n')]), "unknown key date.*its release's"),
    (one_release(entries=[one_entry(extra='tags = "fix"\n')]), "unknown key tags"),
    ('[[entry]]\nid = "2026-11-23.04"\n' + one_entry().replace("[[release.entry]]", ""), "unknown top-level key entry"),
    (one_release(entries=[one_entry(tag="big")]), "tag must be one of"),
    (one_release(entries=[one_entry(tag="", extra="tag = false\n")]), "tag must be one of"),         # not a string: listed() would not know where to put it
    (one_release(entries=[one_entry(tag="", extra="tag = 0\n")]), "tag must be one of"),
    (one_release(entries=[one_entry(tag="", extra="tag = []\n")]), "tag must be one of"),
    (one_release(entries=[one_entry(tag="", extra="tag = {}\n")]), "tag must be one of"),
    (one_release(entries=[one_entry(tag="", extra="tag = true\n")]), "tag must be one of"),
    (one_release(entries=[one_entry(tag="", extra="tag = 1.5\n")]), "tag must be one of"),
    (one_release(version='"0.1٤.0"'), "version must look like"),                                      # a digit of another script: the page script reads none
    (one_release(day='"٢٠٢٦-١١-٢٧"'), "date must look like"),
    ("release = 5\n", "release must be a list"),                                                    # not a list of [[release]] tables
    ('release = "0.4.0"\n', "release must be a list"),
    ('release = { version = "0.4.0", date = "2026-11-27" }\n', "release must be a list"),
    ("release = [5]\n", "must be a table"),
    ("release = false\n", "release must be a list"),
    (one_release(entries=[one_entry(zt="")]), "needs a zh title"),
    (one_release(entries=[one_entry(eb=" ")]), "needs a en title and a en body"),
    (one_release(entries=['[[release.entry]]\nzh = { title = 5, body = "说明" }\nen = { title = "T", body = "B" }\n']), "needs a zh title"),   # a number is no title
    (one_release(entries=['[[release.entry]]\nzh = { title = "标题", body = "说明" }\nen = { title = "T", body = false }\n']), "needs a en title"),
    (one_release(entries=['[[release.entry]]\nzh = "标题"\nen = { title = "T", body = "B" }\n']), "needs a zh title"),
    (one_release(entries=["[[release.entry]]\ntag = \"fix\"\nzh = { title = \"标题\", body = \"说明\" }\n"]), "needs a en title"),
    (one_release(entries=[one_entry(zt="长" * 25)]), "zh title up to 24"),
    (one_release(entries=[one_entry(et="x" * 57)]), "en title up to 56"),
    (one_release(entries=[one_entry(zb="长" * 141)]), "body up to 140"),
    (one_release(entries=[one_entry(eb="x" * 261)]), "body up to 260"),
    (one_release(entries=[one_entry(et="Has 中文")]), "the en text has Chinese"),
    (one_release(entries=[one_entry(eb="Hello，world")]), "the en text has Chinese"),                  # CJK punctuation: the English page may not have it either
    (one_release(entries=[one_entry(eb="Hello\u3000world")]), "the en text has Chinese"),              # the ideographic space
    (one_release(entries=[one_entry(et="Ｈello")]), "the en text has Chinese"),                       # a full-width letter
    (one_release(entries=[one_entry(zt="，，，", zb="。。。")]), "the zh text has no Chinese"),           # punctuation is not a Chinese text
    (one_release(entries=[one_entry(zt="English only", zb="no Chinese")]), "the zh text has no Chinese"),
])
def test_a_mistake_in_the_file_is_an_error_that_names_the_release_and_the_entry(tmp_path, text, why):
    path = write(tmp_path, text)
    if why is None:
        assert changelog.load(path)
        return
    with pytest.raises(ValueError, match=why) as e:
        changelog.load(path)
    assert re.search(r"release \d+ \(", str(e.value)) or "top-level" in str(e.value) or "release must be a list" in str(e.value)


@pytest.mark.parametrize("bad, why", [(one_entry(tag="big"), "tag must be one of"), (one_entry(zt=""), "needs a zh title"),
                                      (one_entry(extra='date = "2026-11-27"\n'), "unknown key date"), (one_entry(et="x" * 57), "en title up to 56")])
def test_a_mistake_in_an_entry_names_the_release_and_the_entry_it_is_in(tmp_path, bad, why):
    text = one_release('"0.5.0"') + one_release('"0.4.0"', entries=[one_entry(), one_entry(), bad])
    with pytest.raises(ValueError, match=rf"release 2 \(0\.4\.0\), entry 3: .*{why}"):
        changelog.load(write(tmp_path, text))


def test_the_check_for_chinese_in_an_english_text_is_the_one_the_english_page_is_held_to():
    """The rule of load() and the rule of tests/test_english.py are written twice: an English entry that passes the first must not turn the
    page into one that fails the second. Every character of the basic plane, both ways."""
    differ = [hex(cp) for cp in range(0x10000) if bool(changelog.CJK.search(chr(cp))) != bool(CJK.search(chr(cp)))]
    assert not differ, differ[:10]
    assert changelog.CJK.search("，") and changelog.CJK.search("\u3000") and changelog.CJK.search("Ｈ") and not changelog.CJK.search("Hello, world - é ü ñ")


@pytest.mark.parametrize("a, b", [("0.10.0", "0.9.0"), ("0.9.1", "0.9.0"), ("1.0.0", "0.99.99"), ("0.0.10", "0.0.9"), ("10.0.0", "9.99.99")])
def test_versions_compare_by_number_component_by_component(a, b):
    assert changelog.version_key(a) > changelog.version_key(b)            # (as text "0.10.0" is below "0.9.0": the mistake this guards against)


@pytest.mark.parametrize("junk", ["0.4", "v0.4.0", "0.4.0.1", "0.04.0", "", "a.b.c", "0.4.0 ", "2026-12-01.02"])
def test_something_that_is_not_a_version_is_refused(junk):
    with pytest.raises(ValueError, match="not a version"):
        changelog.version_key(junk)


def test_a_release_lists_new_first_then_fixes_then_changes_and_behind_the_scenes_last_and_counts_what_it_brought():
    r = LOG[0]
    assert [e.tag for e in r.entries] == ["infra", "tweak", "new", "fix", "fix"]
    assert [e.tag for e in r.listed()] == ["new", "fix", "fix", "tweak", "infra"] and r.tally() == {"new": 1, "fix": 2, "tweak": 1}
    assert LOG[2].tally() == {} and not LOG[2].counts and LOG[1].counts                     # only behind the scenes: nothing to tell
    assert release("1.0.0", "2026-12-01", entry(""), entry("new")).tally() == {"new": 2}      # an untagged entry counts as new
    assert [e.title("en") for e in release("1.0.0", "2026-12-01", entry("fix", "a"), entry("new", "b"), entry("fix", "c"), entry("new", "d")).listed()] == list("bdac")


def test_a_build_survives_a_changelog_it_cannot_read(tmp_path, capsys):
    """The page loses its strip, never more."""
    assert changelog.load_safe(tmp_path / "missing.toml") == []
    assert changelog.load_safe(write(tmp_path, "not = [valid")) == []
    assert changelog.load_safe(write(tmp_path, one_release(entries=[one_entry(tag="big")]))) == []
    assert changelog.load_safe(write(tmp_path, '[[entry]]\nid = "2026-11-23.04"\n')) == []              # the format before versions
    assert changelog.load_safe(write(tmp_path, "release = 5\n")) == []                                    # was a TypeError that stopped the build
    assert changelog.load_safe(write(tmp_path, one_release(entries=[one_entry(tag="", extra="tag = false\n")]))) == []
    out = capsys.readouterr().out
    assert out.count("changelog: not shown") == 6 and "FileNotFoundError" in out and "TOMLDecodeError" in out
    assert len(changelog.load_safe()) >= 5


def test_a_page_is_built_without_a_strip_when_the_log_fails_to_load(build, monkeypatch):
    def boom(path=None):
        raise ValueError("release 1 (0.5.0): broken")
    monkeypatch.setattr(changelog, "load", boom)
    page = build(NOW)
    assert 'id="whatsnew"' not in page.html and page.stats and "Week" in page.week


def test_a_bug_in_drawing_the_strip_costs_the_strip_never_the_page(build, monkeypatch, capsys):
    """changelog.load() has checked the file; whatever it missed (a tag of false once reached listed() and stopped the whole build)."""
    def boom(*args):
        raise KeyError(False)
    monkeypatch.setattr(render_module, "whatsnew_card", boom)
    page = build(NOW, changelog=LOG)
    assert 'id="whatsnew"' not in page.html and page.stats and "Week" in page.week
    assert "changelog: not shown (KeyError" in capsys.readouterr().out


def test_a_check_that_misses_something_still_costs_the_strip_never_the_page(tmp_path, monkeypatch, capsys):
    def boom(data):
        raise TypeError("'int' object is not iterable")
    monkeypatch.setattr(changelog, "parse", boom)
    assert changelog.load_safe() == []
    assert "changelog: not shown (TypeError" in capsys.readouterr().out


ODD = [False, True, 0, 5, -1, 1.5, "", " ", "x", "0.4.0\n", "2026-11-27 ", [], [1], [[]], {}, {"a": 1}, date(2026, 11, 27), datetime(2026, 11, 27, 12), time(12, 30)]
PLACES = [("release",), ("release", 0), ("release", 0, "version"), ("release", 0, "date"), ("release", 0, "entry"), ("release", 0, "entry", 0),
          ("release", 0, "entry", 0, "tag"), ("release", 0, "entry", 0, "zh"), ("release", 0, "entry", 0, "zh", "title"), ("release", 0, "entry", 0, "zh", "body"),
          ("release", 0, "entry", 0, "en"), ("release", 0, "entry", 0, "en", "title"), ("release", 0, "entry", 0, "en", "body"),
          ("release", 1, "version"), ("release", 1, "date"), ("release", 1, "entry", 0, "tag"), ("release", 1, "entry"),
          ("odd",), ("release", 0, "odd"), ("release", 0, "entry", 0, "odd"), ("release", 0, "entry", 0, "zh", "odd")]


@pytest.mark.parametrize("path", PLACES, ids=lambda path: ".".join(map(str, path)))
def test_whatever_value_stands_in_the_file_the_build_gets_a_strip_or_a_refusal_and_never_a_crash(path):
    """Every place of the real file, every kind of TOML value: load() raises ValueError (the build then goes on without the strip) or
    gives releases that the page draws, in both languages, a day by day. Not a KeyError or TypeError later (tag = false, release = 5)."""
    real = tomllib.loads(changelog.FILE.read_text(encoding="utf-8"))
    for value in ODD:
        data = deepcopy(real)
        node = data
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = deepcopy(value)
        try:
            releases = changelog.parse(data)
        except ValueError:
            continue                                                  # refused, with a message that names where
        except Exception as e:                                        # noqa: BLE001
            raise AssertionError(f"{'.'.join(map(str, path))} = {value!r} raised {type(e).__name__}: {e}") from e
        try:
            for lang in ("zh", "en"):
                shown = changelog.as_of(releases, NEWEST.date)
                assert ('id="whatsnew"' in whatsnew_card(shown, NEWEST.date, T(lang))) == bool(shown)         # no release, no strip
                for r in releases:
                    r.listed(), r.tally(), r.counts
        except Exception as e:                                        # noqa: BLE001
            raise AssertionError(f"{'.'.join(map(str, path))} = {value!r} was accepted and then raised {type(e).__name__}: {e}") from e


def test_a_page_for_a_day_in_the_past_has_only_the_releases_dated_by_then():
    releases = changelog.load()
    assert [r.version for r in changelog.as_of(releases, date(2026, 11, 4))] == ["0.2.0", "0.1.0"]
    assert [r.version for r in changelog.as_of(releases, date(2026, 9, 29))] == ["0.1.0"]
    assert changelog.as_of(releases, date(2026, 9, 28)) == []
    assert len(changelog.as_of(releases, date(2099, 1, 1))) == len(releases)
    assert [r.version for r in changelog.as_of(releases, date(2026, 11, 22))][0] == "0.2.0"      # the day before 0.3.0: that release is not there yet


# ---------------------------------------------------------------- where the line is and what it says

def test_the_log_sits_between_the_warnings_and_the_nav_and_is_not_a_section_or_a_warning(build):
    page = build(NOW, FakeCanvas(fail=401), changelog=LOG)
    html = page.html
    assert page.warnings and html.index("alert alert-warning mt-3 mb-0") < html.index('<aside id="whatsnew"') < html.index('<nav class="nav-sticky">')
    assert '<section id="whatsnew"' not in html and html.count('id="whatsnew"') == 1       # the nav's tracking watches section[id]
    assert "alert-warning" not in strip(html) and 'id="changes"' not in strip(html) and not re.search(r"Week \d+ / \d+", strip(html))
    assert '<aside id="whatsnew"' in html and re.search(r'<aside id="whatsnew"[^>]* aria-label="[^"]+">', html)


def test_the_log_is_still_there_when_canvas_or_the_class_registry_fails(build):
    for kw in ({"canvas": FakeCanvas(fail=503)}, {"banner_fail": True}, {"token": False}):
        assert f'data-latest="{LATEST}"' in build(NOW, changelog=LOG, **kw).html, kw


def test_the_page_carries_what_the_script_needs_and_is_built_quiet(build):
    html = build(NOW, changelog=LOG).html
    assert (f'data-built="2026-12-01" data-window="{WHATSNEW_DAYS}" data-shown="{FRESH_SHOWN}" data-latest="{LATEST}"') in html
    assert '<div class="wn-fresh" hidden>' in html and '<details class="wn-hist">' in html          # nothing open, nothing shown
    assert re.search(r'<details class="wn-rel" data-version="0.9.0" data-date="2026-11-17">', html)


@pytest.mark.parametrize("lang, line", [("zh", "更新日志 v0.12.0 2026年12月1日 新增 1 · 修正 2 · 调整 1"),
                                        ("en", "What's new v0.12.0 Dec 1, 2026 1 new · 2 fixes · 1 change")])
def test_the_quiet_line_has_the_title_the_version_the_full_date_and_what_the_version_brought(build, lang, line):
    html = build(NOW, lang=lang, changelog=LOG).html
    summary = re.search(r'<summary class="wn-sum">(.*?)</summary>', html, re.S).group(1)
    assert words(summary) == line
    assert '<span class="badge bg-blue-lt wn-ver">v0.12.0</span>' in summary and summary.count("<svg") == 2        # the sparkles and the chevron
    assert html.count('<summary class="wn-sum">') == 1


def test_a_version_of_only_behind_the_scenes_entries_has_no_count_in_the_line(build):
    html = strip(build(NOW, changelog=[release("0.3.0", "2026-12-01", entry("infra"))]).html)
    assert "wn-count" not in html and "wn-tally" not in html and "v0.3.0" in html


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_history_is_grouped_by_version_newest_first_and_only_the_newest_is_open(build, lang):
    html = strip(build(NOW, lang=lang, changelog=LOG).html)
    assert re.findall(r'<details class="wn-rel" data-version="([^"]+)"', html) == [r.version for r in LOG]
    tags = re.findall(r'<details class="wn-rel"[^>]*>', html)
    assert [" open" in t for t in tags] == [True] + [False] * (len(LOG) - 1)
    t = T(lang)
    for r in LOG:
        assert f'<span class="wn-head">v{r.version} · {t.full(r.date)}</span>' in html


def test_each_entry_is_a_tag_badge_a_title_and_its_text_in_the_order_of_the_page(build):
    html = strip(build(NOW, changelog=LOG).html)
    first = html.split('<details class="wn-rel"')[1]
    rows = re.findall(r'<li class="wn-row" data-tag="(\w*)">(.*?)</li>', first)
    assert [tag for tag, _ in rows] == ["new", "fix", "fix", "tweak", "infra"]                 # not the file's order
    for tag, row in rows:
        assert re.fullmatch(r'<div class="wn-line"><span class="badge bg-[a-z]+-lt">[^<]+</span><b class="wn-et">[^<]+</b></div>'
                            r'<div class="wn-text small text-secondary">[^<]+</div>', row), row
    assert [re.search(r"<b[^>]*>([^<]*)", row).group(1) for _, row in rows] == ["N1", "F1", "F2", "T1", "I1"]
    assert '<span class="badge bg-green-lt">新功能</span>' in rows[0][1] and '<span class="badge bg-secondary-lt">稳定性</span>' in rows[4][1]
    untagged = re.search(r'<li class="wn-row" data-tag="">(.*?)</li>', html).group(1)
    assert "badge" not in untagged and "N5" in untagged                                           # no tag: no badge, and it counts as new


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_version_has_one_date_and_no_entry_row_has_one_of_its_own(build, lang):
    """The user asked for exactly this: the date of a version is written once, in its heading (and in the line, for the newest);
    an entry has no date, in the text, in an attribute, in an aria label or in a tooltip."""
    html = strip(build(NOW, lang=lang, changelog=LOG).html)
    t = T(lang)
    for r in LOG:
        assert html.count(t.full(r.date)) == (2 if r is LOG[0] else 1), r.version              # the newest: the line and its heading
    rows = re.findall(r"<li class=\"wn-row\".*?</li>", html)
    assert len(rows) == sum(len(r.entries) for r in LOG)
    for row in rows:
        assert not re.search(r"wn-date|<time|\btitle=|aria-label|data-date|data-id|datetime|\d{4}", row), row
    assert "wn-date" not in html and 'data-id' not in html
    assert re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"', html) == [r.date.isoformat() for r in LOG]    # one for each version, on the version


def test_the_real_history_has_no_date_on_any_entry_row_either(build):
    """The file grows by a release on top (README): nothing here knows how many releases there are, which one has which entries, or
    that two releases cannot share a day (load() allows it, and a patch release on the day of a version is one)."""
    page = build(REAL_NOW)
    releases = changelog.load()
    shown = releases[:HISTORY_SHOWN]
    rows = re.findall(r"<li class=\"wn-row\".*?</li>", strip(page.html))
    assert len(rows) == sum(len(r.entries) for r in shown)
    assert not [r for r in rows if re.search(r"wn-date|<time|\btitle=|aria-label|data-date|datetime|class=\"[^\"]*\bwn-when", r)]
    for r in shown:       # its heading, and for the day of the newest one the quiet line as well
        assert strip(page.html).count(T("zh").full(r.date)) == sum(x.date == r.date for x in shown) + (r.date == releases[0].date), r.version


def test_the_history_shows_the_newest_twelve_versions_and_says_how_many_there_are(build):
    many = [release(f"0.{n}.0", f"2026-11-{n:02d}", entry()) for n in range(15, 0, -1)]
    for lang, said in (("zh", "最新的 12 个，共 15 个版本"), ("en", "The newest 12 of 15 versions")):
        html = build(NOW, lang=lang, changelog=many).html
        assert html.count('<details class="wn-rel"') == HISTORY_SHOWN == 12
        assert re.findall(r'<details class="wn-rel" data-version="([^"]+)"', html) == [r.version for r in many[:12]]    # the NEWEST twelve, newest first
        assert not [r.version for r in many[12:] if f'data-version="{r.version}"' in html]
        assert words(re.search(r'<div class="wn-all-head[^>]*>(.*?)</div>', html).group(1)) == said
    assert HISTORY_SHOWN == 12
    exact = build(NOW, lang="en", changelog=many[:12]).html
    assert "12 versions in total" in exact
    assert "1 version in total" in build(NOW, lang="en", changelog=many[:1]).html and "共 1 个版本" in build(NOW, changelog=many[:1]).html


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_log_speaks_only_the_pages_language(build, lang):
    html = strip(build(NOW, lang=lang, changelog=LOG).html)
    assert ("说明" in html) == (lang == "zh") and ("Body" in html) == (lang == "en")
    assert bool(CJK.search(html)) == (lang == "zh")
    assert ("更新日志" in html) == (lang == "zh") and ("What&#x27;s new" in html) == (lang == "en")


def test_the_real_changelog_gives_an_english_page_without_chinese(build):
    page = build(REAL_NOW, lang="en")
    assert 'id="whatsnew"' in page.html and not CJK.search(visible_text(page.html))
    assert not CJK.search(strip(page.html)) and T("en").full(NEWEST.date) in strip(page.html) and f"v{NEWEST.version}" in strip(page.html)


def test_a_page_for_a_day_before_the_first_release_has_no_strip(build):
    assert 'id="whatsnew"' not in build(pt("2026-09-28 12:00")).html


def test_a_page_for_a_day_in_the_past_has_the_log_of_its_day_and_its_version(build):
    """An archive page is the page of its day: only the releases dated by then, and the version it had."""
    for day, latest, shown in (("2026-11-04", "0.2.0", ["0.2.0", "0.1.0"]), ("2026-11-24", "0.3.0", ["0.3.0", "0.2.0", "0.1.0"]),
                               ("2026-09-29", "0.1.0", ["0.1.0"])):
        html = build(pt(f"{day} 12:00")).html
        assert f'data-latest="{latest}"' in html and f'data-built="{day}"' in html
        assert re.findall(r'<details class="wn-rel" data-version="([^"]+)"', html) == shown, day
        assert "v0.4.0" not in strip(html) and "v0.5.0" not in strip(html)


def test_text_of_an_entry_is_escaped(build):
    """The title and the body, in the history; the panel is made from the history's text by textContent, so it cannot break out either."""
    html = strip(build(NOW, changelog=[release("0.1.0", "2026-12-01", entry("new", "<b>x</b> & <script>", "a < b & \"c\" 'd' <i>e</i>"))]).html)
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt; &amp; &lt;script&gt;" in html
    assert "<i>e</i>" not in html and "<script" not in html
    assert '>a &lt; b &amp; &quot;c&quot; &#x27;d&#x27; &lt;i&gt;e&lt;/i&gt;</div>' in html            # the body, in its own box, whole


def test_the_changelog_is_not_part_of_the_snapshot_so_it_is_never_a_change(build):
    """The state is compared with the last build's: a release must not show up there as a change ("since last update")."""
    first = build(NOW, changelog=LOG[1:])
    assert "changelog" not in json.dumps(first.data["state"]) and 'data-version="0.12.0"' not in first.html
    second = build(NOW, changelog=LOG, prev=first)
    assert 'id="changes"' not in second.html and "changelog" not in json.dumps(second.data["state"])
    assert 'data-version="0.12.0"' in second.html


def test_the_log_can_be_switched_off(build):
    off = CONFIG + "\n[features]\nwhatsnew = false\n"
    assert 'id="whatsnew"' not in build(NOW, config=off, changelog=LOG).html
    assert 'id="whatsnew"' in build(NOW, changelog=LOG).html


TEMPLATE_HTML = (ROOT / "purrfessor" / "templates" / "page.html").read_text(encoding="utf-8")


def test_the_page_script_has_the_pure_functions_the_tests_below_run():
    assert all(f"function {name}(" in TEMPLATE_HTML for name in ("wnParse", "wnNewer", "whatsNew", "whatsNewAck")) and "setv" in TEMPLATE_HTML
    assert re.search(r'function put\(k, v\) \{ try \{ v \? ls\.setItem\(k, "1"\)', TEMPLATE_HTML)          # put() still only stores "1"
    assert 'var SEEN = "purrfessor-whatsnew-seen"' in TEMPLATE_HTML


def test_the_line_is_44_px_high_never_wraps_and_cuts_its_date_with_an_ellipsis_before_it_would_wrap():
    css = TEMPLATE_HTML
    assert re.search(r"\.wn-sum, \.wn-rh \{[^}]*min-height: 2\.75rem", css)                             # 44 px, a thumb
    assert re.search(r"\.wn-sum \.wn-when \{[^}]*min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;", css)
    assert re.search(r"\.wn-sum \.wn-name, \.wn-sum \.wn-ver \{ flex: none; \}", css)
    assert re.search(r"@media \(min-width: 576px\) \{ \.wn-sum \.wn-count \{ display: block; \} \}", css)
    assert re.search(r"\.wn-sum:focus-visible, [^{]*\{ outline: 2px solid var\(--ring\)", css) and "wn-date" not in css


# ---------------------------------------------------------------- the decision: pure functions, on a table

B = "2026-12-01"
RELEASES = json.dumps([{"version": r.version, "date": r.date.isoformat(), "tags": [e.tag for e in r.entries]} for r in LOG])

NEW_CASES = [
    ("nothing stored: the window decides, and counts 0.11.0, 0.10.0 (nothing to see, but a version) and 0.9.0", "null", "0.12.0", 3),
    ("the page's version", '"0.12.0"', None, 0),
    ("a version newer than the page (an old page, a snapshot)", '"0.13.0"', None, 0),
    ("a much newer one", '"1.0.0"', None, 0),
    ("the one before: only the newest is new", '"0.11.0"', "0.12.0", 0),
    ("0.10.0: numbers, not text (as text 0.9.0 is above 0.12.0)", '"0.10.0"', "0.12.0", 1),
    ("0.9.0 seen: 0.11.0 and 0.10.0 were missed, an infra-only version is a version", '"0.9.0"', "0.12.0", 2),
    ("0.2.0 seen: the window does not limit what was missed (0.8.0 is a day outside it)", '"0.2.0"', "0.12.0", 4),
    ("an old id of the first changelog", '"2026-12-01.02"', "0.12.0", 3),
    ("garbage: yes", '"yes"', "0.12.0", 3),
    ("garbage: empty", '""', "0.12.0", 3),
    ("garbage: two numbers", '"0.12"', "0.12.0", 3),
    ("garbage: a v in front", '"v0.12.0"', "0.12.0", 3),
    ("garbage: a space after", '"0.12.0 "', "0.12.0", 3),
    ("garbage: a newline after", '"0.12.0\\n"', "0.12.0", 3),
    ("garbage: four numbers", '"0.12.0.1"', "0.12.0", 3),
    ("garbage: a date", '"2026-12-01"', "0.12.0", 3),
    ("garbage: a number", '"20261201"', "0.12.0", 3),
    ("garbage: letters", '"a.b.c"', "0.12.0", 3),
    ("garbage: a number, not a string", "12", "0.12.0", 3),
]


@needs_chrome
def test_what_is_new_is_decided_by_a_pure_function_on_these_cases(build, tmp_path):
    """The newest version that has something to see, went live within 14 days of the page's build day and is newer than what this device
    stored, and how many earlier ones are unseen as well; what is stored but is not a version counts as nothing. 0.10.0 is above 0.9.0."""
    probe = "[" + ",".join(f"whatsNew({RELEASES}, {seen}, '{B}', {WHATSNEW_DAYS})" for _, seen, _, _ in NEW_CASES) + "]"
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe)
    for (name, _, version, earlier), have in zip(NEW_CASES, got):
        assert (have["release"] and have["release"]["version"], have["earlier"]) == (version, earlier), name


@needs_chrome
def test_the_window_edge_the_tags_and_a_newest_version_with_nothing_to_see(build, tmp_path):
    def rels(*items):                                           # (version, day, tags…)
        return json.dumps([{"version": v, "date": d, "tags": list(tags)} for v, d, *tags in items])
    cases = [
        ("day 14 counts", rels(("0.2.0", "2026-11-17", "fix")), "0.2.0"),
        ("day 15 does not", rels(("0.2.0", "2026-11-16", "fix")), None),
        ("an untagged entry counts", rels(("0.2.0", "2026-11-30", "")), "0.2.0"),
        ("behind the scenes never does", rels(("0.2.0", "2026-11-30", "infra", "infra")), None),
        ("one visible entry among them is enough", rels(("0.2.0", "2026-11-30", "infra", "tweak")), "0.2.0"),
        ("an infra-only newest version: the newest with something to see is told", rels(("0.3.0", "2026-12-01", "infra"), ("0.2.0", "2026-11-30", "new")), "0.2.0"),
        ("nothing at all", "[]", None),
        ("a bad version in the log is skipped", rels(("x.y", "2026-12-01", "new"), ("0.2.0", "2026-11-30", "new")), "0.2.0"),
    ]
    probe = "[" + ",".join(f"whatsNew({r}, null, '{B}', 14)" for _, r, _ in cases) + "]"
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe)
    for (name, _, version), have in zip(cases, got):
        assert (have["release"] or {}).get("version") == version, name
    assert got[5]["earlier"] == 0


@needs_chrome
def test_the_versions_the_history_does_not_list_are_counted_as_missed_too(build, tmp_path):
    """The count is of what this device missed, not of what the page happens to draw: the history lists the newest 12, and the window is
    for what to tell about. (It used to say 11 with 15 versions and nothing stored, and 2 for a device that had missed 3.)"""
    rels = json.dumps([{"version": f"0.{n}.0", "date": f"2026-11-{n + 10:02d}", "tags": ["new"]} for n in range(15, 3, -1)])     # what is drawn: 0.15.0 to 0.4.0
    older = '["0.3.0", "0.2.0", "0.1.0"]'
    cases = [("0.1.0 seen: all 14 newer ones, the 11 listed and 2 not (0.1.0 itself is not)", '"0.1.0"', older, 13),
             ("0.3.0 seen: nothing older than it is missed", '"0.3.0"', older, 11),
             ("0.2.0 seen: one of the unlisted", '"0.2.0"', older, 12),
             ("nothing seen: the window decides, the unlisted are not counted", "null", older, 8),
             ("a version newer than the told one is not earlier", '"0.1.0"', '["0.99.0", "0.2.0"]', 12),
             ("no list", '"0.1.0"', "undefined", 11), ("a bad entry in the list is skipped", '"0.1.0"', '["x", "0.2.0", ""]', 12)]
    probe = "[" + ",".join(f"whatsNew({rels}, {seen}, '{B}', {WHATSNEW_DAYS}, {old})" for _, seen, old, _ in cases) + "]"
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe)
    for (name, _, _, earlier), have in zip(cases, got):
        assert (have["release"]["version"], have["earlier"]) == ("0.15.0", earlier), name


def test_a_history_that_is_cut_tells_the_script_which_versions_it_does_not_list(build):
    many = [release(f"0.{n}.0", f"2026-11-{n + 10:02d}", entry()) for n in range(15, 0, -1)]
    assert re.search(r'<aside id="whatsnew"[^>]* data-older="0\.3\.0 0\.2\.0 0\.1\.0"', build(NOW, changelog=many).html)
    assert "data-older" not in build(NOW, changelog=many[:12]).html and "data-older" not in build(NOW, changelog=LOG).html


@needs_chrome
def test_a_device_that_missed_more_versions_than_the_history_lists_is_told_how_many(build, tmp_path):
    many = [release(f"0.{n}.0", f"2026-11-{n + 10:02d}", entry("new", f"N{n}")) for n in range(15, 0, -1)]
    page = build(NOW, changelog=many)
    for n, (store, earlier, said) in enumerate([(STORE % (KEY, '"0.1.0"'), "13", "更早的 13 个版本你还没看过"), (CLEAR, "8", "更早的 8 个版本你还没看过")]):
        (tmp_path / str(n)).mkdir()
        got = run_page(page, tmp_path / str(n), NOW, STATE, init=store)
        assert got["head"].startswith("v0.15.0") and got["earlier"] == said, (earlier, got)


ACK_CASES = [(None, "0.12.0", "0.12.0"), ("0.9.0", "0.12.0", "0.12.0"), ("0.11.0", "0.12.0", "0.12.0"), ("0.12.0", "0.12.0", None),
             ("0.13.0", "0.12.0", None), ("0.10.0", "0.9.0", None), ("0.9.0", "0.10.0", "0.10.0"), ("1.0.0", "0.99.99", None),
             ("yes", "0.5.0", "0.5.0"), ("", "0.5.0", "0.5.0"), ("0.5", "0.5.0", "0.5.0"), ("2026-12-01.02", "0.5.0", "0.5.0"),
             ("0.5.0 ", "0.5.0", "0.5.0"), ("0.5.0", "not a version", None), (None, "", None)]


@needs_chrome
def test_got_it_stores_the_newest_version_and_never_a_smaller_one(build, tmp_path):
    probe = "[" + ",".join(f"whatsNewAck({json.dumps(seen)}, {json.dumps(latest)})" for seen, latest, _ in ACK_CASES) + "]"
    assert run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe) == [want for _, _, want in ACK_CASES]


# ---------------------------------------------------------------- the page: what this device is told

STATE = ("({hidden: document.querySelector('.wn-fresh').hidden, head: document.querySelector('.wn-fresh-head').textContent,"
         " titles: [].map.call(document.querySelectorAll('.wn-list li'), function (l) { return l.lastChild.textContent; }),"
         " tags: [].map.call(document.querySelectorAll('.wn-list li'), function (l) { return l.dataset.tag; }),"
         " badges: [].map.call(document.querySelectorAll('.wn-list li'), function (l) { var b = l.querySelector('.badge'); return b ? b.textContent : ''; }),"
         " rest: document.querySelector('.wn-rest').textContent, earlier: document.querySelector('.wn-earlier').textContent,"
         " more: !document.querySelector('.wn-more').hidden, open: document.querySelector('.wn-hist').open,"
         " key: localStorage.getItem('" + KEY + "')})")
STORE = "localStorage.setItem('%s', %s);"
CLEAR = f"localStorage.removeItem('{KEY}');"
CLICK = "document.querySelector('.wn-ack').click();"


def seen(page, tmp_path, store: str, name: str, **kw):
    sub = tmp_path / name
    sub.mkdir()
    return run_page(page, sub, NOW, STATE, init=store, **kw)


@needs_chrome
def test_a_device_that_has_seen_nothing_is_told_the_newest_version_and_what_it_brought(build, tmp_path):
    got = seen(build(NOW, changelog=LOG), tmp_path, CLEAR, "a")
    assert got == {"hidden": False, "head": "v0.12.0 · 2026年12月1日", "titles": ["N1", "F1", "F2"], "tags": ["new", "fix", "fix"],
                   "badges": ["新功能", "修正", "修正"], "rest": "还有 2 项", "earlier": "更早的 3 个版本你还没看过", "more": True,
                   "open": False, "key": None}                                # what is new first; the full history stays closed
    assert FRESH_SHOWN == 3


@needs_chrome
def test_the_english_page_is_told_in_english(build, tmp_path):
    got = seen(build(NOW, lang="en", changelog=LOG), tmp_path, CLEAR, "a")
    assert got["head"] == "v0.12.0 · Dec 1, 2026" and got["rest"] == "+2 more" and got["earlier"] == "3 earlier versions you have not seen"
    assert got["badges"] == ["New", "Fix", "Fix"] and not CJK.search(json.dumps(got))
    one = seen(build(NOW, lang="en", changelog=LOG), tmp_path, STORE % (KEY, '"0.10.0"'), "b")
    assert one["earlier"] == "1 earlier version you have not seen"


@needs_chrome
def test_a_device_that_has_seen_the_newest_version_is_not_told_anything(build, tmp_path):
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, '"0.12.0"'), "a")
    assert got["hidden"] is True and got["key"] == "0.12.0" and got["titles"] == []


@needs_chrome
@pytest.mark.parametrize("stored, earlier", [("0.11.0", ""), ("0.10.0", "更早的 1 个版本你还没看过"), ("0.9.0", "更早的 2 个版本你还没看过"),
                                              ("0.2.0", "更早的 4 个版本你还没看过")])
def test_a_device_is_told_about_the_newest_version_and_how_many_earlier_ones_it_missed(build, tmp_path, stored, earlier):
    """0.9.0 is above 0.12.0 as text: with that comparison the device that stored it would be told nothing."""
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, json.dumps(stored)), "a")
    assert got["hidden"] is False and got["head"] == "v0.12.0 · 2026年12月1日" and got["earlier"] == earlier and got["titles"] == ["N1", "F1", "F2"]


@needs_chrome
@pytest.mark.parametrize("garbage", ["yes", "2026-12-01.02", "2026-12-01", "", "0.12", "v0.12.0", "0.12.0 ", "99999999.99"])
def test_a_stored_value_that_is_not_a_version_counts_as_nothing_seen(build, tmp_path, garbage):
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, json.dumps(garbage)), "a")
    assert got["hidden"] is False and got["head"] == "v0.12.0 · 2026年12月1日" and got["earlier"] == "更早的 3 个版本你还没看过"


@needs_chrome
def test_a_small_version_lists_all_it_has_and_offers_no_more(build, tmp_path):
    log = [release("0.2.0", "2026-12-01", entry("fix", "F1"), entry("new", "N1"))]
    got = seen(build(NOW, changelog=log), tmp_path, CLEAR, "a")
    assert got["titles"] == ["N1", "F1"] and got["more"] is False and got["rest"] == "" and got["earlier"] == ""
    (tmp_path / "b").mkdir()
    assert run_page(build(NOW, changelog=log), tmp_path / "b", NOW, "document.querySelector('.wn-open').hidden", init=CLEAR) is True


@needs_chrome
def test_a_version_of_only_behind_the_scenes_entries_is_not_news(build, tmp_path):
    log = [release("0.3.0", "2026-12-01", entry("infra", "I1")), release("0.2.0", "2026-11-27", entry("new", "N1"))]
    got = seen(build(NOW, changelog=log), tmp_path, STORE % (KEY, '"0.2.0"'), "a")
    assert got["hidden"] is True
    told = seen(build(NOW, changelog=log), tmp_path, CLEAR, "b")
    assert told["head"] == "v0.2.0 · 2026年11月27日" and told["titles"] == ["N1"]                   # the newest one with something to see


@needs_chrome
def test_got_it_hides_the_panel_and_stores_the_newest_version_of_the_page(build, tmp_path):
    """One page, one Chrome: what the click stored is read back by the same pure function the page runs on its next visit, which first told
    about 0.11.0 and then finds nothing. (A second Chrome on the same profile would depend on when the first one wrote its storage to disk:
    a flake in the deploy's gate.)"""
    log = [release("0.12.0", "2026-12-01", entry("infra")), *LOG[1:]]                    # the page's version is not the one told about
    rels = json.dumps([{"version": r.version, "date": r.date.isoformat(), "tags": [e.tag for e in r.entries]} for r in log])
    decide = f"whatsNew({rels}, localStorage.getItem('{KEY}'), '{B}', {WHATSNEW_DAYS}).release"
    got = run_page(build(NOW, changelog=log), tmp_path, NOW, "({state: " + STATE + ", before: window.__before, after: " + decide + "})", init=CLEAR,
                   steps=[(1000, f"window.__before = {decide} && {decide}.version;"), (1500, CLICK)])
    assert got["state"]["hidden"] is True and got["state"]["key"] == "0.12.0"
    assert got["before"] == "0.11.0" and got["after"] is None            # told before the click; the stored version makes the next visit quiet


@needs_chrome
def test_got_it_hands_the_keyboard_to_the_line(build, tmp_path):
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, "document.activeElement.className", init=CLEAR,
                   steps=[(1500, "document.querySelector('.wn-ack').focus(); document.querySelector('.wn-ack').click();")])
    assert got == "wn-sum"


@needs_chrome
def test_got_it_replaces_garbage_an_old_id_and_an_older_version_but_a_newer_one_stays(build, tmp_path):
    page = build(NOW, changelog=LOG)
    for n, (stored, want) in enumerate([("yes", "0.12.0"), ("2026-12-01.02", "0.12.0"), ("0.9.0", "0.12.0"), ("0.2.0", "0.12.0")]):
        sub = tmp_path / f"c{n}"
        sub.mkdir()
        got = run_page(page, sub, NOW, STATE, init=STORE % (KEY, json.dumps(stored)), steps=[(1500, CLICK)])
        assert got["key"] == want and got["hidden"] is True, stored
    sub = tmp_path / "newer"
    sub.mkdir()
    got = run_page(page, sub, NOW, STATE, init=STORE % (KEY, '"0.13.0"'),
                   steps=[(1500, "document.querySelector('.wn-fresh').hidden = false; " + CLICK)])
    assert got["key"] == "0.13.0"                                 # a click on a panel that should not be there still never writes a smaller version


@needs_chrome
def test_see_all_opens_the_history(build, tmp_path):
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, "({open: document.querySelector('.wn-hist').open, hidden: document.querySelector('.wn-fresh').hidden})",
                   init=CLEAR, steps=[(1500, "document.querySelector('.wn-open').click();")])
    assert got == {"open": True, "hidden": False}                  # the panel stays until "Got it"


@needs_chrome
def test_with_the_device_store_blocked_the_window_decides_and_got_it_works_for_the_visit(build, tmp_path):
    page = build(NOW, changelog=LOG)
    sub = tmp_path / "a"
    sub.mkdir()
    probe = "({hidden: document.querySelector('.wn-fresh').hidden, head: document.querySelector('.wn-fresh-head').textContent})"
    got = run_page(page, sub, NOW, probe, blocked_storage=True)
    assert got == {"hidden": False, "head": "v0.12.0 · 2026年12月1日"}                      # versions within 14 days of the page's day
    sub2 = tmp_path / "b"
    sub2.mkdir()
    after = run_page(page, sub2, NOW, probe, blocked_storage=True, steps=[(1500, CLICK)])
    assert after["hidden"] is True


@needs_chrome
def test_a_snapshot_page_keeps_the_log_of_its_day_reads_nothing_and_writes_nothing(build, tmp_path):
    sub = tmp_path / "a"
    sub.mkdir()
    got = run_page(build(NOW, changelog=LOG), sub, NOW, STATE, init=CLEAR, name="archive/2026-12-01.html")
    assert got["hidden"] is True and got["key"] is None and got["titles"] == []
    again = run_page(build(NOW, changelog=LOG), sub, NOW, STATE, init="", name="archive/2026-12-01.html",
                     steps=[(1500, "document.querySelector('.wn-fresh').hidden = false; " + CLICK)])
    assert again["key"] is None                       # even a click on the panel does nothing: the script never wired it up


@needs_chrome
def test_the_page_still_works_with_no_strip_at_all(build, tmp_path):
    got = run_page(build(NOW, changelog=[]), tmp_path, NOW, "document.querySelector('#next-due .next-title').textContent")
    assert got and got != "加载中…"


# ---------------------------------------------------------------- how it looks (the real Tabler CSS)

TODO_TOP = "Math.round(document.querySelector('#todo').getBoundingClientRect().top + window.scrollY)"
LINE = """(function () {
  var s = document.querySelector('.wn-sum'), r = s.getBoundingClientRect(), when = s.querySelector('.wn-when'), count = s.querySelector('.wn-count');
  var kids = [].map.call(s.children, function (c) { var b = c.getBoundingClientRect(), cs = getComputedStyle(c);
    return { cls: String(c.getAttribute('class')), shown: cs.display !== 'none', top: b.top, bottom: b.bottom, right: b.right }; });
  return { h: r.height, aside: document.querySelector('#whatsnew').getBoundingClientRect().height, kids: kids, top: r.top, bottom: r.bottom, right: r.right,
           cut: when.scrollWidth > when.clientWidth, count: count ? getComputedStyle(count).display : null, countCut: count ? count.scrollWidth > count.clientWidth : null,
           sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, tab: s.tabIndex };
})()"""
QUIET = STORE % (KEY, json.dumps(NEWEST.version))              # this device has seen the real newest version


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 360, 390, 1280])
def test_the_quiet_line_is_one_44_px_line_that_never_wraps_or_scrolls_sideways(build, tmp_path, width, lang):
    """Title, version, full date (and, on a wide screen, the count), one line from 320 px up; from 360 px nothing is even cut."""
    got = run_page(build(REAL_NOW, lang=lang), tmp_path, REAL_NOW, LINE, size=(width, 900), cdn=True, init=QUIET)
    assert 44 <= got["h"] <= 48, got                                         # a thumb can hit it; one line, not two
    for kid in got["kids"]:
        if kid["shown"]:
            assert got["top"] - 0.5 <= kid["top"] and kid["bottom"] <= got["bottom"] + 0.5 and kid["right"] <= got["right"] + 0.5, (kid, got)
    assert got["sw"] <= got["cw"] and got["tab"] == 0, got
    assert got["count"] == ("block" if width >= 576 else "none")              # the count is for a wide screen
    if width >= 360:
        assert got["cut"] is False and not got["countCut"], got
    assert got["aside"] == got["h"]                                           # nothing else is in the line's box


@needs_chrome
@needs_cdn
def test_the_quiet_line_moves_the_todo_list_down_by_less_than_two_lines(build, tmp_path):
    """Quiet = this device has seen the newest. One 44 px line flush between the header's lines and the nav (the nav's padding is its gap):
    the to-do list moves down by 28 px, the line minus the 16 px the nav's margin was (the same from 320 to 1280 px, in both languages;
    the numbers are in the page's CSS comment). Not zero, and above 28 px fails."""
    (tmp_path / "off").mkdir()
    (tmp_path / "on").mkdir()
    off = run_page(build(REAL_NOW, config=CONFIG + "\n[features]\nwhatsnew = false\n"), tmp_path / "off", REAL_NOW, TODO_TOP, size=(390, 900), cdn=True)
    on = run_page(build(REAL_NOW), tmp_path / "on", REAL_NOW, TODO_TOP, size=(390, 900), cdn=True, init=QUIET)
    assert 0 < on - off <= 28, (on, off)


@needs_chrome
@needs_cdn
def test_the_line_has_a_visible_focus_outline_and_is_a_real_summary(build, tmp_path):
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW,
                   "(function () { var s = document.querySelector('.wn-sum'); s.focus(); var c = getComputedStyle(document.activeElement);"
                   " return { tag: s.tagName, parent: s.parentNode.tagName, focus: document.activeElement === s, vis: s.matches(':focus-visible'),"
                   " style: c.outlineStyle, width: parseFloat(c.outlineWidth), color: c.outlineColor, aria: document.querySelector('#whatsnew').getAttribute('aria-label') }; })()",
                   cdn=True)
    assert got["tag"] == "SUMMARY" and got["parent"] == "DETAILS" and got["focus"] is True       # native: Tab reaches it, Enter and Space open it
    assert got["style"] == "solid" and got["width"] >= 2 and got["color"] != "rgba(0, 0, 0, 0)" and got["aria"]


OPEN_ALL = "document.querySelectorAll('#whatsnew details').forEach(function (d) { d.open = true; });"
PANEL = ("({panel: document.querySelector('.wn-fresh').getBoundingClientRect().height, ack: document.querySelector('.wn-ack').getBoundingClientRect().height,"
         " open: document.querySelector('.wn-open').getBoundingClientRect().height,"
         " heads: [].map.call(document.querySelectorAll('.wn-rh'), function (h) { return h.getBoundingClientRect().height; }),"
         " sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,"
         " wide: [].filter.call(document.querySelectorAll('#whatsnew *'), function (e) { return e.getBoundingClientRect().right > document.documentElement.clientWidth + 0.5; }).length,"
         " all: document.querySelector('.wn-all').getBoundingClientRect().height})")


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_the_panel_and_the_open_history_fit_the_screen_without_scrolling_sideways(build, tmp_path, lang, width):
    got = run_page(build(REAL_NOW, lang=lang), tmp_path, REAL_NOW, PANEL, size=(width, 900), cdn=True, init=CLEAR, steps=[(1500, OPEN_ALL)])
    assert got["sw"] <= got["cw"] and got["wide"] == 0, got
    assert 0 < got["panel"] < 330 and got["ack"] >= 44 and got["open"] >= 44, got           # the two controls of the panel are thumb-sized
    assert got["heads"] and min(got["heads"]) >= 44 and got["all"] > 800, got               # every version heading is a thumb-sized summary


LONG = "https://example.com/" + "ab/" * 80                 # 260 characters with no place to break
WORD = "Unbreakable" * 5 + "x"                              # 56 characters: the longest title the file allows


def test_the_text_of_an_entry_may_break_inside_a_word():
    assert re.search(r"\.wn-et, \.wn-text, \.wn-list li > span:not\(\.badge\) \{ overflow-wrap: anywhere; \}", TEMPLATE_HTML)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("width", [320, 390, 768])
def test_one_word_longer_than_the_line_wraps_instead_of_widening_the_page(build, tmp_path, width):
    """The length limits do not stop it: a 260-character link has no place to break, and used to make the whole page scroll sideways
    (the history 1500 px wide, the page 1521) with the history open, and a 56-letter title did the same in the panel."""
    log = [release("0.2.0", "2026-12-01", Entry("new", {"zh": (WORD[:24], "说" + LONG[:139]), "en": (WORD, LONG[:260])})), release("0.1.0", "2026-11-04")]
    assert len(WORD) == 56 and len(LONG) >= 260
    for n, lang in enumerate(("zh", "en")):
        (tmp_path / lang).mkdir()
        got = run_page(build(NOW, lang=lang, changelog=log), tmp_path / lang, NOW, PANEL, size=(width, 900), cdn=True, init=CLEAR, steps=[(1500, OPEN_ALL)])
        assert got["sw"] <= got["cw"] and got["wide"] == 0, (lang, got)


def contrast_probe() -> str:
    return MEASURE.replace("'.cls.past, .task.checked'", "'#whatsnew'")


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_every_text_of_the_log_reaches_4_5_in_light_and_dark(build, tmp_path, scheme, lang):
    """Measured in Chrome with Tabler's real CSS as the page draws it, with the panel shown and every version open: the line, the version
    badge, the tag badges, the quieter behind-the-scenes rows, the buttons and the grey text of an entry."""
    init = FAKE_SCHEME.replace("__dark = false", f"__dark = {str(scheme == 'dark').lower()}") + CLEAR
    log = changelog.load()                                   # the real log, but the newest version is short enough for the panel to list a behind-the-scenes entry too
    quiet = next((e for r in log for e in r.entries if e.tag == "infra"), entry("infra"))        # whichever release has one: the file grows by a release on top
    log[0] = Release(log[0].version, log[0].date, (*[e for e in log[0].listed() if e.counts][:2], quiet))
    told = next((r for r in log if r.counts and r.date >= REAL_NOW.date() - timedelta(days=WHATSNEW_DAYS)), None)       # the version the panel is about
    badges = sum(e.tag == "infra" for e in (told.listed()[:FRESH_SHOWN] if told else [])) + sum(e.tag == "infra" for r in log[:HISTORY_SHOWN] for e in r.entries)
    got = run_page(build(REAL_NOW, lang=lang, changelog=log), tmp_path, REAL_NOW, contrast_probe(), steps=[(1500, OPEN_ALL)], size=(390, 900), cdn=True, init=init)
    assert got["theme"] == scheme and got["rows"] == 1 and len(got["texts"]) >= 60, len(got["texts"])
    low = [t for t in got["texts"] if t["ratio"] < 4.5]
    assert not low, low
    assert {f"v{NEWEST.version}", "知道了" if lang == "zh" else "Got it", "看全部" if lang == "zh" else "See all"} <= {t["text"] for t in got["texts"]}
    assert len([t for t in got["texts"] if t["text"] in ("稳定性", "Reliability")]) == badges >= 2         # the behind-the-scenes badge: in the panel and in each version that has one
