"""The changelog strip: the file is valid and ships with the package, the strip sits where it should and says one language, and the
page script decides what is new from what this device has seen (the decision is two pure functions, tested on a table of cases;
the rest runs in Chrome). 更新日志条：文件格式、随包发布、位置和语言；“什么算新”是两个纯函数，用一张表测试，其余在 Chrome 里跑。"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from importlib import resources
from pathlib import Path

import pytest
from browser import PLAIN, needs_cdn, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, pt
from test_english import CJK, visible_text

from purrfessor import changelog
from purrfessor.changelog import Entry
from purrfessor.render import FRESH_SHOWN, HISTORY_SHOWN, WHATSNEW_DAYS

NOW = pt("2026-12-01 12:00")
KEY = "purrfessor-whatsnew-seen"


def entry(id_: str, tag: str = "new", title: str = "", body: str = "") -> Entry:
    return Entry(id_, tag, {"zh": (title or f"中文标题 {id_}", body or "说明"), "en": (title or f"English title {id_}", body or "Body")})


# newest first. Built on 12/1: the window starts 11/17. 11-20.01 is behind the scenes, 11-10.01 is older than the window.
LOG = [entry("2026-12-01.02", "new"), entry("2026-12-01.01", "fix"), entry("2026-11-27.01", "infra"), entry("2026-11-25.01", "tweak"),
       entry("2026-11-20.02", ""), entry("2026-11-20.01", "infra"), entry("2026-11-10.01", "new")]


# ---------------------------------------------------------------- the file

def test_the_real_changelog_is_valid_and_has_both_languages():
    entries = changelog.load()
    assert len(entries) >= 20
    assert [e.id for e in entries] == sorted((e.id for e in entries), reverse=True)
    assert any(not e.counts for e in entries) and any(e.counts for e in entries)
    for e in entries:
        assert CJK.search(e.title("zh") + e.body("zh")) and not CJK.search(e.title("en") + e.body("en")), e.id
    assert {e.tag for e in entries} <= {*changelog.TAGS, ""}


def dated_in_the_future(entries: list[Entry]) -> list[str]:
    """The ids dated after tomorrow on the real clock: a typo (2026-12-17 for 12-07). Tomorrow is allowed because the day of
    whoever wrote the entry can be a day ahead of the runner's (UTC). The clock is the real one, not a date written into this
    file: this test is part of the deploy gate, and a fixed bound would stop every deploy at the first entry dated after it."""
    return [e.id for e in entries if e.date > date.today() + timedelta(days=1)]


def test_the_real_changelog_covers_every_day_the_work_was_done_and_nothing_is_dated_in_the_future():
    entries = changelog.load()
    assert {date(2026, 11, 4), date(2026, 11, 23), date(2026, 11, 27), date(2026, 12, 1)} <= {e.date for e in entries}
    assert dated_in_the_future(entries) == []


def test_an_entry_added_today_on_top_of_the_real_file_passes_the_same_checks_and_a_typo_in_the_date_does_not(tmp_path):
    """The README tells whoever changes the template to add an entry in the same commit: the first one dated after the file was
    written must not stop the deploy (it did, while the check had a date written into it)."""
    today, real = date.today(), changelog.FILE.read_text(encoding="utf-8")
    entries = changelog.load(write(tmp_path, one(id_=f"{today.isoformat()}.99") + real))
    assert entries[0].id == f"{today.isoformat()}.99" and dated_in_the_future(entries) == []
    ahead = f"{(today + timedelta(days=10)).isoformat()}.01"
    assert dated_in_the_future(changelog.load(write(tmp_path, one(id_=ahead) + real))) == [ahead]
    assert dated_in_the_future(changelog.load(write(tmp_path, one(id_=f"{(today + timedelta(days=1)).isoformat()}.01") + real))) == []


def test_the_changelog_file_is_inside_the_package_so_that_a_plain_pip_install_ships_it():
    """The workflow installs with `pip install .` (not editable): a file next to the README would be missing there."""
    shipped = resources.files("purrfessor") / "changelog.toml"
    assert shipped.is_file() and shipped.read_text(encoding="utf-8") == changelog.FILE.read_text(encoding="utf-8")


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "log.toml"
    path.write_text(text, encoding="utf-8")
    return path


ONE = '''[[entry]]
id = "{id}"
{tag}zh = {{ title = "{zt}", body = "{zb}" }}
en = {{ title = "{et}", body = "{eb}" }}
'''


def one(id_="2026-11-23.04", tag='tag = "fix"\n', zt="标题", zb="说明", et="Title", eb="Body"):
    return ONE.format(id=id_, tag=tag, zt=zt, zb=zb, et=et, eb=eb)


def test_an_entry_has_an_id_an_optional_tag_and_a_title_and_body_in_each_language(tmp_path):
    [e] = changelog.load(write(tmp_path, one()))
    assert (e.id, e.tag, e.date, e.counts, e.title("zh"), e.body("en")) == ("2026-11-23.04", "fix", date(2026, 11, 23), True, "标题", "Body")
    [untagged] = changelog.load(write(tmp_path, one(tag="")))
    assert untagged.tag == "" and untagged.counts                            # no tag: it still counts as new
    [infra] = changelog.load(write(tmp_path, one(tag='tag = "infra"\n')))
    assert not infra.counts


@pytest.mark.parametrize("text, why", [
    (one(id_="2026-11-23"), "id must look like"),
    (one(id_="23-11-2026.01"), "id must look like"),
    (one(id_="2026-13-40.01"), "is not a date"),
    (one(tag='tag = "big"\n'), "tag must be one of"),
    (one() + one(), "id used twice"),
    (one(id_="2026-11-23.01") + one(id_="2026-11-23.02"), "newest first"),
    (one(id_="2026-11-23.01") + one(id_="2026-11-22.09"), None),                  # fine: newest first
    (one(zt=""), "needs a zh title"),
    (one(eb=" "), "needs a en title and a en body"),
    (one(zt="长" * 25), "zh title up to 24"),
    (one(et="x" * 57), "en title up to 56"),
    (one(zb="长" * 141), "body up to 140"),
    (one(eb="x" * 261), "body up to 260"),
    (one(et="Has 中文"), "the en text has Chinese"),
    (one(zt="English only", zb="no Chinese"), "the zh text has no Chinese"),
    (one(zb="用 {{BODY}} 占位符"), "placeholder of the page template"),
    ("[[entry]]\nid = \"2026-11-23.04\"\nzh = { title = \"标题\", body = \"说明\" }\n", "needs a en title"),
])
def test_a_mistake_in_the_file_is_an_error_that_names_the_entry(tmp_path, text, why):
    path = write(tmp_path, text)
    if why is None:
        assert [e.id for e in changelog.load(path)] == ["2026-11-23.01", "2026-11-22.09"]
        return
    with pytest.raises(ValueError, match=why) as e:
        changelog.load(path)
    assert "entry" in str(e.value)


def test_a_build_survives_a_changelog_it_cannot_read(tmp_path, capsys):
    """The page loses its strip, never more."""
    assert changelog.load_safe(tmp_path / "missing.toml") == []
    assert changelog.load_safe(write(tmp_path, "not = [valid")) == []
    assert changelog.load_safe(write(tmp_path, one(tag='tag = "big"\n'))) == []
    out = capsys.readouterr().out
    assert out.count("changelog: not shown") == 3 and "FileNotFoundError" in out and "TOMLDecodeError" in out
    assert len(changelog.load_safe()) >= 20


def test_a_page_for_a_day_in_the_past_has_only_the_entries_written_by_then():
    entries = changelog.load()
    assert [e.id for e in changelog.as_of(entries, date(2026, 11, 4))] == ["2026-11-04.01"]
    assert changelog.as_of(entries, date(2026, 11, 3)) == []
    assert len(changelog.as_of(entries, date(2099, 1, 1))) == len(entries)


# ---------------------------------------------------------------- where the strip is and what it says

def test_the_strip_sits_between_the_warnings_and_the_nav_and_is_not_a_section_or_a_warning(build):
    page = build(NOW, FakeCanvas(fail=401), changelog=LOG)
    html = page.html
    assert page.warnings and html.index("alert alert-warning mt-3 mb-0") < html.index('<aside id="whatsnew"') < html.index('<nav class="nav-sticky">')
    assert '<section id="whatsnew"' not in html and html.count('id="whatsnew"') == 1       # the nav's tracking watches section[id]
    strip = html[html.index('<aside id="whatsnew"'):html.index("</aside>")]
    assert "alert-warning" not in strip and 'id="changes"' not in strip and not re.search(r"Week \d+ / \d+", strip)


def test_the_strip_is_built_quiet_and_carries_what_the_script_needs(build):
    html = build(NOW, changelog=LOG).html
    assert 'data-built="2026-12-01"' in html and f'data-window="{WHATSNEW_DAYS}"' in html and 'data-latest="2026-12-01.02"' in html
    assert '<div class="wn-fresh" hidden>' in html and '<details class="wn-hist">' in html           # nothing open, nothing shown
    assert html.count('<details class="wn-entry"') == len(LOG)
    assert re.search(r'<details class="wn-entry" data-id="2026-11-27.01" data-tag="infra">', html)


def test_the_strip_names_the_newest_three_that_are_new_and_never_one_that_is_behind_the_scenes(build):
    html = build(NOW, changelog=LOG).html
    fresh = html[html.index('<ul class="wn-list">'):html.index('<div class="wn-rest')]
    assert re.findall(r'<li data-id="([^"]+)"', fresh) == ["2026-12-01.02", "2026-12-01.01", "2026-11-25.01"]
    assert FRESH_SHOWN == 3


def test_an_entry_older_than_the_window_is_in_the_history_but_not_in_the_new_list(build):
    html = build(NOW, changelog=LOG).html
    new_list = html.split('<ul class="wn-list">')[1].split("</ul>")[0]
    assert 'data-id="2026-11-10.01"' in html and 'data-id="2026-11-10.01"' not in new_list


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_strip_speaks_only_the_pages_language(build, lang):
    html = build(NOW, lang=lang, changelog=LOG).html
    strip = html[html.index('<aside id="whatsnew"'):html.index("</aside>")]
    assert ("中文标题 2026-12-01.02" in strip) == (lang == "zh") and ("English title 2026-12-01.02" in strip) == (lang == "en")
    assert bool(CJK.search(strip)) == (lang == "zh")
    assert ("更新日志" in strip) == (lang == "zh") and ("What&#x27;s new" in strip) == (lang == "en")


def test_the_real_changelog_gives_an_english_page_without_chinese(build):
    page = build(NOW, lang="en")
    assert 'id="whatsnew"' in page.html and not CJK.search(visible_text(page.html).replace("喵教授", ""))
    assert not CJK.search(re.search(r'<aside id="whatsnew".*?</aside>', page.html, re.S).group(0))


def test_a_page_for_a_day_before_the_first_entry_has_no_strip(build):
    assert 'id="whatsnew"' not in build(pt("2026-10-09 12:00")).html


def test_entries_written_after_the_day_of_the_page_are_not_on_it(build):
    html = build(pt("2026-11-24 12:00")).html
    assert 'data-latest="2026-11-23.05"' in html and "2026-11-27" not in html.split('id="whatsnew"')[1].split("</aside>")[0]


def test_the_history_shows_the_newest_entries_and_says_how_many_there_are(build):
    many = [entry(f"2026-11-{d:02d}.01") for d in range(28, 0, -1)] + [entry(f"2026-10-{d:02d}.01") for d in range(28, 20, -1)]
    html = build(NOW, changelog=many).html
    assert html.count('<details class="wn-entry"') == HISTORY_SHOWN == 30
    assert "36" in re.search(r'class="wn-all-head[^>]*>([^<]*)<', html).group(1)


def test_text_of_an_entry_is_escaped(build):
    html = build(NOW, changelog=[entry("2026-12-01.01", title="<b>x</b> & <script>", body="a < b")]).html
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt; &amp; &lt;script&gt;" in html


def test_the_changelog_is_not_part_of_the_snapshot_so_it_is_never_a_change(build):
    """The state is compared with the last build's: an entry must not show up there as a change ("since last update")."""
    first = build(NOW, changelog=LOG[2:])
    assert "changelog" not in json.dumps(first.data["state"]) and 'data-id="2026-12-01.02"' not in first.html
    second = build(NOW, changelog=LOG, prev=first)
    assert 'id="changes"' not in second.html and "changelog" not in json.dumps(second.data["state"])
    assert 'data-id="2026-12-01.02"' in second.html


