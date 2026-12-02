"""Fetching the published page and the archive before a deploy: a hiccup is tried again, a plain 404 means "none yet" (the first
deploy), and a failure that lasts stops the step, because carrying on would publish an empty archive and wipe the 30 snapshots and
the agent's memory from the site. 部署前取回线上页面和归档：小故障重试，404 是"还没有"，一直失败就让这一步失败。"""
from __future__ import annotations

import http.client
import json
import urllib.error

import pytest

from purrfessor import snapshot as sn

BASE = "https://someone.github.io/repo/today"
MANIFEST = json.dumps({"dates": ["2026-10-05", "2026-10-04"]}).encode()


def url(path: str) -> str:
    return f"{BASE}/{path}"


class Reply:
    """What urlopen hands back: a context manager with read(); the body can be an exception that is raised while reading."""
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


class Site:
    """A fake urlopen for the published site: url → its answer. A list is the answers to the first calls, the last one stays;
    bytes is a page, an int an HTTP error, an exception is raised (an IncompleteRead while the body is read, as in life)."""
    def __init__(self, answers: dict | None = None):
        self.files = {url("index.html"): b"<html>encrypted</html>", url("archive/index.json"): MANIFEST,
                      url("archive/2026-10-05.html"): b"five", url("archive/2026-10-04.html"): b"four"}
        self.files.update({url(path): answer for path, answer in (answers or {}).items()})     # path under the page's folder
        self.calls: list[str] = []

    def __call__(self, address, timeout=None):
        self.calls.append(address)
        answer = self.files.get(address, 404)
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(address, answer, "answer", {}, None)
        if isinstance(answer, Exception) and not isinstance(answer, http.client.IncompleteRead):
            raise answer
        return Reply(answer)

    def count(self, path: str) -> int:
        return self.calls.count(url(path))


def run(tmp_path, site, pauses=None):
    """fetch() with the fake site and a sleep that only writes down how long it was asked to wait."""
    sn.fetch(BASE, tmp_path / "_prev", tmp_path / "archive", opener=site, sleep=(pauses if pauses is not None else []).append)


# ---------------------------------------------------------------- a fetch that works

def test_a_fetch_that_works_keeps_the_page_and_every_snapshot(tmp_path, capsys):
    site, pauses = Site(), []
    run(tmp_path, site, pauses)
    assert (tmp_path / "_prev" / "index.html").read_bytes() == b"<html>encrypted</html>"
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": ["2026-10-05", "2026-10-04"]}
    assert (tmp_path / "archive" / "2026-10-05.html").read_bytes() == b"five"
    assert (tmp_path / "archive" / "2026-10-04.html").read_bytes() == b"four"
    assert len(site.calls) == 4 and pauses == []                                  # one try each, no waiting
    assert "previous page: found · archived snapshots: 2" in capsys.readouterr().out


def test_a_404_is_none_yet_not_a_failure(tmp_path, capsys):
    """The first deploy: the site has no page and no archive. Nothing is retried, nothing fails."""
    site, pauses = Site({"index.html": 404, "archive/index.json": 404}), []
    run(tmp_path, site, pauses)
    assert not (tmp_path / "_prev" / "index.html").exists()
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": []}
    assert site.calls == [url("index.html"), url("archive/index.json")] and pauses == []
    assert "previous page: none · archived snapshots: 0" in capsys.readouterr().out


def test_a_snapshot_the_manifest_lists_but_the_site_does_not_have_is_left_out(tmp_path):
    run(tmp_path, Site({"archive/2026-10-04.html": 404}))
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": ["2026-10-05"]}
    assert not (tmp_path / "archive" / "2026-10-04.html").exists()


