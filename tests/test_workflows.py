"""The GitHub workflows, read as text (no YAML library is needed): what the deploy gate runs, when it runs, and that what
it installs and calls is pinned. A mistake here shows up only on the next scheduled run, hours later and on GitHub's
machines, so the contracts are checked here. 工作流文件的约定：部署前跑什么测试、什么时候跑、依赖有没有钉死。"""
from __future__ import annotations

import ast
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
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

GATE = 'pytest -m "not network and not template"'


def test_the_deploy_gate_leaves_out_the_tests_that_need_the_cdn_and_the_template_s_own():
    """A jsDelivr hiccup on the runner cancelled four scheduled deploys (2026-10-07, 10-28, 11-05, 11-08). The `template` ones
    read the cron lines and the comment above them, which a copy changes for its time zone (see the schedule below)."""
    assert run_script(step(DEPLOY, "Test")) == GATE


def commands_of_the_tests_workflow(event: str, enabled: str) -> list[str]:
    """What the Tests workflow runs for `event` in a copy whose repository variable PURRFESSOR_ENABLED is `enabled` ("" = not
    set): the `if` of each step is a GitHub expression, which is Python once && and || are spelled out."""
    assert not re.search(r"^    if:", TESTS_YML, re.M), "a condition on the job would hide the steps' own"
    ns = {"github": SimpleNamespace(event_name=event), "vars": SimpleNamespace(PURRFESSOR_ENABLED=enabled)}
    steps = re.findall(r"^      - name: .+\n        if: (.+)\n        run: (pytest.*)$", TESTS_YML, re.M)
    return [run for cond, run in steps if eval(cond.replace("&&", " and ").replace("||", " or "), {"__builtins__": {}}, ns)]  # noqa: S307


@pytest.mark.parametrize("event", ["push", "pull_request", "workflow_dispatch"])
@pytest.mark.parametrize("enabled", ["", "false"])
def test_the_template_and_a_copy_that_does_not_deploy_run_every_test_on_every_event(event, enabled):
    assert commands_of_the_tests_workflow(event, enabled) == ["pytest"]


def test_a_deployed_copy_runs_all_but_the_template_s_tests_on_a_pull_request_and_a_manual_run_and_the_network_ones_on_a_push():
    """On a push the Deploy workflow runs the gate, which leaves out the `network` tests: they ran nowhere there. They now run
    here, alone (a red mark on this workflow, not a lost deploy), and together the two cover the whole suite but the `template`
    tests, which only the template runs."""
    for event in ("pull_request", "workflow_dispatch"):
        assert commands_of_the_tests_workflow(event, "true") == ['pytest -m "not template"']
    assert commands_of_the_tests_workflow("push", "true") == ["pytest -m network"]
    assert run_script(step(DEPLOY, "Test")) == GATE


def test_the_workflows_and_the_marker_leave_out_the_same_tests():
    """What a deployed copy skips is named once in each place that decides it: the gate and the Tests workflow say `template`,
    and pyproject.toml registers it, so that a typo in a marker is not a test that silently runs (or not) everywhere."""
    assert "not template" in " ".join(commands_of_the_tests_workflow("pull_request", "true"))
    markers = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pytest"]["ini_options"]["markers"]
    assert {m.split(":")[0] for m in markers} == {"network", "template"}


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
    tools it calls replaced by scripts that write what they were asked into $LOG. `tools` = {name: shell text}. `sleep` is
    always replaced (by nothing, but it is logged): a pause between two tries must not make a test wait."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for tool, body in {"sleep": "exit 0", **(tools or {})}.items():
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


TRY = 'n=$(cat tries 2>/dev/null || echo 0); n=$((n + 1)); echo $n > tries; echo "npm error try $n" >&2'      # counts its calls
FLAKY = f'{TRY}; [ "$n" -ge 2 ]'            # fails once, works the second time
BROKEN = f"{TRY}; exit 1"                   # never works (a changed password, or npm down for good)