def test_the_strip_can_be_switched_off(build):
    off = CONFIG + "\n[features]\nwhatsnew = false\n"
    assert 'id="whatsnew"' not in build(NOW, config=off, changelog=LOG).html
    assert 'id="whatsnew"' in build(NOW, changelog=LOG).html


def test_the_page_script_has_the_two_pure_functions_the_tests_below_run():
    page = (Path(__file__).resolve().parent.parent / "purrfessor" / "templates" / "page.html").read_text(encoding="utf-8")
    assert "function whatsNew(" in page and "function whatsNewAck(" in page and "setv" in page
    assert re.search(r'function put\(k, v\) \{ try \{ v \? ls\.setItem\(k, "1"\)', page)          # put() still only stores "1"


# ---------------------------------------------------------------- the decision: two pure functions, on a table

B = "2026-12-01"
ENTRIES = json.dumps([{"id": e.id, "tag": e.tag} for e in LOG])
FRESH = ["2026-12-01.02", "2026-12-01.01", "2026-11-25.01", "2026-11-20.02"]          # new for a device that has seen nothing

NEW_CASES = [
    ("nothing stored", "null", FRESH),
    ("the newest id of the page", '"2026-12-01.02"', []),
    ("an id newer than the page (an old page, a snapshot)", '"2027-01-01.01"', []),
    ("the day's first entry seen", '"2026-12-01.01"', ["2026-12-01.02"]),
    ("a middle one", '"2026-11-25.01"', ["2026-12-01.02", "2026-12-01.01"]),
    ("garbage: yes", '"yes"', FRESH),
    ("garbage: a date without a number", '"2026-12-01"', FRESH),
    ("garbage: empty", '""', FRESH),
    ("garbage: an id with something after it", '"2026-12-01.01 "', FRESH),
    ("garbage: a number", '"20261201"', FRESH),
    ("an old id, before every entry of the window", '"2026-10-01.01"', FRESH),
]


