"""How a change of theme eases (themes.py: FADE_JS, FADE_CSS, `go` in the head script): what is written into the page and when, and the logic of the head script
run in Node against stubs of the browser (a view transition that is there, absent, throws, rejects, never calls back or is skipped by a second one; reduced motion
on, off and flipped while the page is open; two quick changes; a storage event; blocked or junk storage). The page in a real browser, with the real View Transitions
API, is tests/test_theme_fade_browser.py. 换主题时怎样过渡（themes.py 的 FADE_JS、FADE_CSS 和头部脚本里的 `go`）：什么时候写进页面、写了什么，以及头部脚本的逻辑：
用 Node 和浏览器的替身来跑（视图过渡存在、不存在、抛错、被拒绝、永不回调、被第二次过渡跳过；减少动效开、关、页面打开时改变；连续两次切换；storage 事件；
存储被禁用或存了乱值）。真浏览器里用真实 API 的是 tests/test_theme_fade_browser.py。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from conftest import FakeCanvas, item, pt
from test_theme_page import conf_tables
from test_themes import MINE, prep

from purrfessor import picture_card, themes

NOW = pt("2026-10-09 12:00")
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="no node: these tests run the head script in Node")
TWO = {"offer": ["default", "mine"], "custom": [MINE]}                          # a switch
FOUR = {}                                                                       # the template's four themes: the swatch row
SWATCHES = {**TWO, "picker_style": "swatches"}                                  # two themes, the swatch row
WITH_PICKER = {"switch": TWO, "four": FOUR, "swatches of two": SWATCHES, "five": {"custom": [MINE]}}
CHOICE = {"switch": "mine", "four": "honey", "swatches of two": "mine", "five": "mine"}      # a theme each of them offers, other than the page's own look
NO_PICKER = {"picker false": {"picker": False}, "picker false and a default": {"picker": False, "default": "honey"},
             "picker false, a default of your own": {"picker": False, "default": "mine", "custom": [MINE]},
             "one theme offered": {"offer": ["default"]}, "one offered, a default": {"offer": ["default"], "default": "default"}}


# ---------------------------------------------------------------- what is written, and when

@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("name", WITH_PICKER)
def test_a_page_with_a_picker_carries_the_easing_once_the_switch_and_the_swatch_row_alike(name, lang):
    look = prep(WITH_PICKER[name], lang)
    assert look.picker and look.problems == []
    assert look.css.count(themes.FADE_CSS) == 1 and look.script.count(themes.FADE_JS) == 1
    assert look.css.count("::view-transition") == 2 and look.css.count("look-fade") == 4          # the two pseudo-elements; the four selectors of the fallback class
    assert look.css.count("view-transition-name") == (1 if name == "switch" else 0)                # the knob of the switch has a name of its own, nothing else does
    assert "startViewTransition" in look.script and "look-fade" in look.script and "__FADE__" not in look.script and "__GO__" not in look.script
    assert "go(el.value)" in look.script and "apply(el.value)" not in look.script               # the handler of a change the person made
    assert look.css.index(themes.FADE_CSS) > look.css.index(themes.SWITCH_CSS if name == "switch" else themes.PICKER_CSS)
    assert (themes.SWITCH_CSS in look.css) is (name == "switch")


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("name", NO_PICKER)
def test_a_page_with_no_picker_carries_nothing_of_it(name, lang):
    look = prep(NO_PICKER[name], lang)
    assert not look.picker
    for part in (look.css, look.script, themes.head(look)):
        for word in ("view-transition", "look-fade", "startViewTransition", "matchMedia", "prefers-reduced-motion", "__FADE__", "__GO__", "FADE"):
            assert word not in part, (word, name)
    assert "apply(el.value)" in look.script or look.script == ""                                # a locked page keeps the handler it had (that is never registered)


def test_a_page_without_any_theme_setting_has_no_theme_code_and_so_no_easing(build):
    html = build(NOW, FakeCanvas(planner=[item(1, 1001, "Lab 5", pt("2026-10-10 23:59"))]), config=conf_tables("picker = false")).html
    for word in ("view-transition", "look-fade", "startViewTransition", "look-css"):
        assert word not in html, word


def test_the_page_with_a_picker_has_the_easing_in_the_style_before_the_script_and_only_there(build):
    html = build(NOW, FakeCanvas(planner=[item(1, 1001, "Lab 5", pt("2026-10-10 23:59"))])).html
    assert html.count("startViewTransition") == 2                                               # the check and the call
    style = re.search(r'<style id="look-css">(.*?)</style>', html, re.S).group(1)
    assert style.count("view-transition") == 2 and style.endswith(themes.FADE_CSS) and html.index(themes.FADE_CSS) < html.index("startViewTransition") < html.index("</head>")
    assert html.count("look-fade") == 4 + 2                                                     # four selectors, and the two places where the script adds and removes the class


# ---------------------------------------------------------------- the stylesheet

def test_the_stylesheet_is_one_media_query_for_no_preference_and_holds_the_two_rules_of_the_easing():
    css = themes.FADE_CSS
    assert css.startswith("@media (prefers-reduced-motion:no-preference){") and css.endswith("}}") and css.count("@media") == 1
    assert css.count("{") == css.count("}") == 3
    assert "url(" not in css and "@import" not in css and ":has(" not in css
    old_new = re.search(r"::view-transition-old\(root\),::view-transition-new\(root\)\{([^}]*)\}", css)
    assert old_new, "the cross-fade of the two snapshots of the page has its own rule"
    declarations = dict(d.split(":", 1) for d in old_new.group(1).split(";") if d)
    assert declarations == {"animation-duration": ".35s", "animation-timing-function": "ease"}       # calm, and the default cross-fade for the rest
    assert "view-transition-name" not in css and "mix-blend-mode" not in css and "@keyframes" not in css      # no per-element names: the default root cross-fade is the whole of it
    fade = re.search(r"(html\.look-fade(?:,html\.look-fade[^,{]*)+)\{transition:([^}]*)\}", css)
    assert fade and fade.group(1) == "html.look-fade,html.look-fade *,html.look-fade *::before,html.look-fade *::after"
    items = [i.strip() for i in fade.group(2).replace(" !important", "").split(",")]
    properties = [i.split()[0] for i in items]
    assert properties == ["background-color", "color", "border-color", "fill", "stroke", "box-shadow", "outline-color", "transform"], properties
    for i in items[:-1]:
        assert re.fullmatch(r"[a-z-]+ \.3s ease", i), i                                          # about 300 ms
    assert items[-1] == "transform .2s ease"                                                    # the knob of the switch still slides while the colours ease
    assert fade.group(2).endswith(" !important")                                                # it has to beat the transitions Tabler gives a button or a form control


def test_the_knob_of_the_switch_is_named_for_the_transition_inside_the_media_query_for_no_preference_and_the_swatches_name_nothing():
    rule = "@media (prefers-reduced-motion:no-preference){.look-knob{view-transition-name:look-knob}}"
    assert themes.SWITCH_CSS.count(rule) == 1 and themes.SWITCH_CSS.count("view-transition-name") == 1
    assert "view-transition-name" not in themes.PICKER_CSS + themes.FADE_CSS + themes.ROUTING and "view-transition-name" not in prep(SWATCHES).css
    assert themes.SWITCH_CSS.index(rule) < themes.SWITCH_CSS.index("forced-colors")


def test_the_easing_is_small():
    assert len(themes.FADE_JS.encode()) <= 800 and len(themes.FADE_CSS.encode()) <= 450 and len(themes.FADE_JS.encode()) + len(themes.FADE_CSS.encode()) <= 1200
    assert len(prep(TWO).script.encode()) - len(prep({"picker": False, "default": "mine", "custom": [MINE]}).script.encode()) <= 900


# ---------------------------------------------------------------- the script, as text

def test_the_script_asks_for_reduced_motion_at_the_moment_of_the_change_and_changes_nothing_at_load():
    s = prep(TWO).script
    go = re.search(r"function go\(id\) \{(.*?)\n    \}\n", s, re.S).group(1)
    assert 'matchMedia("(prefers-reduced-motion: no-preference)")' in go                        # asked inside the function that a change calls, not once at load
    assert s.count("matchMedia(") == 1 and s.count("startViewTransition(") == 1 and s.count("look-fade") == 2
    assert "apply(LOCK ? DEF : (stored() || DEF));" in s                                        # the load: no go, no class, no transition
    assert "apply(stored() || DEF); sync();" in s                                               # another tab: at once
    line = next(l for l in s.split("\n") if "apply(LOCK" in l)
    assert line == "  apply(LOCK ? DEF : (stored() || DEF));"                                    # nothing but apply, and the function that eases comes after it, inside `if (!LOCK)`
    assert s.index(line) < s.index("function go(id)") and s.index("if (!LOCK) {") < s.index("function go(id)")
    handler = s.split('el.name !== "theme"')[1]
    assert handler.index("go(el.value)") < handler.index("setItem(KEY, cur)")                  # the choice is stored in the turn of the change, not when the transition ends


def test_the_cross_fade_is_left_out_on_a_page_that_says_its_height_moves_with_the_theme_and_the_class_is_what_is_left():
    go = themes.FADE_JS
    assert go.count('getPropertyValue("--look-moves")') == 1 and "pcard" not in go and "meme" not in go          # the script knows no meme: the card's stylesheet says it (picture_card.CSS)
    line = next(l for l in go.split("\n") if "startViewTransition &&" in l)
    assert line.strip() == 'if (document.startViewTransition && !getComputedStyle(root).getPropertyValue("--look-moves")) try {'
    assert go.index("--look-moves") < go.index("startViewTransition(run)") < go.index("classList.add")        # a page that says so goes past the try, to the class
    assert picture_card.CSS.startswith(":root{--look-moves:1}\n") and picture_card.CSS.count("--look-moves") == 1


def test_the_script_handles_every_promise_of_the_transition_and_removes_its_class_on_a_timer():
    go = themes.FADE_JS
    for promise in ("vt.ready", "vt.finished", "vt.updateCallbackDone"):
        assert promise in go, promise
    assert go.count(".catch(") == 1 and "forEach" in go                                         # one catch for the three: a skipped transition rejects them and must not be an error
    assert "try {" in go and "catch (x) {}" in go                                                # a call that throws falls back to the class
    assert re.search(r'classList\.add\("look-fade"\); run\(\);', go) and re.search(r'setTimeout\(function \(\) \{ root\.classList\.remove\("look-fade"\); \}, 400\)', go)
    assert "clearTimeout(timer)" in go                                                          # a second change starts the 400 ms again: the class never stays
    assert "setTimeout(run, 1000)" in go                                                        # a browser that never calls back still gets the new look


# ---------------------------------------------------------------- the logic, run in Node against stubs

DRIVER = r"""
"use strict";
const fs = require("fs"), vm = require("vm");
const source = fs.readFileSync(process.argv[2], "utf8").replace(/^<script>/, "").replace(/<\/script>\s*$/, "");
const KEY = "purrfessor-theme";
let unhandled = 0;
process.on("unhandledRejection", function () { unhandled++; });