def test_a_page_with_no_list_of_snapshots_is_asked_again_then_warned_about_and_deploys(tmp_path, capsys):
    """index.html answers and archive/index.json 404s: either a site from before the archive (the one deploy that starts it, which must
    not be blocked) or a CDN that is wrong about a file that is there (the next deploy would publish a 1-snapshot archive and drop
    the others). Nothing here can tell them apart, so: ask again twice, then say it loudly, and go on."""
    site, pauses = Site({"archive/index.json": 404}), []
    run(tmp_path, site, pauses)
    out = capsys.readouterr().out
    assert site.count("archive/index.json") == 3 and pauses == [2, 6]
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": []}
    assert "::warning::The published page has no list of snapshots" in out and "archive starts over" in out
    assert "previous page: found · archived snapshots: 0" in out


def test_a_list_of_snapshots_that_404s_once_beside_a_page_is_used_when_it_comes(tmp_path, capsys):
    site, pauses = Site({"archive/index.json": [404, MANIFEST]}), []
    run(tmp_path, site, pauses)
    assert pauses == [2] and site.count("archive/index.json") == 2
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": ["2026-10-05", "2026-10-04"]}
    assert "::warning::" not in capsys.readouterr().out


def test_no_page_and_no_list_is_the_first_deploy_and_neither_waits_nor_warns(tmp_path, capsys):
    site, pauses = Site({"index.html": 404, "archive/index.json": 404}), []
    run(tmp_path, site, pauses)
    assert pauses == [] and site.count("archive/index.json") == 1 and "::warning::" not in capsys.readouterr().out


def test_the_command_still_succeeds_for_a_site_from_before_the_archive(tmp_path, monkeypatch, capsys):
    cli(tmp_path, monkeypatch, Site({"archive/index.json": 404}))
    assert "::warning::" in capsys.readouterr().out and (tmp_path / "_prev" / "index.html").exists()


# ---------------------------------------------------------------- a hiccup is tried again

HICCUPS = [503, 502, 500, 429, 408, urllib.error.URLError("dns lookup failed"), TimeoutError("timed out"),
           ConnectionResetError("reset by peer"), http.client.IncompleteRead(b"par", 100)]


@pytest.mark.parametrize("hiccup", HICCUPS, ids=lambda h: str(h) if isinstance(h, int) else type(h).__name__)
@pytest.mark.parametrize("where", ["index.html", "archive/index.json", "archive/2026-10-04.html"])
def test_one_hiccup_is_tried_again_and_the_fetch_is_complete(tmp_path, hiccup, where):
    ok = {"index.html": b"<html>encrypted</html>", "archive/index.json": MANIFEST, "archive/2026-10-04.html": b"four"}[where]
    site, pauses = Site({where: [hiccup, ok]}), []
    run(tmp_path, site, pauses)
    assert pauses == [2]
    assert json.loads((tmp_path / "_prev" / "archive.json").read_text()) == {"dates": ["2026-10-05", "2026-10-04"]}
    assert (tmp_path / "_prev" / "index.html").exists() and (tmp_path / "archive" / "2026-10-04.html").read_bytes() == b"four"


def test_every_file_has_its_own_tries_and_the_pauses_grow(tmp_path):
    site, pauses = Site({"index.html": [503, 503, 503, b"page"], "archive/index.json": [502, MANIFEST]}), []
    run(tmp_path, site, pauses)
    assert pauses == [2, 6, 18, 2]                                               # the second file starts again from the short pause
    assert site.count("index.html") == 4 and site.count("archive/index.json") == 2
    assert (tmp_path / "_prev" / "index.html").read_bytes() == b"page"


# ---------------------------------------------------------------- a failure that lasts stops the fetch

def test_after_three_retries_a_failure_raises_and_names_the_file(tmp_path):
    site, pauses = Site({"archive/index.json": 503}), []
    with pytest.raises(sn.FetchError) as e:
        run(tmp_path, site, pauses)
    assert str(e.value) == f"{url('archive/index.json')}: HTTP 503 (tried 4 times)"
    assert pauses == [2, 6, 18] and site.count("archive/index.json") == 4         # 1 try + 3 retries
    assert not (tmp_path / "_prev" / "archive.json").exists()                     # no archive.json that says "no snapshots"
    assert list((tmp_path / "archive").iterdir()) == []