@needs_chrome
def test_what_is_new_is_decided_by_a_pure_function_on_these_cases(build, tmp_path):
    """not infra, within 14 days of the page's build day, and newer than what this device stored; what is stored but is not an
    id counts as nothing."""
    probe = "[" + ",".join(f"whatsNew({ENTRIES}, {seen}, '{B}', {WHATSNEW_DAYS}).map(function (e) {{ return e.id; }})" for _, seen, _ in NEW_CASES) + "]"
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe)
    for (name, _, want), have in zip(NEW_CASES, got):
        assert have == want, name


@needs_chrome
def test_the_window_edge_and_the_tags(build, tmp_path):
    edge = '[{"id":"2026-11-17.01","tag":"fix"},{"id":"2026-11-16.09","tag":"fix"},{"id":"2026-11-30.01"},{"id":"2026-11-30.02","tag":"infra"},{"id":"2026-12-01.01","tag":"tweak"}]'
    probe = f"whatsNew({edge}, null, '{B}', 14).map(function (e) {{ return e.id; }})"
    got = run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe)
    assert got == ["2026-11-17.01", "2026-11-30.01", "2026-12-01.01"]          # day 14 counts, day 15 does not; no tag counts; infra never


@needs_chrome
def test_got_it_stores_the_newest_id_and_never_a_smaller_one(build, tmp_path):
    cases = [("null", "2026-12-01.02"), ('"2026-11-20.01"', "2026-12-01.02"), ('"2026-12-01.02"', None), ('"2027-01-01.01"', None),
             ('"yes"', "2026-12-01.02"), ('""', "2026-12-01.02"), ('"2026-12-01"', "2026-12-01.02")]
    probe = "[" + ",".join(f"whatsNewAck({seen}, '2026-12-01.02')" for seen, _ in cases) + "]"
    assert run_page(build(NOW, changelog=LOG), tmp_path, NOW, probe) == [want for _, want in cases]


