"""The helper that runs Chrome for the page tests (tests/browser.py), tried with a stand-in for Chrome: it is part of the deploy's gate, and
one stall of Chrome on a loaded machine must cost a retry, not the deploy. 页面测试用的 Chrome 辅助函数，用假的 Chrome 试：它在部署闸门里，
Chrome 在负载高的机器上卡一次，只该多试一次，不该让部署丢掉。"""
from __future__ import annotations

import pytest
from browser import hermetic, render_dom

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