function world(o) {
  o = o || {};
  const w = { applies: 0, loaded: 0, vt: 0, adds: 0, removes: 0, sets: [] };
  const attrs = {}, classes = new Set(), timers = [], pending = [], H = { doc: {}, win: {} };
  let now = 0, seq = 0, stored = o.stored === undefined ? null : o.stored;
  const calm = { on: o.calm !== false };
  const root = {
    setAttribute(k, v) { attrs[k] = v; if (k === "data-palette") w.applies++; },
    removeAttribute(k) { delete attrs[k]; if (k === "data-palette") w.applies++; },
    getAttribute(k) { return k in attrs ? attrs[k] : null; },
    classList: { add(c) { classes.add(c); w.adds++; }, remove(c) { classes.delete(c); w.removes++; } },
  };
  const metas = [{ media: "(prefers-color-scheme: light)", content: "#aaaaaa" }, { media: "(prefers-color-scheme: dark)", content: "#bbbbbb" }];
  const doc = { documentElement: root, querySelectorAll() { return metas; }, addEventListener(t, f) { H.doc[t] = f; }, getElementById() { return null; } };
  // the stylesheet of the picture card sets --look-moves on <html> (picture_card.CSS): the page says its height depends on the theme
  const getComputedStyle = function () { return { getPropertyValue(n) { return n === "--look-moves" && o.card ? "1" : ""; } }; };
  const mode = o.vt || "async";
  if (mode !== "absent") doc.startViewTransition = function (cb) {
    w.vt++;
    if (mode === "throws") throw new Error("not allowed here");
    if (mode !== "never") pending.push(cb);
    const p = function () { return mode === "reject" ? Promise.reject(new Error("skipped")) : Promise.resolve(); };
    return { ready: p(), finished: p(), updateCallbackDone: p() };
  };
  const win = {
    localStorage: {
      getItem() { if (o.blocked) throw new Error("blocked"); return stored; },
      setItem(k, v) { if (o.blocked) throw new Error("blocked"); stored = v; w.sets.push(v); },
    },
    addEventListener(t, f) { H.win[t] = f; },
  };
  if (o.matchMedia !== false) win.matchMedia = function (q) { return { media: q, matches: /no-preference/.test(q) ? calm.on : false }; };
  const sandbox = {
    window: win, document: doc, getComputedStyle: getComputedStyle,
    setTimeout(fn, ms) { const id = ++seq; timers.push({ id: id, at: now + (ms || 0), fn: fn }); return id; },
    clearTimeout(id) { const i = timers.findIndex(function (t) { return t.id === id; }); if (i >= 0) timers.splice(i, 1); },
  };
  if (o.matchMedia !== false) sandbox.matchMedia = win.matchMedia;
  const a = {
    w: w, calm: calm, metas: metas,
    boot() { vm.runInNewContext(source, sandbox); if (H.doc.DOMContentLoaded) H.doc.DOMContentLoaded(); w.loaded = w.applies; w.applies = 0; return a; },
    palette() { return attrs["data-palette"] === undefined ? null : attrs["data-palette"]; },
    cls() { return Array.from(classes); },
    change(v, name) { H.doc.change({ target: v === null ? null : { name: name || "theme", value: v } }); },
    flush(reverse) { const run = reverse ? pending.splice(0).reverse() : pending.splice(0); run.forEach(function (cb) { cb(); }); },
    advance(ms) {
      const end = now + ms;
      for (;;) { timers.sort(function (x, y) { return x.at - y.at; }); const t = timers[0]; if (!t || t.at > end) break; timers.shift(); now = t.at; t.fn(); }
      now = end;
    },
    external(v) { stored = v; },
    stored() { return stored; },
    storage(key) { H.win.storage({ key: key }); },
    handlers() { return { change: typeof H.doc.change, storage: typeof H.win.storage }; },
    left() { return timers.length; },
    waiting() { return pending.length; },
  };
  return a;
}
const settle = function () { return new Promise(function (r) { setImmediate(function () { setImmediate(r); }); }); };

