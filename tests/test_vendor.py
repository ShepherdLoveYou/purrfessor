"""The page's front-end files: where the page links to them (the pinned jsDelivr URLs, or the site's own copies as absolute paths),
how the workflow puts them on the site (npm pack, keep only the files the page needs, minify FullCalendar), and that a page
never goes out without them. The fetch runs here against made-up packages and stand-ins for npm and the minifier, so no
network is needed. 页面的前端文件：页面链接到哪里、工作流怎样把它们放到网站上、没有它们就不发布。"""
from __future__ import annotations

import io
import json
import re
import shutil
import tarfile
import urllib.parse
from pathlib import Path

import pytest
from browser import PLAIN, hermetic, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, item, pt

from purrfessor import build as bt
from purrfessor import cli, vendor
from purrfessor.i18n import STRINGS

ROOT = Path(__file__).resolve().parent.parent
TABLER = vendor.BY_KEY["tabler"]          # the versions are read from the table: an upgrade changes one line
FC = vendor.BY_KEY["fullcalendar"]
needs_bash = pytest.mark.skipif(shutil.which("sh") is None, reason="no sh")
BASE = "/my-today/today/vendor/"
NOW = pt("2026-10-09 12:00")


def links(html: str) -> list[str]:
    """The files the head asks for: stylesheets and scripts (not the favicon)."""
    return [a or b for a, b in re.findall(r'<link rel="stylesheet" href="([^"]+)">|<script defer src="([^"]+)"(?: data-fc="\w+")?></script>',
                                          html.split("</head>")[0])]


# ---------------------------------------------------------------- where the page links to

def test_the_template_links_to_no_file_of_its_own_the_head_is_made_from_the_table():
    template = (ROOT / "purrfessor" / "templates" / "page.html").read_text(encoding="utf-8")
    assert "{{ASSETS}}" in template and "jsdelivr" not in template


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_by_default_the_page_links_to_the_pinned_jsdelivr_files(build, lang):
    """A local run and the tests need no vendored files: each URL names its package and an exact version."""
    page = build(NOW, lang=lang)
    got = links(page.html)
    assert len(got) == (7 if lang == "zh" else 6)
    for u in got:
        assert re.fullmatch(r"https://cdn\.jsdelivr\.net/npm/(@tabler/core|fullcalendar)@\d+\.\d+\.\d+/[\w./-]+", u), u
    assert not any("tabler-icons" in u for u in got)                       # the icon font is gone
    assert any(u.endswith("/all/global.min.js") for u in got) and not any(u.endswith("/all/global.js") for u in got)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_with_a_vendor_base_the_page_links_to_its_own_site_by_absolute_paths(build, lang):
    page = build(NOW, lang=lang, vendor_base=BASE)
    got = links(page.html)
    assert not any("jsdelivr" in u for u in got) and page.html.count("cdn.jsdelivr.net") == 0
    assert got and all(u.startswith(BASE) for u in got), got
    assert f"{BASE}{TABLER.folder}/dist/css/tabler.min.css" in got
    assert f"{BASE}{FC.folder}/all/global.min.js" in got
    assert (f"{BASE}{FC.folder}/locales/zh-cn/global.js" in got) == (lang == "zh")      # English is built in


def test_the_base_may_or_may_not_end_with_a_slash(build):
    assert links(build(NOW, vendor_base=BASE).html) == links(build(NOW, vendor_base=BASE.rstrip("/")).html)


def test_a_snapshot_page_is_the_page_one_folder_deeper_so_its_links_are_absolute(build):
    """archive/<day>.html is a copy of index.html: an absolute path resolves from both, a relative one from only one."""
    got = links(build(NOW, vendor_base=BASE).html)
    assert got and not [u for u in got if not u.startswith("/")]


@pytest.mark.parametrize("base", ["vendor/", "../vendor/", "./vendor", "//other.example/vendor/", "http://x.example/vendor/"])
def test_a_base_that_is_relative_or_leaves_the_site_is_refused(tmp_path, base, capsys):
    with pytest.raises(SystemExit) as e:
        bt.main(["--config", str(tmp_path / "x.toml"), "--out", str(tmp_path / "o.html"), "--vendor-base", base])
    assert e.value.code == 2 and "--vendor-base must be an absolute path" in capsys.readouterr().err


