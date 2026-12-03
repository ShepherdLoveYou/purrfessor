"""Run the generated page in headless Chrome: a pretended clock, scripted actions, and a probe that reads the page back.
The page's CDN files are removed first (unless a layout test asks for them), so most tests need Chrome but no network.
在无头 Chrome 里运行生成的页面：假时钟、脚本化的操作、最后读回页面状态。默认去掉 CDN 文件，所以大多数测试不需要网络。"""
from __future__ import annotations

import glob
import html as htmllib
import json
import re
import shutil
import subprocess
import urllib.request
from functools import lru_cache
from pathlib import Path

import pytest
from conftest import CONFIG

from purrfessor import vendor


def _shell() -> str:
    """The stripped-down headless browser (puppeteer's cache or the PATH) if there is one: it has no window, no GPU process and, on macOS, no
    Dock icon that jumps for every page a test renders, and it starts several times faster than the full app.
    有精简版无头浏览器（puppeteer 缓存或 PATH 里）就优先用它：没有窗口、没有 GPU 进程，macOS 上也不会每渲染一页就让 Dock 图标跳一下，启动也快得多。"""
    found = sorted(glob.glob(str(Path.home() / ".cache/puppeteer/chrome-headless-shell/*/*/chrome-headless-shell")))
    return shutil.which("chrome-headless-shell") or (found[-1] if found else "")


CHROME = next((p for p in [_shell(), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
               if p and shutil.os.path.exists(p)), None)


def _text(out) -> str:
    return out.decode(errors="replace") if isinstance(out, bytes) else (out or "")


def render_dom(html: str, tmp_path, name: str = "p.html", timeout: int = 40, tries: int = 2, needs: str = "") -> str:
    """The page's DOM after Chrome ran it. A Chrome that gave nothing back (it stalled on a loaded machine and was killed at `timeout`,
    or quit at once) is started once more, on a profile of its own (the killed one may still hold its lock): a stall costs a retry, not a
    test, and these tests are the deploy's gate. So is a DOM without `needs` (text a complete run has, like the probe's element): on a
    loaded machine Chrome can dump the page before the probe's timer has run. Still nothing: the error says what Chrome printed.
    A test that opens the page again (the choice it stored, kept in localStorage) finds the retry's profile where the first one was: the retry that worked takes its place.
    Chrome 在负载高的机器上偶尔卡住：没有输出，或者输出里没有 needs（探针还没跑）：就换一个新的用户目录再试一次；还是没有，就写进失败信息。
    之后再打开这个页面的测试（读它存在 localStorage 里的选择）会在原来的位置找到重试的用户目录：成功的那一次顶替第一次的目录。"""
    f = tmp_path / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html, encoding="utf-8")
    err = dom = ""
    for attempt in range(tries):
        profile = "ud" if attempt == 0 else f"ud-retry{attempt}"       # the first is the one a test may come back to (its localStorage)
        cmd = [CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp_path / profile}",
               "--virtual-time-budget=4000", "--dump-dom", f.as_uri()]
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            dom, err = done.stdout, done.stderr
        except subprocess.TimeoutExpired as e:   # a per-second timer can keep Chrome alive after it dumped the DOM
            dom, err = _text(e.output), _text(e.stderr)
        if dom.strip() and needs in dom:
            if attempt and (tmp_path / profile).is_dir():       # the retry's profile now is the one a test comes back to: what the page stored (its localStorage) must not be lost with the first
                shutil.rmtree(tmp_path / "ud", ignore_errors=True)
                shutil.move(str(tmp_path / profile), str(tmp_path / "ud"))
            return dom
    said = (dom if dom.strip() else err).strip()[-600:] or "(nothing)"
    what = f"no page with {needs!r}" if needs and dom.strip() else "no page"
    raise RuntimeError(f"Chrome gave {what} in {tries} tries (killed after {timeout} s each). What it printed last: {said}")


needs_chrome = pytest.mark.skipif(CHROME is None, reason="no Chrome")


# every file the page takes from a CDN, from the table the page's <head> is made from, so that a version bump needs no change here
CDN_URLS = vendor.all_urls()
TABLER_CSS = vendor.url("tabler", "dist/css/tabler.min.css")


@lru_cache(maxsize=1)
def cdn_reachable() -> bool:
    """A quick ping from Python, so that a machine with no network skips at once. It cannot promise that Chrome gets the
    files too (see run_page: a layout test skips itself when a CDN file did not arrive). Asked only when a `network` test is
    about to run (conftest.py), so the deploy gate, which leaves those out, never waits for the CDN."""
    try:
        urllib.request.urlopen(TABLER_CSS, timeout=5).close()
        return True
    except OSError:
        return False


# A test that needs the CDN's real files: marked `network` (the deploy gate runs `pytest -m "not network and not template"`) and skipped, by
# conftest.pytest_runtest_setup, when the CDN cannot be reached
needs_cdn = pytest.mark.network
# in the page: did every CDN stylesheet and FullCalendar arrive, and does Tabler define its variables (a 200 that is not CSS)?
CDN_LOADED = ("[].every.call(document.querySelectorAll('link[rel=stylesheet][href^=\"https:\"]'), function (l) { return !!l.sheet; })"
              " && !!window.FullCalendar && !!getComputedStyle(document.body).getPropertyValue('--tblr-body-bg').trim()")
PLAIN = CONFIG.split("[[recurring]]")[0]      # no weekly homework task to get in the way of "the next deadline"

