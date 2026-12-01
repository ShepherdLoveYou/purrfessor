"""The GitHub workflows, read as text (no YAML library is needed): what the deploy gate runs, when it runs, and that what
it installs and calls is pinned. A mistake here shows up only on the next scheduled run, hours later and on GitHub's
machines, so the contracts are checked here. 工作流文件的约定：部署前跑什么测试、什么时候跑、依赖有没有钉死。"""
from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
TESTS_YML = (ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
PACIFIC = ZoneInfo("America/Los_Angeles")


def step(text: str, name: str) -> str:
    """The block of the step called `name` (from its "- name:" line to the next step or the end of the job)."""
    m = re.search(rf"^( *)- name: {re.escape(name)}\n(.*?)(?=^\1- |^\S|^  \S|\Z)", text, re.S | re.M)
    assert m, f"no step called {name!r}"
    return m.group(0)


def run_script(block: str) -> str:
    """The shell text of a step's `run:`, un-indented."""
    one = re.search(r"^ *run: (?!\|)(.+)$", block, re.M)
    if one:
        return one.group(1).strip()
    m = re.search(r"^( *)run: \|\n((?:\1 +.*\n|\n)+)", block, re.M)
    assert m, "the step has no run"
    lines = m.group(2).splitlines()
    pad = min(len(x) - len(x.lstrip()) for x in lines if x.strip())
    return "\n".join(x[pad:] for x in lines)


# ---------------------------------------------------------------- the deploy gate and the network tests

def test_the_deploy_gate_leaves_out_the_tests_that_need_the_cdn_and_the_test_workflow_runs_all():
    """A jsDelivr hiccup on the runner cancelled four scheduled deploys (2026-10-07, 10-28, 11-05, 11-08)."""
    assert run_script(step(DEPLOY, "Test")) == 'pytest -m "not network"'
    assert re.search(r"^\s+- run: pytest\s*$", TESTS_YML, re.M) and "-m" not in TESTS_YML


def test_the_network_marker_is_registered():
    markers = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pytest"]["ini_options"]["markers"]
    assert any(m.startswith("network:") for m in markers)


def test_every_test_that_loads_the_real_cdn_is_marked_network():
    """A browser test that does not strip the CDN files (run_page(cdn=True), render_dom of the page as it is, the CDN
    list) would put the deploy back in a CDN's hands. This reads the tests themselves."""
    unmarked, marked = [], 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        for fn in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("test")):
                continue
            uses = False
            for n in ast.walk(fn):
                if isinstance(n, ast.Name) and n.id == "CDN_URLS":
                    uses = True
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "run_page":
                    uses |= any(k.arg == "cdn" and getattr(k.value, "value", None) is True for k in n.keywords)
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "render_dom":
                    uses |= not (n.args and isinstance(n.args[0], ast.Call) and getattr(n.args[0].func, "id", "") == "hermetic")
            decorated = " ".join(ast.unparse(d) for d in fn.decorator_list)
            is_marked = "needs_cdn" in decorated or "mark.network" in decorated
            marked += uses and is_marked
            if uses and not is_marked:
                unmarked.append(f"{path.name}::{fn.name}")
    assert not unmarked, unmarked
    assert marked >= 4                                # the scan sees the tests it is about


# ---------------------------------------------------------------- the steps' scripts, run for real with stand-ins for the tools

needs_bash = pytest.mark.skipif(shutil.which("bash") is None, reason="no bash")