const S = {
  load(id) {
    const a = world({ stored: id }).boot();
    a.advance(5000);
    return { palette: a.palette(), loaded: a.w.loaded, vt: a.w.vt, adds: a.w.adds, sets: a.w.sets, cls: a.cls(), left: a.left(), metas: a.metas.map(function (m) { return m.content; }) };
  },
  one(id) {
    const a = world().boot();
    a.change(id);
    const before = { palette: a.palette(), vt: a.w.vt, sets: a.w.sets.slice(), cls: a.cls(), applies: a.w.applies, waiting: a.waiting() };
    a.flush();
    const after = { palette: a.palette(), applies: a.w.applies, metas: a.metas.map(function (m) { return m.content; }) };
    a.advance(5000);
    return { before: before, after: after, adds: a.w.adds, vt: a.w.vt, left: a.left(), applies: a.w.applies };
  },
  quick(order) {
    const a = world().boot();
    a.change("mine"); a.change("default"); a.change("mine");
    const mid = { palette: a.palette(), vt: a.w.vt, applies: a.w.applies };
    a.flush(order === "reverse");
    a.advance(5000);
    return { mid: mid, palette: a.palette(), applies: a.w.applies, sets: a.w.sets, cls: a.cls(), vt: a.w.vt };
  },
  quickBack(order) {
    const a = world({ stored: "mine" }).boot();
    a.change("default"); a.change("mine");
    a.flush(order === "reverse");
    a.change("default"); a.flush();
    a.advance(5000);
    return { palette: a.palette(), applies: a.w.applies, sets: a.w.sets, cls: a.cls() };
  },
  slow() {
    const a = world().boot();
    a.change("mine"); a.flush();
    const first = a.palette();
    a.change("default"); a.flush();
    return { first: first, palette: a.palette(), applies: a.w.applies, sets: a.w.sets, vt: a.w.vt };
  },
  async reject() {
    const a = world({ vt: "reject" }).boot();
    a.change("mine"); a.flush(); a.change("default"); a.flush(); a.change("mine");
    await settle(); a.flush(); await settle();
    return { unhandled: unhandled, palette: a.palette(), vt: a.w.vt, cls: a.cls() };
  },
  throws() {
    const a = world({ vt: "throws" }).boot();
    a.change("mine");
    const at0 = { palette: a.palette(), cls: a.cls(), applies: a.w.applies, vt: a.w.vt };
    a.advance(399); const at399 = a.cls();
    a.advance(2); const at401 = a.cls();
    return { at0: at0, at399: at399, at401: at401, applies: a.w.applies, adds: a.w.adds, removes: a.w.removes, left: a.left() };
  },
  never() {
    const a = world({ vt: "never" }).boot();
    a.change("mine");
    const at0 = a.palette(); a.advance(999); const at999 = a.palette(); a.advance(2);
    return { at0: at0, at999: at999, at1001: a.palette(), applies: a.w.applies, cls: a.cls(), left: a.left() };
  },
  absent() {
    const a = world({ vt: "absent" }).boot();
    const atLoad = a.cls();
    a.change("mine");
    const at0 = { palette: a.palette(), cls: a.cls(), applies: a.w.applies };
    a.advance(300);
    a.change("default");
    const at300 = { palette: a.palette(), cls: a.cls(), applies: a.w.applies };
    a.advance(399); const at699 = a.cls();
    a.advance(2); const at701 = a.cls();
    return { atLoad: atLoad, at0: at0, at300: at300, at699: at699, at701: at701, adds: a.w.adds, removes: a.w.removes, left: a.left(), vt: a.w.vt, sets: a.w.sets };
  },
  card(id) {
    const a = world({ card: true }).boot();
    a.change(id);
    const at0 = { palette: a.palette(), cls: a.cls(), applies: a.w.applies, vt: a.w.vt, waiting: a.waiting() };
    a.advance(300);
    a.change("default");
    const at300 = { palette: a.palette(), cls: a.cls(), applies: a.w.applies, vt: a.w.vt };
    a.advance(399); const at699 = a.cls();
    a.advance(2); const at701 = a.cls();
    return { at0: at0, at300: at300, at699: at699, at701: at701, adds: a.w.adds, removes: a.w.removes, left: a.left(), vt: a.w.vt, sets: a.w.sets };
  },
  cardReduced() {
    const a = world({ card: true, calm: false }).boot();
    a.change("mine"); a.change("default");
    a.advance(5000);
    return { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, adds: a.w.adds, left: a.left() };
  },
  cardLoad() {
    const a = world({ card: true, stored: "mine" }).boot();
    a.advance(5000);
    return { palette: a.palette(), loaded: a.w.loaded, vt: a.w.vt, adds: a.w.adds, sets: a.w.sets, left: a.left() };
  },
  reduced() {
    const a = world({ calm: false }).boot();
    a.change("mine");
    const at0 = { palette: a.palette(), applies: a.w.applies };
    a.change("default");
    a.advance(5000);
    return { at0: at0, palette: a.palette(), applies: a.w.applies, vt: a.w.vt, adds: a.w.adds, left: a.left(), sets: a.w.sets };
  },
  flips() {
    const a = world().boot();
    a.change("mine"); a.flush();
    a.calm.on = false;
    a.change("default");
    const instant = { palette: a.palette(), vt: a.w.vt, waiting: a.waiting(), adds: a.w.adds };
    a.calm.on = true;
    a.change("mine");
    const eased = { palette: a.palette(), vt: a.w.vt, waiting: a.waiting() };
    a.flush();
    return { instant: instant, eased: eased, palette: a.palette(), applies: a.w.applies, sets: a.w.sets };
  },
  noMatchMedia() {
    const a = world({ matchMedia: false }).boot();
    a.change("mine");
    return { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, adds: a.w.adds, left: a.left() };
  },
  storage() {
    const a = world().boot();
    a.external("mine"); a.storage(KEY);
    const mine = { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, adds: a.w.adds, waiting: a.waiting(), left: a.left() };
    a.external(null); a.storage(null);
    const cleared = { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, adds: a.w.adds };
    a.external("mine"); a.storage("some-other-key");
    return { mine: mine, cleared: cleared, other: a.palette(), sets: a.w.sets };
  },
  pending(order) {
    const a = world({ vt: order === "never" ? "never" : "async" }).boot();
    a.change("mine");                                                  // a view transition waits for the browser's picture of the old page; "mine" is stored
    const asked = { palette: a.palette(), stored: a.stored(), waiting: a.waiting(), applies: a.w.applies };
    a.external("default"); a.storage(KEY);                             // meanwhile another tab chose the page's own look: that is what the storage says now
    const heard = { palette: a.palette(), stored: a.stored(), applies: a.w.applies };
    a.flush(); a.advance(5000);
    return { asked: asked, heard: heard, palette: a.palette(), stored: a.stored(), applies: a.w.applies, sets: a.w.sets, left: a.left(), waiting: a.waiting(), vt: a.w.vt };
  },
  pendingSame() {
    const a = world().boot();
    a.change("mine"); a.external("mine"); a.storage(KEY);
    a.flush(); a.advance(5000);
    return { palette: a.palette(), stored: a.stored(), sets: a.w.sets, left: a.left() };
  },
  blocked() {
    const a = world({ blocked: true }).boot();
    a.change("mine");
    a.flush();
    return { palette: a.palette(), vt: a.w.vt, sets: a.w.sets, applies: a.w.applies, cls: a.cls() };
  },
  junk() {
    const a = world().boot();
    a.change("junk"); a.change("__proto__"); a.change("constructor"); a.change(""); a.change(null); a.change("mine", "other"); a.change(undefined);
    a.flush(); a.advance(5000);
    return { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, sets: a.w.sets, adds: a.w.adds, waiting: a.waiting() };
  },
  locked() {
    const a = world().boot();
    return { handlers: a.handlers(), palette: a.palette(), loaded: a.w.loaded };
  },
  twoEvents() {
    const a = world().boot();
    a.change("mine"); a.change("mine");
    a.flush(); a.advance(5000);
    return { palette: a.palette(), applies: a.w.applies, vt: a.w.vt, sets: a.w.sets };
  },
};