CLOCK = """<script>(function () {
  var Real = Date, base = Real.now(), at = Date.parse("%s"), shift = 0;
  function now() { return at + shift + (Real.now() - base); }
  window.Date = class extends Real { constructor(...a) { if (a.length) super(...a); else super(now()); } static now() { return now(); } };
  window.jump = function (ms) { shift += ms; };
  %s
})();</script>"""
BLOCK_STORAGE = 'Object.defineProperty(window, "localStorage", { get: function () { throw new Error("blocked"); } });'


def framed(doc: str, width: int, height: int) -> str:
    """The page in an iframe of exactly this size: headless Chrome will not open a window narrower than 500 px, and media
    queries (max-width: 575px …) answer for the iframe. srcdoc keeps it same-origin: the probe writes its result into the outer page."""
    return ('<!doctype html><meta charset="utf-8"><body style="margin:0">'
            f'<iframe id="f" style="width:{width}px;height:{height}px;border:0" srcdoc="{htmllib.escape(doc, quote=True)}"></iframe>')


def hermetic(page: str) -> str:
    """The page without its CDN files (no FullCalendar, no Tabler CSS): the script copes with a missing calendar."""
    return re.sub(r'<link rel="stylesheet" href="(?:https://|/)[^"]+">|<script defer src="(?:https://|/)[^"]+"(?: data-fc="\w+")?></script>', "", page)


def run_page(page, tmp_path, now, probe="null", steps=(), blocked_storage=False, size=None, cdn=False, init="", css="",
             name="p.html"):
    """Load page.html in Chrome with the clock at `now`; `steps` = [(virtual ms, js)] run in order (the js can call
    jump(ms) to move the clock on); at 3.5 s the value of the JS expression `probe` is returned, parsed from JSON.
    cdn=True keeps Tabler / FullCalendar (layout tests need the real CSS) and skips the test if Chrome did not get all of
    them (the deploy runs the suite as its gate: a CDN hiccup must not block it); `init` is JS that runs before the page's own,
    `css` is added to the head (a stand-in for the Tabler rules a test needs), `name` is the file name ("archive/2026-10-09.html"
    makes it a snapshot page); `size` = (width, height) of the viewport, from 320 up (see framed)."""
    run = "".join(f'setTimeout(function () {{ {js} }}, {ms});' for ms, js in steps)
    loaded = f'out.setAttribute("data-cdn", {CDN_LOADED} ? "ok" : "missing");' if cdn else ""
    # The page's localStorage at the end of the run is read back too (storage-result): see KEPT below.
    out = (f'setTimeout(function () {{ var r; try {{ r = JSON.stringify({probe}); }} catch (e) {{ r = JSON.stringify("ERR " + e); }}'
           f'var out = document.createElement("pre"); out.id = "probe-result"; out.textContent = r; {loaded}'
           f'var ls = ""; try {{ ls = JSON.stringify(Object.assign({{}}, window.localStorage)); }} catch (e) {{}}'
           f'var kept = document.createElement("pre"); kept.id = "storage-result"; kept.textContent = ls;'
           f'var host = (window.parent !== window ? window.parent.document : document).body;'      # a framed page reports to its frame
           f'host.appendChild(out); host.appendChild(kept); }}, 3500);')
    # What a visit left in localStorage is kept here and put back at the start of the next visit with the same tmp_path (the profile a test comes back to).
    # Chrome's own copy is written to disk a moment after the page stored it, and a Chrome that is stopped at once, or killed, may not have written it yet:
    # on a loaded runner the second visit then found an empty store (two tests failed once each on GitHub, on different days, for that reason alone).
    # 一次访问留在 localStorage 里的内容记在这里，同一个 tmp_path 的下一次访问开头先写回去（测试要"回来"的就是这个用户目录）。Chrome 自己的那份是页面存下之后
    # 过一会儿才写盘的，马上被停掉或被杀掉的 Chrome 可能还没写：负载高的运行机器上，第二次访问就读到空的存储（GitHub 上有两个测试因此各失败过一次）。
    KEPT = tmp_path / "localstorage.json"
    restore = ""
    if not blocked_storage and KEPT.exists():
        restore = "try { var kept = %s; for (var k in kept) localStorage.setItem(k, kept[k]); } catch (e) {} " % KEPT.read_text(encoding="utf-8")
    doc = page.html if hasattr(page, "html") else page
    doc = doc if cdn else hermetic(doc)
    doc = doc.replace("<head>", f"<head><style>{css}</style>" + CLOCK % (now.isoformat(), (BLOCK_STORAGE if blocked_storage else restore) + init), 1)
    doc = doc.replace("</body>", f"<script>{run}{out}</script></body>")
    assert not (size and name != "p.html"), "a sized page runs in an iframe: it has no file name of its own"
    dom = render_dom(framed(doc, *size) if size else doc, tmp_path, name=name, needs='id="probe-result"')    # a DOM without the probe is run again
    found = re.search(r'<pre id="probe-result"[^>]*>(.*?)</pre>', dom, re.S)
    assert found, "the probe never ran: " + dom[-600:]
    left = re.search(r'<pre id="storage-result"[^>]*>(.*?)</pre>', dom, re.S)
    text = htmllib.unescape(left.group(1)).strip() if left and not blocked_storage else ""
    if text == "{}":
        KEPT.unlink(missing_ok=True)                 # the visit cleared it: nothing is left for the next
    elif text:
        KEPT.write_text(text, encoding="utf-8")
    if cdn and 'data-cdn="missing"' in dom:      # the ping from Python passed, but Chrome did not get every file: a flaky CDN is not a bug
        pytest.skip("a CDN file did not load in Chrome")
    return json.loads(htmllib.unescape(found.group(1)))