def run_step(name: str, tmp_path: Path, env: dict, tools: dict | None = None) -> subprocess.CompletedProcess:
    """A step's `run:` script as GitHub runs it (bash, stop at the first failing command), in an empty folder, with the
    tools it calls replaced by scripts that write what they were asked into $LOG. `tools` = {name: shell text}."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for tool, body in (tools or {}).items():
        (bin_dir / tool).write_text(f"#!/bin/sh\necho \"{tool} $*\" >> \"$LOG\"\n{body}\n", encoding="utf-8")
        (bin_dir / tool).chmod(0o755)
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return subprocess.run(["bash", "-eo", "pipefail", "-c", run_script(step(DEPLOY, name))], cwd=work, capture_output=True, text=True,
                          env={"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "LOG": str(tmp_path / "log"), **env})


def calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


RESTORE_ENV = {"PAGE_URL": "https://someone.github.io/repo/today", "PAGE": "today/", "SALT": "salt", "SITE_PASSWORD": "a long password"}
FETCH_OK = "mkdir -p _prev"
FETCH_OK_WITH_A_PAGE = "mkdir -p _prev && echo encrypted > _prev/index.html"


@needs_bash
def test_a_failed_fetch_stops_the_restore_step_before_anything_else(tmp_path):
    """`snapshot fetch` exits 1 when the site cannot be read: the step fails, so the build, the encryption and the deploy never
    run and the live site keeps its page and its snapshots."""
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": "exit 1", "npx": "exit 0"})
    assert done.returncode != 0
    assert calls(tmp_path) == ['purrfessor snapshot fetch --base https://someone.github.io/repo/today --prev-dir _prev '
                               '--archive-dir _site/today/archive']


@needs_bash
def test_a_first_deploy_has_nothing_to_decrypt_and_goes_on(tmp_path):
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK, "npx": "exit 0"})
    assert done.returncode == 0 and len(calls(tmp_path)) == 1                  # only the fetch: no page, so no npx


@needs_bash
def test_a_previous_page_is_decrypted_with_the_site_password(tmp_path):
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": "exit 0"})
    assert done.returncode == 0 and "previous snapshot decrypted" in done.stdout
    decrypt = calls(tmp_path)[1]
    assert "staticrypt" in decrypt and "_prev/index.html --decrypt" in decrypt and "-p a long password" in decrypt


@needs_bash
def test_a_page_that_cannot_be_decrypted_skips_only_the_comparison(tmp_path):
    """A changed password is not a failed fetch: the build goes on without a previous page."""
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": "exit 1"})
    assert done.returncode == 0 and "Could not decrypt the previous snapshot" in done.stdout


# ---------------------------------------------------------------- the schedule

def run_times() -> list[tuple[int, int]]:
    """(hour, minute) in UTC of every cron line, in the order of the day."""
    return sorted((int(h), int(m)) for m, h in re.findall(r'^\s+- cron: "(\d+) (\d+) \* \* \*"$', DEPLOY, re.M))


def comment_above_the_cron_lines() -> str:
    m = re.search(r"^  schedule:\n((?:\s+#.*\n)+)\s+- cron:", DEPLOY, re.M)
    assert m, "no comment above the cron lines"
    return m.group(1)


def test_four_runs_a_day_spread_over_the_day():
    runs = run_times()
    assert len(runs) == 4 and len({h for h, _ in runs}) == 4
    gaps = [(runs[(i + 1) % 4][0] * 60 + runs[(i + 1) % 4][1] - h * 60 - m) % 1440 for i, (h, m) in enumerate(runs)]
    assert sum(gaps) == 1440 and min(gaps) >= 5 * 60                             # no two runs less than 5 hours apart


def test_the_runs_are_off_the_marks_where_every_other_schedule_starts():
    """GitHub starts scheduled runs late when many are queued for the same minute: :00 and :05 started up to 6 hours late
    (median 136 minutes). Nothing on a multiple of five."""
    assert all(m % 5 for _, m in run_times()), run_times()


def test_the_comment_gives_the_clock_times_for_summer_and_for_winter():
    """01:43 UTC is 18:43 in summer and 17:43 in winter: the old comment gave the summer times only, and since November they
    were an hour off. The times in the comment are computed here from the cron lines."""
    def local(day: str) -> str:
        y, mo, d = map(int, day.split("-"))
        return " / ".join(f"{datetime(y, mo, d, h, m, tzinfo=timezone.utc).astimezone(PACIFIC):%H:%M}" for h, m in run_times())

    comment = comment_above_the_cron_lines()
    assert " / ".join(f"{h:02d}:{m:02d}" for h, m in run_times()) + " UTC" in comment
    assert f"{local('2026-07-01')} in summer (PDT, UTC-7)" in comment
    assert f"{local('2026-12-01')} in winter (PST, UTC-8)" in comment
