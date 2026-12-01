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


JOB_ENV = dict(re.findall(r'^      ([A-Z_]+): "([^"]*)"$', DEPLOY.split("    steps:")[0], re.M))              # what every step of the job gets
RESTORE_ENV = {**JOB_ENV, "PAGE_URL": "https://someone.github.io/repo/today", "PAGE": "today/", "SALT": "salt",
               "SITE_PASSWORD": "a long password"}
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
    assert decrypt.startswith("npx --yes staticrypt@3.5.4 _prev/index.html --decrypt") and "-p a long password" in decrypt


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


# ---------------------------------------------------------------- what the workflows install and call is pinned

def test_staticrypt_is_one_exact_release_and_every_call_uses_it():
    """`npx staticrypt@3` took whatever 3.x was newest on every run, with the site password on its command line, and Dependabot
    cannot see npx. The release is named once (the job's env) and every call reads it from there."""
    pins = re.findall(r'^\s+STATICRYPT: "(staticrypt@\d+\.\d+\.\d+)"$', DEPLOY, re.M)
    assert len(pins) == 1
    code = "\n".join(x for x in DEPLOY.splitlines() if not x.lstrip().startswith("#"))          # not the comments about it
    calls = re.findall(r"\bnpx (.*)", code)
    assert len(calls) == 3 and all(c.split()[:2] == ["--yes", '"$STATICRYPT"'] for c in calls), calls
    assert re.findall(r"staticrypt@[\w.]+", code) == pins                          # no other spelling of it anywhere


def test_an_action_from_outside_github_is_pinned_to_a_commit_with_its_release_in_a_comment():
    """The keepalive job may write to Actions: a tag can be moved, a commit cannot. Dependabot's github-actions updater moves the
    commit and the comment together. Actions published by GitHub itself (actions/…) keep their major tag."""
    pinned = 0
    for name, text in (("deploy.yml", DEPLOY), ("test.yml", TESTS_YML)):
        for owner, ref, rest in re.findall(r"uses: ([\w.-]+)/[\w./-]+@(\S+)(.*)", text):
            if owner == "actions":
                continue
            assert re.fullmatch(r"[0-9a-f]{40}", ref) and re.fullmatch(r" # v\d+\.\d+\.\d+", rest), (name, owner, ref, rest)
            pinned += 1
    assert pinned >= 1 and re.search(r"uses: liskin/gh-workflow-keepalive@[0-9a-f]{40} # v\d+\.\d+\.\d+$", DEPLOY, re.M)


# ---------------------------------------------------------------- a short site password is said, not hidden

SHORT = "Warn when the site password is short"
WARNING = re.search(r'echo "(::warning::[^"]+)"', run_script(step(DEPLOY, SHORT))).group(1)


@needs_bash
@pytest.mark.parametrize("password", ["a", "short", "hunter2", "1234567890123", "p@ss w0rd!", "$(echo hack)", '"; exit 1; "',
                                      "`id`", "-n", "!", "(", "*", "%s%s", "a\nb"])
def test_a_password_under_14_characters_is_warned_about_and_never_printed(tmp_path, password):
    done = run_step(SHORT, tmp_path, {"SITE_PASSWORD": password})
    assert done.returncode == 0                                                   # a warning, never a failure
    assert done.stdout.strip() == WARNING and done.stderr == ""                   # the same text for every one: no password, no length
    assert "14 characters" in WARNING and "fewer than" in WARNING


@needs_bash
@pytest.mark.parametrize("password", ["12345678901234", "correct horse battery staple", "x" * 200, "$(echo hacked) and more", "- - - - - - - -"])
def test_a_password_of_14_characters_or_more_is_not_warned_about(tmp_path, password):
    done = run_step(SHORT, tmp_path, {"SITE_PASSWORD": password})
    assert done.returncode == 0 and done.stdout == "" and done.stderr == ""


@needs_bash
def test_a_missing_password_is_left_to_the_step_that_needs_it(tmp_path):
    """"SITE_PASSWORD secret is missing" is an error of the encrypting step; this one stays quiet and does not fail."""
    for env in ({}, {"SITE_PASSWORD": ""}):
        done = run_step(SHORT, tmp_path, env)
        assert done.returncode == 0 and done.stdout == ""
    assert "SITE_PASSWORD secret is missing" in step(DEPLOY, "Encrypt and assemble site")


def test_only_the_steps_that_need_the_password_get_it():
    """The warning step sees the secret, as the encrypting and decrypting steps do; no step takes it at the job level."""
    assert "SITE_PASSWORD: ${{ secrets.SITE_PASSWORD }}" in step(DEPLOY, SHORT)
    assert not re.search(r"^    env:\n(?:      .*\n)*      SITE_PASSWORD", DEPLOY, re.M)


def test_short_stays_because_staticrypt_without_it_asks_a_question_nobody_can_answer():
    """Checked with 3.5.4 in a shell with no keyboard: below 14 characters it prints "Do you want to still want to use the
    shorter password? [y/N]", gets no answer, writes no page and still exits 0, so the deploy would stop one step later on a
    missing file. The warning step above is what tells the owner instead."""
    assert re.search(r'-p "\$SITE_PASSWORD" --short --remember 30', step(DEPLOY, "Encrypt and assemble site"))


def test_the_retry_after_a_failed_deployment_is_still_wired():
    """What the deploy had before: the first try may fail without failing the run, a pause, and one more try that does not
    upload again. The page's address comes from whichever of the two ran."""
    first = step(DEPLOY, "Deploy to GitHub Pages")
    assert "id: deployment" in first and "continue-on-error: true" in first and "uses: actions/deploy-pages@" in first
    pause = step(DEPLOY, "Pause before the retry")
    assert "if: steps.deployment.outcome == 'failure'" in pause and "sleep 20" in pause
    retry = step(DEPLOY, "Deploy to GitHub Pages (retry)")
    assert "id: retry" in retry and "if: steps.deployment.outcome == 'failure'" in retry and "uses: actions/deploy-pages@" in retry
    assert "continue-on-error" not in retry
    assert "url: ${{ steps.retry.outputs.page_url || steps.deployment.outputs.page_url }}" in DEPLOY
    assert DEPLOY.index("name: Wait until the artifact is listed") < DEPLOY.index("id: deployment")