Promise.resolve(S[process.argv[3]](process.argv[4])).then(function (r) { process.stdout.write(JSON.stringify(r)); });
"""


@pytest.fixture
def node(tmp_path):
    """run(scenario, config, arg) -> what the scenario saw, as data: the head script of `config`'s page, in Node, against the stubs of DRIVER."""
    (tmp_path / "driver.js").write_text(DRIVER, encoding="utf-8")

    def run(scenario: str, config=None, arg: str = ""):
        (tmp_path / "boot.js").write_text(prep(TWO if config is None else config).script, encoding="utf-8")
        done = subprocess.run([NODE, str(tmp_path / "driver.js"), str(tmp_path / "boot.js"), scenario, arg], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, done.stderr[-800:]
        return json.loads(done.stdout)
    return run


@needs_node
@pytest.mark.parametrize("name", list(WITH_PICKER))
def test_at_load_the_stored_choice_is_applied_at_once_with_no_transition_no_class_and_no_timer(node, name):
    got = node("load", WITH_PICKER[name], CHOICE[name])
    assert got.pop("metas") != ["#aaaaaa", "#bbbbbb"]                                                             # the browser bar has the theme's colours
    assert got == {"palette": CHOICE[name], "loaded": 1, "vt": 0, "adds": 0, "sets": [], "cls": [], "left": 0}


@needs_node
@pytest.mark.parametrize("name", list(WITH_PICKER))
def test_a_change_the_person_makes_starts_one_view_transition_and_the_new_look_is_applied_once_inside_it(node, name):
    got = node("one", WITH_PICKER[name], CHOICE[name])
    assert got["before"] == {"palette": None, "vt": 1, "sets": [CHOICE[name]], "cls": [], "applies": 0, "waiting": 1}   # not yet: the browser takes its picture of the old page first. Stored now.
    assert got["after"].pop("metas") != ["#aaaaaa", "#bbbbbb"] and got["after"] == {"palette": CHOICE[name], "applies": 1}   # in the callback: the page and the browser bar change together
    assert got["adds"] == 0 and got["vt"] == 1 and got["left"] == 0 and got["applies"] == 1                          # no class; the 1 s safety net found nothing to do, and nothing is left running


@needs_node
@pytest.mark.parametrize("order", ["", "reverse"])
def test_three_quick_changes_end_in_the_last_one_applied_once_whatever_order_the_browser_calls_back_in(node, order):
    got = node("quick", arg=order)
    assert got["mid"] == {"palette": None, "vt": 3, "applies": 0}
    assert got["palette"] == "mine" and got["applies"] == 1 and got["sets"] == ["mine", "default", "mine"] and got["cls"] == [] and got["vt"] == 3
    got = node("quickBack", arg=order)                                                                                # a change back to where the page was: the last choice still wins
    assert got["palette"] is None and got["sets"] == ["default", "mine", "default"] and got["cls"] == [] and got["applies"] == 2


@needs_node
def test_two_changes_with_the_first_one_finished_apply_twice_one_each(node):
    got = node("slow")
    assert got == {"first": "mine", "palette": None, "applies": 2, "sets": ["mine", "default"], "vt": 2}


@needs_node
def test_two_change_events_for_the_same_theme_still_end_in_it(node):
    got = node("twoEvents")
    assert got["palette"] == "mine" and got["applies"] == 1 and got["vt"] == 2 and got["sets"] == ["mine", "mine"]


@needs_node
def test_a_transition_whose_promises_all_reject_is_not_an_unhandled_error_and_the_page_ends_in_the_last_choice(node):
    got = node("reject")
    assert got == {"unhandled": 0, "palette": "mine", "vt": 3, "cls": []}


@needs_node
def test_a_view_transition_that_throws_falls_back_to_the_class_for_400_ms_and_applies_once(node):
    got = node("throws")
    assert got["at0"] == {"palette": "mine", "cls": ["look-fade"], "applies": 1, "vt": 1}                              # applied in the same turn as the class: they ease together
    assert got["at399"] == ["look-fade"] and got["at401"] == []
    assert got["applies"] == 1 and got["adds"] == 1 and got["removes"] == 1 and got["left"] == 0                       # the class never stays and nothing is left running


@needs_node
def test_a_browser_that_never_calls_the_callback_back_still_gets_the_new_look_after_a_second(node):
    got = node("never")
    assert got == {"at0": None, "at999": None, "at1001": "mine", "applies": 1, "cls": [], "left": 0}


@needs_node
def test_without_the_api_a_change_adds_the_class_for_400_ms_from_the_last_change_and_never_at_load(node):
    got = node("absent")
    assert got["atLoad"] == [] and got["at0"] == {"palette": "mine", "cls": ["look-fade"], "applies": 1}
    assert got["at300"] == {"palette": None, "cls": ["look-fade"], "applies": 2}                                       # a second change: the class stays and its 400 ms start again
    assert got["at699"] == ["look-fade"] and got["at701"] == []                                                         # 300 + 400
    assert got["adds"] == 2 and got["removes"] == 1 and got["left"] == 0 and got["vt"] == 0 and got["sets"] == ["mine", "default"]


@needs_node
@pytest.mark.parametrize("name", list(WITH_PICKER))
def test_a_page_with_a_picture_card_never_asks_the_browser_for_a_view_transition_and_eases_the_colours_with_the_class(node, name):
    """The cat and the card differ in height: the cross-fade would draw everything below them twice, so the page has the class and no transition, with the API there."""
    pick = CHOICE[name]
    got = node("card", WITH_PICKER[name], pick)
    assert got["at0"] == {"palette": pick, "cls": ["look-fade"], "applies": 1, "vt": 0, "waiting": 0}                 # applied in the same turn as the class, nothing waits for the browser
    assert got["at300"] == {"palette": None, "cls": ["look-fade"], "applies": 2, "vt": 0}                                # a second change: the class stays, its 400 ms start again
    assert got["at699"] == ["look-fade"] and got["at701"] == []
    assert got["adds"] == 2 and got["removes"] == 1 and got["left"] == 0 and got["vt"] == 0 and got["sets"] == [pick, "default"]


@needs_node
def test_a_page_with_a_picture_card_still_changes_at_once_with_reduced_motion_and_at_load(node):
    assert node("cardReduced") == {"palette": None, "applies": 2, "vt": 0, "adds": 0, "left": 0}
    got = node("cardLoad")
    assert got == {"palette": "mine", "loaded": 1, "vt": 0, "adds": 0, "sets": [], "left": 0}                           # at load: no class, no timer


@needs_node
def test_with_reduced_motion_a_change_is_at_once_with_no_class_no_transition_and_no_timer(node):
    got = node("reduced")
    assert got == {"at0": {"palette": "mine", "applies": 1}, "palette": None, "applies": 2, "vt": 0, "adds": 0, "left": 0, "sets": ["mine", "default"]}


@needs_node
def test_the_setting_is_read_at_the_moment_of_each_change_so_changing_it_while_the_page_is_open_counts(node):
    got = node("flips")
    assert got["instant"] == {"palette": None, "vt": 1, "waiting": 0, "adds": 0}                                        # reduced motion turned on: at once, no second call
    assert got["eased"] == {"palette": None, "vt": 2, "waiting": 1}                                                      # turned off again: a transition (the page is still the old one until it calls back)
    assert got["palette"] == "mine" and got["applies"] == 3 and got["sets"] == ["mine", "default", "mine"]


@needs_node
def test_a_browser_without_matchmedia_changes_at_once(node):
    assert node("noMatchMedia") == {"palette": "mine", "applies": 1, "vt": 0, "adds": 0, "left": 0}


@needs_node
def test_a_change_from_another_tab_is_at_once_with_no_class_and_no_transition(node):
    got = node("storage")
    assert got["mine"] == {"palette": "mine", "applies": 1, "vt": 0, "adds": 0, "waiting": 0, "left": 0}
    assert got["cleared"] == {"palette": None, "applies": 2, "vt": 0, "adds": 0} and got["other"] is None and got["sets"] == []           # a key of another page is not ours


@needs_node
@pytest.mark.parametrize("order", ["", "never"])
def test_a_change_from_another_tab_that_arrives_while_a_transition_waits_stands_and_the_page_ends_where_the_storage_is(node, order):
    """The person tapped (the choice is stored, the browser has not called back yet) and the other tab's choice arrives: it is applied at once, and the transition that
    was waiting does not put the local choice over it: the page, the switch and the stored value agree. Also when the browser never calls back (the 1 s safety net)."""
    got = node("pending", arg=order)
    assert got["asked"] == {"palette": None, "stored": "mine", "waiting": 0 if order else 1, "applies": 0}
    assert got["heard"] == {"palette": None, "stored": "default", "applies": 1}                                         # at once, not eased
    assert got["palette"] is None and got["stored"] == "default" and got["applies"] == 1                              # the waiting transition applied nothing more
    assert got["sets"] == ["mine"] and got["left"] == 0 and got["waiting"] == 0 and got["vt"] == 1


@needs_node
def test_a_change_from_another_tab_that_chose_the_same_look_as_the_waiting_transition_ends_in_it(node):
    got = node("pendingSame")
    assert got == {"palette": "mine", "stored": "mine", "sets": ["mine"], "left": 0}


@needs_node
def test_blocked_storage_still_changes_the_look_for_the_visit(node):
    got = node("blocked")
    assert got == {"palette": "mine", "vt": 1, "sets": [], "applies": 1, "cls": []}


@needs_node
def test_a_change_event_that_is_not_one_of_the_offered_themes_is_ignored_by_the_new_code_as_by_the_old(node):
    got = node("junk")
    assert got == {"palette": None, "applies": 0, "vt": 0, "sets": [], "adds": 0, "waiting": 0}


@needs_node
@pytest.mark.parametrize("lang", ["en", "zh"])
def test_a_page_with_no_picker_registers_no_change_handler_at_all(node, lang):
    for config in ({"picker": False, "default": "mine", "custom": [MINE]}, {"picker": False, "default": "honey"}):
        got = node("locked", config)
        assert got["handlers"] == {"change": "undefined", "storage": "undefined"} and got["palette"] in ("mine", "honey") and got["loaded"] == 1