# ---------------------------------------------------------------- the page: what this device is told

STATE = ("({hidden: document.querySelector('.wn-fresh').hidden, count: document.querySelector('.wn-count').textContent,"
         " titles: [].filter.call(document.querySelectorAll('.wn-list li'), function (l) { return !l.hidden; }).map(function (l) { return l.dataset.id; }),"
         " rest: document.querySelector('.wn-rest').hidden ? '' : document.querySelector('.wn-rest').textContent,"
         " key: localStorage.getItem('" + KEY + "'), open: document.querySelector('.wn-hist').open})")
STORE = "localStorage.setItem('%s', %s);"
CLEAR = f"localStorage.removeItem('{KEY}');"


def seen(page, tmp_path, store: str, name: str, **kw):
    sub = tmp_path / name
    sub.mkdir()
    return run_page(page, sub, NOW, STATE, init=store, **kw)


@needs_chrome
def test_a_device_that_has_seen_nothing_is_told_the_newest_three_and_how_many_more(build, tmp_path):
    got = seen(build(NOW, changelog=LOG), tmp_path, CLEAR, "a")
    assert got == {"hidden": False, "count": "有 4 项新更新", "titles": ["2026-12-01.02", "2026-12-01.01", "2026-11-25.01"],
                   "rest": "还有 1 项", "key": None, "open": False}              # the full list stays closed


