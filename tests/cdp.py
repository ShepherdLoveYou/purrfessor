"""A small remote control for headless Chrome over its debugging pipe: real mouse taps (hit-tested at a point), real key presses, emulated media
(dark mode, forced colours, reduced motion), a window of an exact width, several tabs on one profile, and a reload. Standard library only; a
child process, two pipes, JSON messages that end in a NUL byte. tests/browser.py runs a page once and reads it back; this is for the tests that
have to USE the page like a person (tap, press arrow keys, come back later). It needs a POSIX system (the two pipes are inherited as fd 3 and 4).
无头 Chrome 的遥控：真实的鼠标点击（按坐标命中）、真实按键、模拟的深色模式、强制颜色和减少动效、精确宽度的窗口、同一份用户资料里的多个标签页、刷新。
只用标准库：一个子进程、两根管道、以 NUL 结尾的 JSON 消息。browser.py 是"把页面跑一遍再读回来"；这里是给必须像人一样用页面（点、按方向键、
过一会儿再回来）的测试用的。需要 POSIX 系统（两根管道作为 fd 3 和 4 传给子进程）。"""
from __future__ import annotations

import fcntl
import functools
import itertools
import json
import os
import select
import subprocess
import time
from pathlib import Path

from browser import CHROME

CAN_DRIVE = CHROME is not None and os.name == "posix"


class Gone(RuntimeError):
    """Chrome did not answer in time, or quit, or refused a command."""


def steady(test):
    """Run a test that drives Chrome once more when Chrome stalled or quit (Gone): these tests are part of the deploy's gate, and a loaded machine must cost a
    retry, not a cancelled deploy (tests/browser.py does the same for a page it dumps). The second run starts a Chrome on a profile of its own.
    如果 Chrome 卡住或退出了（Gone），把测试再跑一次：这些测试在部署闸门里，机器负载高只该多试一次，不该让部署被取消（browser.py 对 dump 页面也是这样）。"""
    @functools.wraps(test)
    def run(*args, **kwargs):
        try:
            return test(*args, **kwargs)
        except Gone:
            return test(*args, **kwargs)
    return run