@needs_bash
def test_a_decrypt_that_fails_once_is_tried_again_and_says_nothing_of_it(tmp_path):
    """One npm hiccup used to drop the previous page: no agent memory and no last good data for the whole run."""
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": FLAKY})
    assert done.returncode == 0 and "previous snapshot decrypted" in done.stdout
    assert [c.split()[0] for c in calls(tmp_path)] == ["purrfessor", "npx", "sleep", "npx"]
    assert "Could not decrypt" not in done.stdout and "npm error" not in done.stdout + done.stderr      # a retried failure is not shown


@needs_bash
def test_a_decrypt_that_never_works_is_tried_three_times_with_short_pauses_and_shows_only_the_last_output(tmp_path):
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": BROKEN})
    assert done.returncode == 0                                                    # the build still goes on without the comparison
    assert [c.split()[0] for c in calls(tmp_path)] == ["purrfessor", "npx", "sleep", "npx", "sleep", "npx"]
    pauses = [int(c.split()[1]) for c in calls(tmp_path) if c.startswith("sleep")]
    assert pauses and all(0 < p <= 15 for p in pauses) and sum(pauses) <= 30      # short: a changed password costs half a minute at most
    assert "Could not decrypt the previous snapshot (password changed?)" in done.stdout
    assert "npm error try 3" in done.stdout and "npm error try 1" not in done.stdout and "npm error try 2" not in done.stdout


@needs_bash
def test_the_output_of_a_failed_decrypt_cannot_pass_for_a_workflow_command(tmp_path):
    """The last output is shown to find out why; a line of it that began with "::" would be run by GitHub as a command."""
    noisy = f'{TRY}; echo "::error::injected" >&2; echo "::add-mask::x"; exit 1'
    done = run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": noisy})
    assert "injected" in done.stdout and not [x for x in (done.stdout + done.stderr).splitlines() if x.startswith("::")]


@needs_bash
def test_a_first_deploy_and_a_good_decrypt_never_pause(tmp_path):
    run_step("Restore last snapshot", tmp_path, RESTORE_ENV, {"purrfessor": FETCH_OK_WITH_A_PAGE, "npx": "exit 0"})
    assert not any(c.startswith("sleep") for c in calls(tmp_path))
    other = tmp_path / "other"
    other.mkdir()
    run_step("Restore last snapshot", other, RESTORE_ENV, {"purrfessor": FETCH_OK, "npx": BROKEN})
    assert [c.split()[0] for c in calls(other)] == ["purrfessor"]                  # no page: nothing to decrypt, nothing to wait for


# ---------------------------------------------------------------- the schedule

def run_times() -> list[tuple[int, int]]:
    """(hour, minute) in UTC of every cron line, in the order of the day."""
    return sorted((int(h), int(m)) for m, h in re.findall(r'^\s+- cron: "(\d+) (\d+) \* \* \*"$', DEPLOY, re.M))


def comment_above_the_cron_lines() -> str:
    m = re.search(r"^  schedule:\n((?:\s+#.*\n)+)\s+- cron:", DEPLOY, re.M)
    assert m, "no comment above the cron lines"
    return m.group(1)


@pytest.mark.template
def test_four_runs_a_day_spread_over_the_day():
    runs = run_times()
    assert len(runs) == 4 and len({h for h, _ in runs}) == 4
    gaps = [(runs[(i + 1) % 4][0] * 60 + runs[(i + 1) % 4][1] - h * 60 - m) % 1440 for i, (h, m) in enumerate(runs)]
    assert sum(gaps) == 1440 and min(gaps) >= 5 * 60                             # no two runs less than 5 hours apart


@pytest.mark.template
def test_the_runs_are_off_the_marks_where_every_other_schedule_starts():
    """GitHub starts scheduled runs late when many are queued for the same minute: :00 and :05 started up to 6 hours late
    (median 136 minutes). Nothing on a multiple of five."""
    assert all(m % 5 for _, m in run_times()), run_times()