@needs_chrome
def test_the_english_page_is_told_in_english(build, tmp_path):
    got = seen(build(NOW, lang="en", changelog=LOG), tmp_path, CLEAR, "a")
    assert got["count"] == "4 new" and got["rest"] == "and 1 more" and not CJK.search(json.dumps(got))


@needs_chrome
def test_a_device_that_has_seen_the_newest_is_not_told_anything(build, tmp_path):
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, '"2026-12-01.02"'), "a")
    assert got["hidden"] is True and got["key"] == "2026-12-01.02"


@needs_chrome
def test_a_device_is_told_only_what_it_has_not_seen(build, tmp_path):
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, '"2026-11-25.01"'), "a")
    assert got["hidden"] is False and got["count"] == "有 2 项新更新" and got["titles"] == ["2026-12-01.02", "2026-12-01.01"] and got["rest"] == ""


@needs_chrome
@pytest.mark.parametrize("garbage", ["yes", "2026-12-01", "", "99999999.99", "2026-12-01.02 "])
def test_a_stored_value_that_is_not_an_id_counts_as_nothing_seen(build, tmp_path, garbage):
    got = seen(build(NOW, changelog=LOG), tmp_path, STORE % (KEY, json.dumps(garbage)), "a")
    assert got["hidden"] is False and got["count"] == "有 4 项新更新"


@needs_chrome
def test_only_behind_the_scenes_entries_unseen_is_not_news(build, tmp_path):
    log = [entry("2026-12-01.02", "infra"), entry("2026-12-01.01", "infra"), entry("2026-11-27.01", "new")]
    got = seen(build(NOW, changelog=log), tmp_path, STORE % (KEY, '"2026-11-27.01"'), "a")
    assert got["hidden"] is True


@needs_chrome
def test_got_it_hides_the_panel_and_stores_the_newest_id(build, tmp_path):
    page = build(NOW, changelog=LOG)
    sub = tmp_path / "a"
    sub.mkdir()
    got = run_page(page, sub, NOW, STATE, init=CLEAR, steps=[(1500, "document.querySelector('.wn-ack').click();")])
    assert got["hidden"] is True and got["key"] == "2026-12-01.02"
    again = run_page(page, sub, NOW, STATE, init="")              # the same device (same user data): next visit is quiet
    assert again["hidden"] is True


@needs_chrome
def test_got_it_replaces_garbage_and_an_older_id_but_a_newer_one_stays(build, tmp_path):
    page = build(NOW, changelog=LOG)
    for n, (stored, want) in enumerate([("yes", "2026-12-01.02"), ("2026-11-25.01", "2026-12-01.02")]):
        sub = tmp_path / f"c{n}"
        sub.mkdir()
        got = run_page(page, sub, NOW, STATE, init=STORE % (KEY, json.dumps(stored)), steps=[(1500, "document.querySelector('.wn-ack').click();")])
        assert got["key"] == want and got["hidden"] is True
    sub = tmp_path / "newer"
    sub.mkdir()
    got = run_page(page, sub, NOW, STATE, init=STORE % (KEY, '"2027-01-01.01"'),
                   steps=[(1500, "document.querySelector('.wn-fresh').hidden = false; document.querySelector('.wn-ack').click();")])
    assert got["key"] == "2027-01-01.01"                         # a click on a panel that should not be there still never writes a smaller id