class Chrome:
    """One headless Chrome on a profile directory of its own; `with Chrome(tmp_path) as chrome:`. Tabs of one Chrome share its storage."""

    started = itertools.count(1)

    def __init__(self, workdir: Path, name: str = "cdp", timeout: float = 30.0):
        self.timeout, self.next_id, self.buf, self.events = timeout, 0, b"", []
        # the four ends sit above fd 4, so that putting two of them on fd 3 and 4 in the child can never overwrite another
        def high(fd: int) -> int:
            moved = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
            os.close(fd)
            return moved
        to_chrome, from_us, to_us, from_chrome = (high(fd) for fd in (*os.pipe(), *os.pipe()))

        def inherit():                       # Chrome reads its commands from fd 3 and writes its answers to fd 4
            os.dup2(to_chrome, 3, inheritable=True)
            os.dup2(from_chrome, 4, inheritable=True)
        cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--remote-debugging-pipe", f"--user-data-dir={workdir / f'{name}-{next(Chrome.started)}'}", "about:blank"]
        self.proc = subprocess.Popen(cmd, preexec_fn=inherit, close_fds=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(to_chrome)
        os.close(from_chrome)
        self.out, self.inp = from_us, to_us

    def __enter__(self) -> "Chrome":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        for fd in (self.out, self.inp):
            try:
                os.close(fd)
            except OSError:
                pass
        self.proc.kill()
        self.proc.wait()

    def send(self, method: str, session: str | None = None, **params) -> int:
        self.next_id += 1
        msg = {"id": self.next_id, "method": method, "params": params, **({"sessionId": session} if session else {})}
        os.write(self.out, json.dumps(msg).encode() + b"\0")
        return self.next_id

    def read(self, until: float) -> dict:
        """The next message from Chrome (an answer or an event), or Gone when `until` has passed."""
        while b"\0" not in self.buf:
            left = until - time.monotonic()
            if left <= 0 or not select.select([self.inp], [], [], left)[0]:
                raise Gone("Chrome did not answer in time")
            chunk = os.read(self.inp, 1 << 20)
            if not chunk:
                raise Gone("Chrome quit")
            self.buf += chunk
        raw, self.buf = self.buf.split(b"\0", 1)
        return json.loads(raw)

    def call(self, method: str, session: str | None = None, **params) -> dict:
        want = self.send(method, session, **params)
        until = time.monotonic() + self.timeout
        while True:
            msg = self.read(until)
            if msg.get("id") == want:
                if "error" in msg:
                    raise Gone(f"{method}: {msg['error'].get('message')}")
                return msg.get("result", {})
            if "method" in msg:
                self.events.append(msg)

    def tab(self, width: int = 1280, height: int = 900, **media) -> "Tab":
        target = self.call("Target.createTarget", url="about:blank")["targetId"]
        session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        tab = Tab(self, session, target)
        tab.call("Page.enable")
        tab.call("Runtime.enable")
        tab.size(width, height)
        tab.emulate(**media)
        return tab


class Tab:
    def __init__(self, chrome: Chrome, session: str, target: str):
        self.chrome, self.session, self.target = chrome, session, target

    def call(self, method: str, **params) -> dict:
        return self.chrome.call(method, self.session, **params)

    def size(self, width: int, height: int) -> None:
        """A page of exactly this CSS size (a headless window refuses to be narrower than 500 px; this is not a window)."""
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)

    def emulate(self, scheme: str = "light", forced: bool = False, reduced: bool = False) -> None:
        feats = [{"name": "prefers-color-scheme", "value": scheme}, {"name": "forced-colors", "value": "active" if forced else "none"},
                 {"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"}]
        self.call("Emulation.setEmulatedMedia", features=feats)

    def before_load(self, js: str) -> None:
        """JS that runs in every document of this tab before any script of the page."""
        self.call("Page.addScriptToEvaluateOnNewDocument", source=js)

    def goto(self, url: str, settle: float = 0.3) -> None:
        """Open a URL and wait until the page's load event has fired (and a moment more, for the timers the load started)."""
        self.chrome.events.clear()
        self.call("Page.navigate", url=url)
        self.wait_event("Page.loadEventFired")
        time.sleep(settle)

    def reload(self, settle: float = 0.3) -> None:
        self.chrome.events.clear()
        self.call("Page.reload")
        self.wait_event("Page.loadEventFired")
        time.sleep(settle)

    def wait_event(self, name: str) -> None:
        until = time.monotonic() + self.chrome.timeout
        while not any(e["method"] == name and e.get("sessionId") == self.session for e in self.chrome.events):
            msg = self.chrome.read(until)
            if "method" in msg:
                self.chrome.events.append(msg)

    def eval(self, js: str):
        """The value of a JS expression (a promise is awaited), as JSON data."""
        done = self.call("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in done:
            raise Gone("page script failed: " + json.dumps(done["exceptionDetails"])[:400])
        return done["result"].get("value")

    def sleep(self, seconds: float) -> None:
        """Wait in the page's own time (its timers and transitions run) by asking the page to answer after that long."""
        self.eval(f"new Promise(function (r) {{ setTimeout(r, {int(seconds * 1000)}); }})")

    def tap(self, x: float, y: float) -> None:
        """A finger or a mouse button on this point of the page: whatever is on top there gets the click (hit testing is Chrome's, not ours)."""
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1, buttons=0 if kind == "mouseReleased" else 1)

    def press(self, key: str) -> None:
        """One real key press: `key` is a DOM key name such as ArrowRight, ArrowLeft, Tab, Space."""
        codes = {"ArrowRight": 39, "ArrowLeft": 37, "ArrowDown": 40, "ArrowUp": 38, "Tab": 9, " ": 32, "Enter": 13}
        base = {"key": key, "code": "Space" if key == " " else key, "windowsVirtualKeyCode": codes[key], "nativeVirtualKeyCode": codes[key]}
        self.call("Input.dispatchKeyEvent", type="keyDown", **base, **({"text": " "} if key == " " else {}))
        self.call("Input.dispatchKeyEvent", type="keyUp", **base)

    def close(self) -> None:
        self.chrome.call("Target.closeTarget", targetId=self.target)