def test_scripts_are_deferred_stylesheets_are_not(build):
    html = build(NOW, vendor_base=BASE).html.split("</head>")[0]
    scripts = re.findall(r"<script\b[^>]*\bsrc=[^>]*>", html)
    assert scripts and all(" defer " in s for s in scripts)
    assert re.findall(r'<link rel="stylesheet" href="[^"]+">', html)


def test_an_unknown_file_or_package_fails_at_build_time():
    with pytest.raises(KeyError, match="not in vendor.PACKAGES"):
        vendor.url("tabler", "dist/css/tabler.css")
    with pytest.raises(KeyError):
        vendor.url("bootstrap", "x.css")


def test_every_language_of_the_page_has_its_calendar_locale_in_the_table():
    """A language added to i18n.py needs FullCalendar's file for it in vendor.PACKAGES, or the page would ask for one that
    the workflow does not publish."""
    for lang, strings in STRINGS.items():
        loc = strings["fc_locale"]
        assert loc == "en" or vendor.locale_file(loc) in vendor.BY_KEY["fullcalendar"].files, lang


@pytest.mark.parametrize("lang, want", [("zh", ["core", "theme", "locale"]), ("en", ["core", "theme"])])
def test_each_calendar_script_says_which_it_is_so_the_page_can_tell_that_the_theme_is_missing(build, lang, want):
    """FullCalendar's theme is a script of its own: the page script starts the calendar only when the core and the theme
    have loaded, and it finds them by this attribute (the English page has no locale file: English is built in)."""
    head = build(NOW, lang=lang, vendor_base=BASE).html.split("</head>")[0]
    got = re.findall(r'<script defer src="[^"]+/(all/global\.min\.js|themes/forma/global\.min\.js|locales/[\w-]+/global\.js)" data-fc="(\w+)"></script>', head)
    assert [kind for _, kind in got] == want and head.count("<script defer") == len(want)
    assert dict((kind, file) for file, kind in got)["theme"] == "themes/forma/global.min.js"


def test_the_pinned_versions_are_exact_and_the_minified_calendar_is_what_the_page_asks_for():
    for pkg in vendor.PACKAGES:
        assert re.fullmatch(r"\d+\.\d+\.\d+", pkg.version), pkg
    assert re.fullmatch(r"terser@\d+\.\d+\.\d+", vendor.TERSER)
    assert "all/global.min.js" in vendor.BY_KEY["fullcalendar"].files
    assert vendor.FULLCALENDAR == vendor.BY_KEY["fullcalendar"].version


# ---------------------------------------------------------------- fetch: npm pack, keep the needed files, minify, verify