@pytest.mark.template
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


def test_every_test_that_reads_the_schedule_is_marked_template():
    """The README tells whoever uses the template to change the cron lines (and the comment) for their time zone. A test that
    reads them (through run_times or comment_above_the_cron_lines) would stop their deploy at the first change unless the gate
    leaves it out: this finds them, so a new one cannot forget the marker. A test that reads the file some other way is found by
    the one below, which changes the schedule and runs the gate."""
    unmarked, marked = [], 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for fn in ast.walk(tree):
            if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("test")):
                continue
            reads = any(isinstance(n, ast.Name) and n.id in {"run_times", "comment_above_the_cron_lines"} for n in ast.walk(fn))
            is_marked = "mark.template" in " ".join(ast.unparse(d) for d in fn.decorator_list)
            marked += reads and is_marked
            if reads and not is_marked:
                unmarked.append(f"{path.name}::{fn.name}")
    assert not unmarked, unmarked
    assert marked == 3                                # the scan sees the tests it is about


@pytest.mark.template
@pytest.mark.parametrize("change", ["hours moved", "two runs", "comment says nothing"])
def test_a_copy_that_changes_its_schedule_still_passes_the_deploy_gate(tmp_path, change):
    """What a template user does after reading the README, as it was found: the cron hours moved by 3 and nothing else failed one
    test (the comment's Pacific table), a comment rewritten as a correct Eastern table failed it too, and two cron lines failed
    the four-runs one. The gate's own command is run on a copy of the repository's tests and workflows, with the file changed."""
    if os.environ.get("PURRFESSOR_GATE_COPY"):          # the copy runs this file too: if its gate did not leave this test out, it must not start another
        pytest.skip("the run inside the copy")
    for name in (".github", "tests", "pyproject.toml"):
        src = ROOT / name
        shutil.copytree(src, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__")) if src.is_dir() else shutil.copy(src, tmp_path / name)
    deploy = tmp_path / ".github" / "workflows" / "deploy.yml"
    text = deploy.read_text(encoding="utf-8")
    if change == "hours moved":
        text = re.sub(r'- cron: "(\d+) (\d+) \* \* \*"', lambda m: f'- cron: "{m.group(1)} {(int(m.group(2)) + 3) % 24} * * *"', text)
    elif change == "two runs":
        text = re.sub(r'^\s+- cron: "(?:17 7|17 19) \* \* \*"\n', "", text, flags=re.M)
    else:
        text = re.sub(r"^  schedule:\n(?:\s+#.*\n)+", "  schedule:\n", text, flags=re.M)
    deploy.write_text(text, encoding="utf-8")
    assert text != (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
    gate = run_script(step(DEPLOY, "Test"))                                            # whatever the workflow really runs
    cmd = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:warnings", *shlex.split(gate)[1:], "tests/test_workflows.py"]
    done = subprocess.run(cmd, cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(ROOT), "PURRFESSOR_GATE_COPY": "1"}, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stdout[-1500:]
    assert "passed" in done.stdout and "deselected" in done.stdout                        # the three schedule tests were left out, not lost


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


# ---------------------------------------------------------------- the deploy log says nothing about the password

def test_no_step_of_the_deploy_says_anything_about_the_site_password():
    """A public repository's Actions logs and annotations are public. A step that warned "SITE_PASSWORD has fewer than 14
    characters" told everyone, on every run, that the password was short. `purrfessor init` tells the owner instead, in their
    own terminal (tests/test_cli.py). The only thing a log may say is that the secret is missing."""
    code = "\n".join(x for x in DEPLOY.splitlines() if not x.lstrip().startswith("#"))              # not the comments
    assert "${#" not in code                                                       # nothing takes the length of anything
    said = [x.strip() for x in code.splitlines() if re.search(r"::(warning|notice|error)::", x) and re.search(r"password", x, re.I)]
    assert len(said) == 1 and "SITE_PASSWORD secret is missing" in said[0], said
    assert "Warn when the site password is short" not in DEPLOY


def test_only_the_steps_that_need_the_password_get_it():
    """The steps that decrypt and encrypt see the secret, and no other; no step takes it at the job level."""
    names = re.findall(r"^      - name: (.+)$", DEPLOY, re.M)
    with_it = [n for n in names if "SITE_PASSWORD: ${{ secrets.SITE_PASSWORD }}" in step(DEPLOY, n)]
    assert with_it == ["Restore last snapshot", "Encrypt and assemble site", "Check the page opens with the password"]
    assert not re.search(r"^    env:\n(?:      .*\n)*      SITE_PASSWORD", DEPLOY, re.M)


def test_short_stays_because_staticrypt_without_it_asks_a_question_nobody_can_answer():
    """Checked with 3.5.4 in a shell with no keyboard: below 14 characters it prints "Do you want to still want to use the
    shorter password? [y/N]", gets no answer, writes no page and still exits 0, so the deploy would stop one step later on a
    missing file. `purrfessor init` is what tells the owner about a short password instead."""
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


# ---------------------------------------------------------------- the front-end files are published with the page

def steps(text: str) -> list[str]:
    """The names of the steps (the action for one with no name), in order."""
    return [a or b for a, b in re.findall(r"^      - (?:name: (.+)|uses: (.+))$", text, re.M)]


def test_the_workflow_fetches_the_front_end_files_after_it_knows_the_site_layout_and_before_the_build():
    order = steps(DEPLOY)
    assert order.index("Site layout and salt") < order.index("Fetch the front-end files") < order.index("Build")
    assert run_script(step(DEPLOY, "Fetch the front-end files")) == 'purrfessor vendor fetch --out "_site/${PAGE}vendor"'


def test_the_build_gets_the_absolute_base_the_files_are_served_from():
    assert '--vendor-base "$VENDOR_BASE"' in run_script(step(DEPLOY, "Build"))
    assert "VENDOR_BASE" in run_script(step(DEPLOY, "Site layout and salt")) or "ci-env" in run_script(step(DEPLOY, "Site layout and salt"))


def test_the_workflow_checks_the_files_the_built_page_links_to_before_it_uploads_anything():
    block = run_script(step(DEPLOY, "Check the front-end files the page links to"))
    assert block == 'purrfessor vendor check --out "_site/${PAGE}vendor" --page _build/index.html --base "$VENDOR_BASE"'
    order = steps(DEPLOY)
    assert order.index("Encrypt and assemble site") < order.index("Check the front-end files the page links to") < order.index("actions/upload-pages-artifact@v5")


@needs_bash
def test_a_failed_fetch_of_the_front_end_files_fails_the_step_so_nothing_is_published(tmp_path):
    env = {"PAGE": "today/"}
    assert run_step("Fetch the front-end files", tmp_path, env, {"purrfessor": "exit 1"}).returncode != 0
    done = run_step("Fetch the front-end files", tmp_path, env, {"purrfessor": "exit 0"})
    assert done.returncode == 0 and calls(tmp_path)[-1] == "purrfessor vendor fetch --out _site/today/vendor"


@needs_bash
def test_a_failed_check_of_the_front_end_files_fails_the_step(tmp_path):
    env = {"PAGE": "", "VENDOR_BASE": "/repo/vendor/"}
    assert run_step("Check the front-end files the page links to", tmp_path, env, {"purrfessor": "exit 1"}).returncode != 0
    done = run_step("Check the front-end files the page links to", tmp_path, env, {"purrfessor": "exit 0"})
    assert calls(tmp_path)[-1] == "purrfessor vendor check --out _site/vendor --page _build/index.html --base /repo/vendor/"
