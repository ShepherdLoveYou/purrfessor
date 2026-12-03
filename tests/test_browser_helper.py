"""The helper that runs Chrome for the page tests (tests/browser.py), tried with a stand-in for Chrome: it is part of the deploy's gate, and
one stall of Chrome on a loaded machine must cost a retry, not the deploy. 页面测试用的 Chrome 辅助函数，用假的 Chrome 试：它在部署闸门里，
Chrome 在负载高的机器上卡一次，只该多试一次，不该让部署丢掉。"""
from __future__ import annotations

import shutil
from datetime import datetime, timezone

import pytest
from browser import hermetic, needs_chrome, render_dom, run_page

import browser

PAGE = "<!doctype html><p>hi</p>"
DOM = "<html><head></head><body><p>hi</p></body></html>"


def fake_chrome(tmp_path, monkeypatch, *runs: str):
    """A `chrome` whose n-th run does runs[n] (shell text; the last one repeats). Every run writes its arguments into the log."""
    script = tmp_path / "fake-chrome"
    cases = "\n".join(f"  {n}) {body} ;;" for n, body in enumerate(runs))
    script.write_text(f'#!/bin/sh\nlog="{tmp_path}/log"\necho "$@" >> "$log"\nn=$(($(wc -l < "$log") - 1))\n'
                      f'[ "$n" -ge {len(runs)} ] && n={len(runs) - 1}\ncase "$n" in\n{cases}\nesac\n', encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setattr(browser, "CHROME", str(script))
    return lambda: (tmp_path / "log").read_text(encoding="utf-8").splitlines()


def test_a_chrome_that_gives_the_page_is_started_once(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{DOM}'")
    assert render_dom(hermetic(PAGE), tmp_path / "w").strip() == DOM and len(log()) == 1


def test_a_chrome_that_quit_without_a_page_is_started_again_on_a_new_profile(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, "echo 'profile in use' >&2; exit 0", f"echo '{DOM}'")
    assert render_dom(hermetic(PAGE), tmp_path / "w").strip() == DOM
    first, second = log()
    profile = lambda line: next(a for a in line.split() if a.startswith("--user-data-dir="))  # noqa: E731
    assert profile(first).endswith("/ud") and profile(second) != profile(first)          # the killed one may still hold its lock


STORES = 'd=$(echo "$@" | tr " " "\\n" | sed -n "s/^--user-data-dir=//p"); mkdir -p "$d"; echo %s > "$d/stored"'


def test_what_the_page_stored_on_the_retry_is_found_where_a_test_looks_for_the_first_profile(tmp_path, monkeypatch):
    """Many tests open the page twice and read what the first visit stored (localStorage, kept in the profile 'ud'). When the first Chrome of a run stalled and the
    retry gave the page, that retry's profile takes the place of 'ud': the second visit finds the choice, not an empty profile (and the page with its default look).
    很多测试把页面打开两次，第二次读第一次存下的选择（localStorage，在用户目录 ud 里）。一次运行的第一个 Chrome 卡住、重试给出了页面时，重试的用户目录顶替 ud：
    第二次访问找到的是那次的选择，不是空目录（页面也就是默认外观）。"""
    fake_chrome(tmp_path, monkeypatch, STORES % "lost" + "; exit 0", STORES % "kept" + f"; echo '{DOM}'")
    work = tmp_path / "w"
    assert render_dom(hermetic(PAGE), work).strip() == DOM
    assert (work / "ud" / "stored").read_text().strip() == "kept" and not (work / "ud-retry1").exists()
    (tmp_path / "again").mkdir()
    fake_chrome(tmp_path / "again", monkeypatch, f"echo '{DOM}'")                          # a run that gave the page at once leaves 'ud' as it is
    assert render_dom(hermetic(PAGE), work).strip() == DOM and (work / "ud" / "stored").read_text().strip() == "kept"


def test_a_chrome_that_stalls_is_killed_at_the_limit_and_started_again(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, "exec sleep 30", f"echo '{DOM}'")
    assert render_dom(hermetic(PAGE), tmp_path / "w", timeout=1).strip() == DOM and len(log()) == 2


def test_a_chrome_that_printed_the_page_and_then_stayed_alive_is_not_started_again(tmp_path, monkeypatch):
    """A per-second timer can keep Chrome alive after it dumped the DOM: that is a page, not a stall."""
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{DOM}'; exec sleep 30")
    assert render_dom(hermetic(PAGE), tmp_path / "w", timeout=1).strip() == DOM and len(log()) == 1


def test_a_chrome_that_never_answers_fails_the_test_and_says_what_it_printed(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, "echo 'GPU process crashed' >&2; exit 1")
    with pytest.raises(RuntimeError, match=r"no page in 2 tries.*GPU process crashed"):
        render_dom(hermetic(PAGE), tmp_path / "w")
    assert len(log()) == 2


# ---------------------------------------------------------------- a page that came without its probe

PROBE = '<pre id="probe-result">"ok"</pre>'
NO_PROBE = "<html><head></head><body><p>hi</p></body></html>"
WITH_PROBE = f"<html><head></head><body><p>hi</p>{PROBE}</body></html>"


def test_a_page_that_came_without_what_the_run_must_have_is_run_again_on_a_new_profile(tmp_path, monkeypatch):
    """The full run on a loaded machine once failed with "the probe never ran": Chrome gave a page, but its 3.5 s timer had not fired."""
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{NO_PROBE}'", f"echo '{WITH_PROBE}'")
    assert 'id="probe-result"' in render_dom(hermetic(PAGE), tmp_path / "w", needs='id="probe-result"')
    first, second = log()
    profile = lambda line: next(a for a in line.split() if a.startswith("--user-data-dir="))  # noqa: E731
    assert profile(first).endswith("/ud") and profile(second) != profile(first)


def test_a_page_with_what_the_run_must_have_is_started_once(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{WITH_PROBE}'")
    assert 'id="probe-result"' in render_dom(hermetic(PAGE), tmp_path / "w", needs='id="probe-result"') and len(log()) == 1


def test_a_page_that_never_has_it_fails_the_test_and_shows_the_page_it_got(tmp_path, monkeypatch):
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{NO_PROBE}'")
    with pytest.raises(RuntimeError, match=r"no page with 'id=\"probe-result\"' in 2 tries.*<p>hi</p>"):
        render_dom(hermetic(PAGE), tmp_path / "w", needs='id="probe-result"')
    assert len(log()) == 2


def test_run_page_runs_a_page_again_when_its_probe_did_not_run(tmp_path, monkeypatch):
    """run_page asks for its probe's element, so the retry is not a thing each test has to know about."""
    log = fake_chrome(tmp_path, monkeypatch, f"echo '{NO_PROBE}'", f"echo '{WITH_PROBE}'")
    assert browser.run_page(PAGE, tmp_path / "w", datetime(2026, 12, 1, 12, tzinfo=timezone.utc)) == "ok" and len(log()) == 2


@needs_chrome
def test_what_a_visit_stored_is_there_for_the_next_one_even_if_chrome_never_wrote_it_to_disk(tmp_path):
    """Chrome writes localStorage to its profile a moment after the page stored it; a Chrome that is stopped at once may not have. The helper keeps what each visit left
    and puts it back at the start of the next visit on the same tmp_path, so a test that opens the page twice does not depend on that moment.
    Chrome 在页面存下之后过一会儿才把 localStorage 写进用户目录；马上被停掉的 Chrome 可能还没写。辅助函数记下每次访问留下的内容，同一个 tmp_path 的下一次访问开头先写回去，
    所以把页面打开两次的测试不依赖那一刻。"""
    now = datetime(2026, 12, 2, 10, 5, tzinfo=timezone.utc)
    page = "<!doctype html><html><head></head><body><p>hi</p></body></html>"      # the helper puts its probe into <head> and before </body>
    run_page(page, tmp_path, now, "1", init="localStorage.setItem('k', 'v'); localStorage.setItem('gone', 'x');")
    shutil.rmtree(tmp_path / "ud")                                                           # Chrome's own copy: never written
    assert run_page(page, tmp_path, now, "localStorage.getItem('k')") == "v"
    run_page(page, tmp_path, now, "1", init="localStorage.removeItem('gone');")
    shutil.rmtree(tmp_path / "ud")
    assert run_page(page, tmp_path, now, "[localStorage.getItem('k'), localStorage.getItem('gone')]") == ["v", None]    # what a visit removed stays removed
    run_page(page, tmp_path, now, "1", init="localStorage.clear();")
    shutil.rmtree(tmp_path / "ud")
    assert run_page(page, tmp_path, now, "localStorage.getItem('k')") is None                # a visit that cleared everything leaves nothing
    assert run_page(page, tmp_path / "other", now, "localStorage.getItem('k')") is None      # another directory is another profile