@pytest.mark.parametrize("failure,said", [(TimeoutError("timed out"), "TimeoutError: timed out"),
                                          (urllib.error.URLError("dns"), "URLError: <urlopen error dns>")])
def test_a_network_that_stays_down_is_a_failure_too_not_an_empty_archive(tmp_path, failure, said):
    with pytest.raises(sn.FetchError, match=said):
        run(tmp_path, Site({"index.html": failure}))


def test_one_snapshot_that_cannot_be_fetched_stops_the_whole_fetch_not_just_that_snapshot(tmp_path):
    """The page and the manifest came, one snapshot did not: publishing now would drop it from the site for good."""
    site, pauses = Site({"archive/2026-10-04.html": 500}), []
    with pytest.raises(sn.FetchError, match="2026-10-04.html: HTTP 500"):
        run(tmp_path, site, pauses)
    assert pauses == [2, 6, 18]


@pytest.mark.parametrize("code", [400, 401, 403, 410])
def test_an_answer_that_will_not_change_is_not_tried_again(tmp_path, code):
    site, pauses = Site({"index.html": code}), []
    with pytest.raises(sn.FetchError, match=f"HTTP {code}"):
        run(tmp_path, site, pauses)
    assert site.count("index.html") == 1 and pauses == []


def test_a_failure_after_a_hiccup_says_how_often_it_tried(tmp_path):
    with pytest.raises(sn.FetchError, match=r"HTTP 403 \(tried 2 times\)"):
        run(tmp_path, Site({"index.html": [503, 403]}))


def test_the_real_pauses_are_slept_when_no_sleep_is_given(tmp_path, monkeypatch):
    slept = []
    monkeypatch.setattr(sn.time, "sleep", slept.append)
    with pytest.raises(sn.FetchError):
        sn.fetch(BASE, tmp_path / "_prev", tmp_path / "archive", opener=Site({"index.html": 503}))
    assert slept == [2, 6, 18] and sn.RETRIES == 3


# ---------------------------------------------------------------- the command the workflow runs

def cli(tmp_path, monkeypatch, site):
    monkeypatch.setattr(sn.urllib.request, "urlopen", site)
    monkeypatch.setattr(sn.time, "sleep", lambda s: None)
    sn.cli(["fetch", "--base", BASE + "/", "--prev-dir", str(tmp_path / "_prev"), "--archive-dir", str(tmp_path / "archive")])


def test_the_command_succeeds_on_a_first_deploy(tmp_path, monkeypatch, capsys):
    cli(tmp_path, monkeypatch, Site({"index.html": 404, "archive/index.json": 404}))
    assert "previous page: none" in capsys.readouterr().out


def test_the_command_fails_visibly_when_the_site_cannot_be_read(tmp_path, monkeypatch, capsys):
    """Exit status 1 fails the workflow's Restore step: nothing is built, encrypted or published, so the live site keeps its page,
    its snapshots and the agent's memory, and the next scheduled run tries again."""
    with pytest.raises(SystemExit) as e:
        cli(tmp_path, monkeypatch, Site({"archive/index.json": 503}))
    assert e.value.code == 1
    out = capsys.readouterr().out
    assert out.count("trying again in") == 3
    assert f"::error::Could not read the published site, so nothing was published: {url('archive/index.json')}: HTTP 503" in out
    assert not (tmp_path / "_prev" / "archive.json").exists()


def test_the_command_survives_one_hiccup(tmp_path, monkeypatch, capsys):
    cli(tmp_path, monkeypatch, Site({"index.html": [TimeoutError("timed out"), b"page"]}))
    out = capsys.readouterr().out
    assert "TimeoutError: timed out; trying again in 2 s" in out and "previous page: found · archived snapshots: 2" in out