def tarball(path: Path, files: dict[str, str]) -> None:
    with tarfile.open(path, "w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"package/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def make_packages(tmp_path: Path, **overrides) -> Path:
    """One tarball per package, as npm would pack it: the needed files, many that are not, and no .min.js for FullCalendar."""
    shelf = tmp_path / "shelf"
    shelf.mkdir(exist_ok=True)
    for pkg in vendor.PACKAGES:
        files = {f: f"/* {pkg.npm} {f} */ body {{ color: red; }}  " * 3 for f in pkg.files}
        files.update({"package.json": "{}", "dist/js/tabler.js": "x", "chunks/big.js": "y" * 5000, "README.md": "# hi"})
        for f in pkg.files:                     # FullCalendar's package has the plain file only
            if f.endswith(".min.js"):
                files[f[:-len(".min.js")] + ".js"] = files.pop(f).replace("  ", "    ")
        if pkg.notice:
            files[pkg.notice] = "MIT licence of " + pkg.npm
        files.update(overrides.get(pkg.key, {}))
        files = {k: v for k, v in files.items() if v is not None}
        tarball(shelf / f"{pkg.npm.replace('@', '').replace('/', '-')}-{pkg.version}.tgz", files)
    return shelf


def stand_ins(tmp_path: Path, shelf: Path, minifier_body: str | None = None) -> tuple[str, str]:
    """A fake `npm` (copies the tarball for the package asked for and prints its name) and a fake `npx` (the minifier: writes
    the input without its double spaces to the -o path). Each logs its arguments to $LOG."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    npm = bin_dir / "npm"
    npm.write_text(f'''#!/bin/sh
echo "npm $*" >> "$LOG"
[ "$FAIL_NPM" = 1 ] && {{ echo "npm error network" >&2; exit 1; }}
name=$(echo "$2" | sed -E 's/^@//; s#/#-#; s/@([0-9])/-\\1/').tgz
cp "{shelf}/$name" "$4/$name" || exit 1
echo "$name"
''', encoding="utf-8")
    npx = bin_dir / "npx"
    npx.write_text(f'''#!/bin/sh
echo "npx $*" >> "$LOG"
[ "$FAIL_NPX" = 1 ] && exit 1
{minifier_body or 'sed "s/  */ /g" "$3" > "$7"'}
''', encoding="utf-8")
    for f in (npm, npx):
        f.chmod(0o755)
    return str(npm), str(npx)


@needs_bash
def test_fetch_keeps_only_the_files_the_page_needs_and_minifies_the_calendar(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path))
    out = tmp_path / "site" / "vendor"
    files = vendor.fetch(out, npm, npx, sleep=lambda s: None)
    expected = sorted(f"{p.folder}/{f}" for p in vendor.PACKAGES for f in (*p.files, *([p.notice] if p.notice else [])))
    assert files == expected                                           # nothing of the packages' other files
    assert not vendor.missing(out)
    made = (out / FC.folder / "all" / "global.min.js").read_text()
    assert "/* fullcalendar all/global.min.js */" in made and "    " not in made      # made from global.js by the minifier
    assert "MIT licence of fullcalendar" in (out / FC.folder / "LICENSE.md").read_text()
    log = (tmp_path / "log").read_text().splitlines()
    assert [x.split()[2] for x in log if x.startswith("npm ")] == [f"{p.npm}@{p.version}" for p in vendor.PACKAGES]
    assert [x.split()[:3] for x in log if x.startswith("npx ")] == [["npx", "--yes", vendor.TERSER]] * 2     # all/global and themes/forma/global


@needs_bash
def test_fetch_uses_a_min_file_the_package_has_without_minifying(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    shelf = make_packages(tmp_path, fullcalendar={"all/global.min.js": "var FullCalendar=1;", "themes/forma/global.min.js": "var F=2;"})
    npm, npx = stand_ins(tmp_path, shelf)
    out = tmp_path / "vendor"
    vendor.fetch(out, npm, npx, sleep=lambda s: None)
    assert (out / FC.folder / "all" / "global.min.js").read_text() == "var FullCalendar=1;"
    assert "npx" not in (tmp_path / "log").read_text()


@needs_bash
def test_a_failing_npm_is_tried_three_times_with_pauses_then_stops_the_fetch(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    monkeypatch.setenv("FAIL_NPM", "1")
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path))
    pauses = []
    with pytest.raises(vendor.VendorError, match=f"npm pack {TABLER.npm}@{TABLER.version} failed 3 times: npm error network"):
        vendor.fetch(tmp_path / "vendor", npm, npx, sleep=pauses.append)
    assert pauses == [5, 10] and (tmp_path / "log").read_text().count("npm pack") == 3


@needs_bash
def test_a_hiccup_of_npm_is_tried_again(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path))
    flaky = Path(npm).read_text().replace('[ "$FAIL_NPM" = 1 ]', f'[ ! -e "{tmp_path}/once" ] && touch "{tmp_path}/once" ')
    Path(npm).write_text(flaky)
    vendor.fetch(tmp_path / "vendor", npm, npx, sleep=lambda s: None)
    assert not vendor.missing(tmp_path / "vendor")


@needs_bash
@pytest.mark.parametrize("override, why", [
    ({"dist/css/tabler.min.css": None}, "has no usable dist/css/tabler.min.css"),
    ({"dist/css/tabler.min.css": ""}, "has no usable dist/css/tabler.min.css"),
])
def test_a_package_without_a_file_the_page_needs_stops_the_fetch(tmp_path, monkeypatch, override, why):
    """The page would be unstyled: the job fails instead, and the site keeps its last good page."""
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path, tabler=override))
    with pytest.raises(vendor.VendorError, match=why):
        vendor.fetch(tmp_path / "vendor", npm, npx, sleep=lambda s: None)


@needs_bash
def test_a_calendar_that_cannot_be_minified_stops_the_fetch(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    monkeypatch.setenv("FAIL_NPX", "1")
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path))
    with pytest.raises(vendor.VendorError, match="terser@.* failed 3 times"):
        vendor.fetch(tmp_path / "vendor", npm, npx, sleep=lambda s: None)


@needs_bash
def test_a_minifier_that_makes_the_file_no_smaller_stops_the_fetch(tmp_path, monkeypatch):
    """An empty or unchanged result would be published as "minified": say so instead."""
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path), minifier_body='cp "$3" "$7"')
    with pytest.raises(vendor.VendorError, match="made the file no smaller"):
        vendor.fetch(tmp_path / "vendor", npm, npx, sleep=lambda s: None)


@needs_bash
def test_the_check_says_which_files_are_missing_or_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    npm, npx = stand_ins(tmp_path, make_packages(tmp_path))
    out = tmp_path / "vendor"
    vendor.fetch(out, npm, npx, sleep=lambda s: None)
    (out / TABLER.folder / "dist" / "css" / "tabler.min.css").write_text("")
    (out / FC.folder / "skeleton.css").unlink()
    assert vendor.missing(out) == [f"{TABLER.folder}/dist/css/tabler.min.css", f"{FC.folder}/skeleton.css"]


# ---------------------------------------------------------------- the check of a built page

@pytest.fixture
def site(tmp_path, build):
    """A published folder with every file of the table (any content) and a page built to link to it."""
    out = tmp_path / "published" / "vendor"
    for pkg in vendor.PACKAGES:
        for f in (*pkg.files, *([pkg.notice] if pkg.notice else [])):
            (out / pkg.folder / f).parent.mkdir(parents=True, exist_ok=True)
            (out / pkg.folder / f).write_text("x")
    return out, build(NOW, vendor_base=BASE).html


def test_a_page_whose_files_are_all_on_the_site_passes(site):
    out, html = site
    assert len(vendor.check_page(html, BASE, out)) == 7


def test_a_page_that_links_to_a_file_that_was_not_published_fails(site):
    out, html = site
    (out / FC.folder / "all" / "global.min.js").unlink()
    with pytest.raises(vendor.VendorError, match="all/global.min.js"):
        vendor.check_page(html, BASE, out)


def test_a_page_that_links_to_an_empty_file_fails(site):
    out, html = site
    (out / TABLER.folder / "dist" / "css" / "tabler.min.css").write_text("")
    with pytest.raises(vendor.VendorError, match="tabler.min.css"):
        vendor.check_page(html, BASE, out)


def test_a_page_built_without_the_base_fails_the_check(site, build):
    out, _ = site
    with pytest.raises(vendor.VendorError, match="still links to jsDelivr"):
        vendor.check_page(build(NOW).html, BASE, out)


def test_a_page_built_with_another_base_fails_the_check(site, build):
    out, _ = site
    with pytest.raises(vendor.VendorError, match="links to no file under"):
        vendor.check_page(build(NOW, vendor_base="/elsewhere/vendor/").html, BASE, out)


def test_a_title_that_mentions_jsdelivr_is_not_a_link(site, build):
    """Only <link> and <script> tags count: a task called "cdn.jsdelivr.net/x" is text (escaped)."""
    out, _ = site
    page = build(NOW, FakeCanvas(planner=[item(1, 1001, '<script src="https://cdn.jsdelivr.net/x.js"> cdn.jsdelivr.net', NOW)]),
                 vendor_base=BASE)
    assert len(vendor.check_page(page.html, BASE, out)) == 7


def test_the_command_line_reports_a_problem_as_an_annotation_and_fails(tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["vendor", "check", "--out", str(tmp_path / "nothing")])
    assert e.value.code == 1 and capsys.readouterr().err.startswith(f"::error::missing or empty: {TABLER.folder}/")


def test_the_command_line_checks_a_page_against_a_folder(site, tmp_path, capsys):
    out, html = site
    page = tmp_path / "index.html"
    page.write_text(html, encoding="utf-8")
    cli.main(["vendor", "check", "--out", str(out), "--page", str(page), "--base", BASE])
    assert "the page links to 7 files, all on the site" in capsys.readouterr().out


# ---------------------------------------------------------------- when the calendar's files do not come

def week_page(build, lang="zh"):
    cfg = CONFIG + '\n[[classes]]\ncourse = "TEST 101"\nkind = "Workshop"\ndays = ["Fri"]\nstart = "10:00"\nend = "11:00"\nfrom = "2026-09-28"\nuntil = "2026-12-04"\n'
    canvas = FakeCanvas(planner=[item(1, 1001, "Essay due Sunday", pt("2026-10-11 23:59"), submittable=True),
                                 item(2, 1001, "Next week", pt("2026-10-14 23:59"))])
    return build(NOW, canvas, config=cfg, lang=lang)


LIST = ("({text: document.getElementById('calendar').innerText, rows: document.querySelectorAll('#calendar .calfb-row').length,"
        " icons: document.querySelectorAll('#calendar svg.ti').length, made: !!document.querySelector('#calendar[data-fc]')})")


@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_without_its_files_the_calendar_card_lists_this_week_instead_of_staying_empty(build, tmp_path, lang):
    """The page with every front-end file removed: what a stalled or blocked CDN looks like to the script (a file that fails
    to load is the next test). This week is Monday 10/5 to Sunday 10/11: the Friday workshop, the Sunday deadline, and not
    the deadline of the week after."""
    got = run_page(week_page(build, lang), tmp_path, NOW, LIST)
    assert got["rows"] >= 2 and got["icons"] == got["rows"] and not got["made"]
    text = got["text"]
    assert "Essay due Sunday" in text and "Next week" not in text and "10:00–11:00 TEST 101" in text
    if lang == "zh":
        assert "日历没有加载出来" in text and "周五" in text and "周日" in text and "截止" in text
    else:
        assert "The calendar could not be loaded" in text and "Fri" in text and "Sun" in text and "Due" in text
        assert not re.search(r"[一-鿿]", text)


@needs_chrome
def test_a_calendar_file_that_fails_to_load_shows_the_list_at_once_and_the_rest_of_the_page_works(build, tmp_path):
    """A deferred script that errors (here: a file that does not exist) settles the wait: the list is shown without waiting
    for the 8 seconds, and the countdowns, the next-deadline card and the counters do not care."""
    page = week_page(build)
    html = hermetic(page.html).replace("</head>", '<script defer src="no-such-fullcalendar.js"></script></head>', 1)
    got = run_page(html, tmp_path, NOW, "({list: " + LIST[1:-1] + ", next: document.querySelector('#next-due .next-title').textContent,"
                   " stat: document.querySelector('[data-stat=due_today]').textContent})")
    assert got["list"]["rows"] >= 2 and not got["list"]["made"]
    assert got["next"] and got["next"] != "加载中…" and got["stat"].isdigit()


FAKE_FC = ('window.FullCalendar = { Calendar: function (el, o) { this.render = function () { el.setAttribute("data-fc", "made"); '
           'el.textContent = "CAL " + (o.events || []).length; }; } };')
FAKE_FC_FILE = '<script defer src="data:text/javascript,' + urllib.parse.quote(FAKE_FC) + '"></script>'


@needs_chrome
def test_a_calendar_that_arrives_in_time_is_used_and_no_list_is_shown(build, tmp_path):
    html = hermetic(week_page(build).html).replace("</head>", FAKE_FC_FILE + "</head>", 1)
    got = run_page(html, tmp_path, NOW, LIST)
    assert got["made"] and got["rows"] == 0 and got["text"].startswith("CAL ")


@needs_chrome
def test_a_calendar_that_arrives_after_the_list_replaces_it(build, tmp_path):
    """No file at all, so the list is shown at the first tick; FullCalendar defined a little later (a slow file that did
    come) replaces it."""
    html = hermetic(week_page(build).html)
    got = run_page(html, tmp_path, NOW, LIST, init=f"setTimeout(function () {{ {FAKE_FC} }}, 2000);")
    assert got["made"] and got["rows"] == 0 and got["text"].startswith("CAL ")
    first = run_page(html, tmp_path, NOW, LIST, init=f"setTimeout(function () {{ {FAKE_FC} }}, 9000);")
    assert not first["made"] and first["rows"] >= 2                      # not yet: the list is still there


def fc_script(kind: str, js: str = "", **attrs) -> str:
    """A calendar script of the page, with the code inline (a data: URL) or a src that does not exist."""
    src = "data:text/javascript," + urllib.parse.quote(js) if js else attrs.pop("src")
    return f'<script defer src="{src}" data-fc="{kind}"' + "".join(f' {k}="{v}"' for k, v in attrs.items()) + "></script>"


CORE = fc_script("core", FAKE_FC)
THEME = fc_script("theme", "/* the theme */")
NO_THEME = fc_script("theme", src="no-such-theme.js")                    # the request fails: an error event
SLOW_THEME = fc_script("theme", src="slow-theme.js", type="text/plain")   # never fetched, says nothing: a file that is only late


def with_files(build, files: str, lang: str = "zh") -> str:
    return hermetic(week_page(build, lang).html).replace("</head>", files + "</head>", 1)


@needs_chrome
def test_a_calendar_with_its_theme_is_drawn_and_no_list_is_shown(build, tmp_path):
    got = run_page(with_files(build, CORE + THEME), tmp_path, NOW, LIST)
    assert got["made"] and got["rows"] == 0 and got["text"].startswith("CAL ")


@needs_chrome
def test_a_theme_that_fails_to_load_gives_the_list_not_a_calendar_without_its_styles(build, tmp_path):
    """FullCalendar itself is there, only its small theme script is not: the calendar would be raw buttons and a column dump
    (it was). The list is shown at once, with the failure note."""
    got = run_page(with_files(build, CORE + NO_THEME), tmp_path, NOW, LIST)
    assert not got["made"] and got["rows"] >= 2 and "日历没有加载出来" in got["text"] and "还在加载" not in got["text"]


@needs_chrome
@pytest.mark.parametrize("lang", ["zh", "en"])
def test_a_calendar_that_is_only_slow_says_so_instead_of_claiming_it_failed(build, tmp_path, lang):
    """The theme has not said anything yet. Up to 8 seconds the card waits; then it lists the week and says it is still
    loading; the note turns into the failure note when the file then fails, and the list gives way to the calendar when
    the file arrives."""
    html = with_files(build, CORE + SLOW_THEME, lang)
    jump = (1500, "jump(9000);")
    waiting = run_page(html, tmp_path, NOW, LIST)
    assert not waiting["made"] and waiting["rows"] == 0 and waiting["text"] == ""
    slow = run_page(html, tmp_path, NOW, LIST, steps=[jump])
    failed = run_page(html, tmp_path, NOW, LIST, steps=[jump, (2200, "document.querySelector('script[data-fc=theme]').dispatchEvent(new Event('error'));")])
    late = run_page(html, tmp_path, NOW, LIST, steps=[jump, (2200, "document.querySelector('script[data-fc=theme]').dispatchEvent(new Event('load'));")])
    assert not slow["made"] and slow["rows"] >= 2 and not failed["made"] and failed["rows"] == slow["rows"]
    if lang == "zh":
        assert "日历还在加载" in slow["text"] and "没有加载出来" not in slow["text"]
        assert "日历没有加载出来" in failed["text"] and "还在加载" not in failed["text"]
    else:
        assert "still loading" in slow["text"] and "could not be loaded" not in slow["text"]
        assert "could not be loaded" in failed["text"] and "still loading" not in failed["text"]
        assert not re.search(r"[一-鿿]", slow["text"] + failed["text"])
    assert late["made"] and late["rows"] == 0 and late["text"].startswith("CAL ")


@needs_chrome
def test_a_week_with_nothing_in_it_says_so(build, tmp_path):
    got = run_page(build(NOW, FakeCanvas(), config=PLAIN, banner={}), tmp_path, NOW, LIST)     # no classes, no deadlines
    assert got["rows"] == 0 and "日历没有加载出来" in got["text"] and "这一周没有课，也没有要交的" in got["text"]


def test_the_data_the_list_draws_its_icons_from_is_in_the_page(build):
    page = build(NOW)
    assert set(page.data["icons"]) >= {"flag", "school"}
    assert json.dumps(page.data["icons"]).count("<path") >= 2