@needs_chrome
def test_with_the_device_store_blocked_the_window_decides_and_got_it_works_for_the_visit(build, tmp_path):
    page = build(NOW, changelog=LOG)
    sub = tmp_path / "a"
    sub.mkdir()
    probe = "({hidden: document.querySelector('.wn-fresh').hidden, count: document.querySelector('.wn-count').textContent})"
    got = run_page(page, sub, NOW, probe, blocked_storage=True)
    assert got == {"hidden": False, "count": "有 4 项新更新"}                 # entries within 14 days of the page's day
    sub2 = tmp_path / "b"
    sub2.mkdir()
    after = run_page(page, sub2, NOW, probe, blocked_storage=True, steps=[(1500, "document.querySelector('.wn-ack').click();")])
    assert after["hidden"] is True


@needs_chrome
def test_a_snapshot_page_keeps_the_strip_of_its_day_reads_nothing_and_writes_nothing(build, tmp_path):
    sub = tmp_path / "a"
    sub.mkdir()
    got = run_page(build(NOW, changelog=LOG), sub, NOW, STATE, init=CLEAR, name="archive/2026-12-01.html")
    assert got["hidden"] is True and got["key"] is None
    again = run_page(build(NOW, changelog=LOG), sub, NOW, STATE, init="", name="archive/2026-12-01.html",
                     steps=[(1500, "document.querySelector('.wn-fresh').hidden = false; document.querySelector('.wn-ack').click();")])
    assert again["key"] is None                       # even a click on the panel does nothing: the script never wired it up


@needs_chrome
def test_the_page_still_works_with_no_strip_at_all(build, tmp_path):
    got = run_page(build(NOW, changelog=[]), tmp_path, NOW, "document.querySelector('#next-due .next-title').textContent")
    assert got and got != "加载中…"


# ---------------------------------------------------------------- how much room it takes (the real Tabler CSS)

TODO_TOP = "Math.round(document.querySelector('#todo').getBoundingClientRect().top + window.scrollY)"
STRIP = "(function () { var r = document.querySelector('#whatsnew').getBoundingClientRect(); return {h: Math.round(r.height), sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth}; })()"


@needs_chrome
@needs_cdn
def test_the_quiet_strip_is_one_line_and_moves_the_todo_list_down_by_less_than_a_line_and_a_half(build, tmp_path):
    """Quiet = this device has seen the newest. One 32 px line, and the nav under it sits closer: the to-do list moves down by
    24 px (the strip is the first thing under the header, so everything below it moves). Not zero: the one place it would cost
    nothing, the "data updated" line, is wide enough only in Chinese with fresh data (the numbers are in the page's CSS
    comment); a cost above 28 px fails here."""
    (tmp_path / "off").mkdir()
    (tmp_path / "on").mkdir()
    off = run_page(build(NOW, config=CONFIG + "\n[features]\nwhatsnew = false\n", changelog=LOG), tmp_path / "off", NOW, TODO_TOP, size=(390, 900), cdn=True)
    on = run_page(build(NOW, changelog=LOG), tmp_path / "on", NOW, f"({{todo: {TODO_TOP}, strip: {STRIP}}})", size=(390, 900), cdn=True,
                  init=STORE % (KEY, '"2026-12-01.02"'))
    assert on["strip"]["h"] <= 36 and on["strip"]["sw"] <= on["strip"]["cw"]
    assert 0 < on["todo"] - off <= 28, (on, off)


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_the_panel_for_new_entries_fits_a_small_phone_without_scrolling_sideways(build, tmp_path, lang):
    for n, width in enumerate((320, 390)):
        sub = tmp_path / str(n)
        sub.mkdir()
        got = run_page(build(NOW, lang=lang, changelog=LOG), sub, NOW,
                       "({panel: document.querySelector('.wn-fresh').getBoundingClientRect().height,"
                       " sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,"
                       " ack: document.querySelector('.wn-ack').getBoundingClientRect().height})",
                       size=(width, 900), cdn=True, init=CLEAR)
        assert got["sw"] <= got["cw"], got
        assert 0 < got["panel"] < 260 and got["ack"] >= 44, got
