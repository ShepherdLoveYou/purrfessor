"""The GitHub workflows, read as text (no YAML library is needed): what the deploy gate runs, when it runs, and that what
it installs and calls is pinned. A mistake here shows up only on the next scheduled run, hours later and on GitHub's
machines, so the contracts are checked here. 工作流文件的约定：部署前跑什么测试、什么时候跑、依赖有没有钉死。"""
from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
TESTS_YML = (ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")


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
