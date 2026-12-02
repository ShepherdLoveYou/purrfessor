"""Small coloured text keeps 4.5:1 in light and dark mode (WCAG AA); the tick box border 3:1.
The page CSS mixes every Tabler colour toward black (white in dark mode); this recomputes the contrast of every colour
from the two numbers in the template, so nobody can lower the mix by accident. 浅色和深色模式下，小号彩色文字都在 4.5:1 以上。"""
from __future__ import annotations

import re
from datetime import timedelta

import pytest
from browser import needs_cdn, needs_chrome, run_page
from conftest import FakeCanvas, item, pt
from test_dark_mode import FAKE_SCHEME

from purrfessor.render import COLORS, HEX, TEMPLATE

# Tabler's palette as sRGB (its oklch values, read back in Chrome) and the card colour of each theme: measured on 1.6.1 and
# again on 1.7.5 (the same values). A Tabler upgrade may change these: measure them again (getComputedStyle + a canvas read)
# and update here. Tabler 的调色板（oklch 转成 sRGB）和两种主题下卡片的颜色：1.6.1 和 1.7.5 上测过，数值相同；升级 Tabler 之后要重新测。
PALETTE = {"red": "#d73938", "orange": "#f76707", "yellow": "#f59f00", "lime": "#74b816", "green": "#2eb345", "teal": "#0da679",
           "cyan": "#17a2b8", "azure": "#4299e1", "blue": "#066fd1", "indigo": "#4262ea", "purple": "#af3ec8",
           "pink": "#d7336d", "secondary": {"light": "#727372", "dark": "#a3a2a2"}}
CARD = {"light": "#fefeff", "dark": "#262626"}
WASH = 0.10        # a "-lt" badge is the colour at 10% over the card
ALERT_WASH = 0.08  # .alert-warning: the colour at 16%, mixed half way back into the card by Tabler
CSS = TEMPLATE.read_text(encoding="utf-8")


def rgb(h: str) -> list[float]:
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(c) -> float:
    s = [v / 255 / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4 for v in c]
    return .2126 * s[0] + .7152 * s[1] + .0722 * s[2]


def contrast(a, b) -> float:
    x, y = luminance(a), luminance(b)
    return (max(x, y) + .05) / (min(x, y) + .05)


def mix(a, b, share: float) -> list[float]:
    """color-mix(in srgb, a share, b)"""
    return [x * share + y * (1 - share) for x, y in zip(a, b)]


def tokens(scheme: str) -> tuple[str, float]:
    """(ink, share of the colour) as the template sets them; the dark block overrides the light one."""
    block = re.search(r':root\s*\{([^}]*)\}', CSS).group(1)
    if scheme == "dark":
        block += re.search(r':root\[data-bs-theme="dark"\]\s*\{([^}]*)\}', CSS).group(1)
    ink = re.findall(r"--tone-ink:\s*(#[0-9a-f]{3,6})", block)[-1]
    mix_ = re.findall(r"--tone-mix:\s*(\d+)%", block)[-1]
    return (ink + ink[1:] if len(ink) == 4 else ink), int(mix_) / 100


def base(name: str, scheme: str) -> str:
    c = PALETTE[name]
    return c[scheme] if isinstance(c, dict) else c


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("name", [*COLORS, "secondary"])
def test_badge_text_reaches_4_5(name, scheme):
    """Every course colour (and the grey of "later") on its own pale wash."""
    ink, share = tokens(scheme)
    colour, card = rgb(base(name, scheme)), rgb(CARD[scheme])
    text, wash = mix(colour, rgb(ink), share), mix(colour, card, WASH)
    assert contrast(text, wash) >= 4.5, (name, scheme, contrast(text, wash))


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("name", COLORS)
def test_next_class_number_reaches_4_5(name, scheme):
    """The big "starts in …" number keeps its course hue (the calendar's hex colour) mixed toward the ink; it sits on the card."""
    ink, share = tokens(scheme)
    assert "#next-class .next-big { color: color-mix(in srgb, var(--c, var(--tblr-body-color)) var(--tone-mix), var(--tone-ink))" in CSS
    assert contrast(mix(rgb(HEX[name]), rgb(ink), share), rgb(CARD[scheme])) >= 4.5


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("name", ["red", "orange"])
def test_urgent_countdown_reaches_4_5(name, scheme):
    """The big red / orange "N hours left" is the only large text; it mixes less ink (--tone-mix-hot) to stay vivid."""
    ink, _ = tokens(scheme)
    hot = int(re.search(r"--tone-mix-hot:\s*(\d+)%", CSS).group(1)) / 100
    assert "color-mix(in srgb, var(--tone) var(--tone-mix-hot), var(--tone-ink))" in CSS
    assert contrast(mix(rgb(base(name, scheme)), rgb(ink), hot), rgb(CARD[scheme])) >= 4.5


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_deadline_alert_reaches_4_5(scheme):
    """The yellow box that shows a deadline found in an announcement (it was 2.0:1 in light mode)."""
    ink, share = tokens(scheme)
    colour, card = rgb(base("yellow", scheme)), rgb(CARD[scheme])
    assert contrast(mix(colour, rgb(ink), share), mix(colour, card, ALERT_WASH)) >= 4.5


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_tick_box_border_reaches_3(scheme):
    assert re.search(r"\.tick \{[^}]*border: 2px solid var\(--tick-line\)", CSS)
    assert "--tick-line: var(--tblr-secondary)" in CSS
    assert contrast(rgb(base("secondary", scheme)), rgb(CARD[scheme])) >= 3


def test_every_badge_colour_has_a_tone_rule():
    """A colour without its `--tone` line would silently keep Tabler's low-contrast text."""
    for name in [*COLORS, "secondary"]:
        assert f".badge.bg-{name}-lt" in CSS, name


def test_finished_items_are_faded_with_colour_not_opacity():
    """opacity .5 on a title was 2.6:1; the done title uses the secondary text colour (and keeps its strike-through). An ended class
    (opacity .78: 3.1:1 for its times and room in light mode) and a ticked task's countdown (opacity .7: 3.4:1) were faded too: no rule
    for a finished row makes anything translucent but the dot of a class, which is a picture and not text."""
    done = re.search(r"\.task\.done \.title, \.task\.checked \.title \{([^}]*)\}", CSS).group(1)
    assert "opacity" not in done and "var(--tblr-secondary-color)" in done and "line-through" in done
    faded = [sel.strip() for sel, body in re.findall(r"\n  ([^\n{}]*(?:\.cls\.past|\.task\.checked|\.task\.done)[^\n{}]*)\{([^}]*)\}", CSS) if "opacity" in body]
    assert faded == [".cls.past .status-dot"], faded
    assert re.search(r"\.task\.checked \.badge\.cd \{ --tone: var\(--tblr-secondary\); background-color: var\(--tblr-secondary-lt\) !important; \}", CSS)
    assert re.search(r"\.cls\.past \.time-col \.fw-bold, \.cls\.past \.col\.min-w-0 > \.fw-medium \{ color: var\(--tblr-secondary-color\); \}", CSS)


# Every text of a finished row against what is behind it, as Chrome draws it: the colour of the text (any CSS colour, read through a
# canvas), the opacity of it and of every ancestor, and the backgrounds behind it, over the page's own.
MEASURE = r"""(function () {
  var cx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  function rgba(css) { cx.canvas.width = cx.canvas.height = 1; cx.globalCompositeOperation = 'copy'; cx.fillStyle = '#000'; cx.fillStyle = css;
    cx.fillRect(0, 0, 1, 1); var d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; }
  function over(top, a, bot) { return top.map(function (v, i) { return v * a + bot[i] * (1 - a); }); }
  function lum(c) { var s = c.map(function (v) { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * s[0] + .7152 * s[1] + .0722 * s[2]; }
  function ratio(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); }
  var page = rgba(getComputedStyle(document.body).backgroundColor).slice(0, 3), out = [];
  function measure(el) {
    var chain = []; for (var e = el; e; e = e.parentElement) chain.unshift(e);
    var bg = page.slice(), below = page.slice(), O = 1, faded = false;
    chain.forEach(function (n) { var cs = getComputedStyle(n), o = parseFloat(cs.opacity), b = rgba(cs.backgroundColor); O *= o; faded = faded || o < 1;
      if (b[3] > 0) { bg = over(b.slice(0, 3), b[3], bg); if (!faded) below = over(b.slice(0, 3), b[3], below); } });
    var t = rgba(getComputedStyle(el).color), fg = over(t.slice(0, 3), t[3], bg);
    return ratio(faded ? over(fg, O, below) : fg, faded ? over(bg, O, below) : bg);
  }
  [].forEach.call(document.querySelectorAll('.cls.past, .task.checked'), function (row) {
    var w = document.createTreeWalker(row, NodeFilter.SHOW_TEXT), seen = [];
    for (var n; (n = w.nextNode()); ) { var el = n.parentElement;
      if (n.textContent.trim() && seen.indexOf(el) < 0) { seen.push(el); out.push({ row: row.classList.contains('cls') ? 'class' : 'task', text: n.textContent.trim().slice(0, 20), ratio: +measure(el).toFixed(2) }); } }
  });
  return { rows: document.querySelectorAll('.cls.past, .task.checked').length, theme: document.documentElement.dataset.bsTheme, texts: out };
})()"""
TICK_TWO = "[].slice.call(document.querySelectorAll('.tick'), 0, 2).forEach(function (b) { b.click(); });"


@needs_chrome
@needs_cdn
@pytest.mark.parametrize("lang", ["zh", "en"])
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_every_text_of_an_ended_class_and_of_a_ticked_task_reaches_4_5_in_the_real_page(build, tmp_path, scheme, lang):
    """Measured in Chrome with Tabler's real CSS, as the page draws it, in both colour schemes: the times and the room of a class that has
    ended (3.1:1 in light mode, 4.2:1 in dark before) and the countdown of a ticked task (3.4 and 4.1:1) are no longer under 4.5:1.
    The tests above compute the badge colours; this one reads what is on the screen."""
    now = pt("2026-10-09 12:00")                  # Friday: the 10:00-10:50 lecture of TEST 101 has ended
    page = build(now, FakeCanvas(planner=[item(1, 1001, "Essay", now + timedelta(hours=20)), item(2, 1001, "Old lab", now - timedelta(days=2), missing=True),
                                          item(3, 1002, "Quiz", now + timedelta(days=2))]), lang=lang)
    init = FAKE_SCHEME.replace("__dark = false", f"__dark = {str(scheme == 'dark').lower()}")
    got = run_page(page, tmp_path, now, MEASURE, steps=[(1200, TICK_TWO)], size=(390, 900), cdn=True, init=init)
    assert got["theme"] == scheme and got["rows"] >= 3 and len(got["texts"]) >= 12, got       # the scan found the ended class and the two ticked tasks
    assert {t["row"] for t in got["texts"]} == {"class", "task"}
    low = [t for t in got["texts"] if t["ratio"] < 4.5]
    assert not low, low
def test_the_active_nav_pill_and_the_grey_nav_links_are_mixed_too():
    """The active pill was 3.2:1 in dark mode (Tabler's blue on its own wash); the others use the secondary text colour."""
    assert ".nav-sticky .nav-link.active { --tone: var(--tblr-blue); color: color-mix(in srgb, var(--tone) var(--tone-mix), var(--tone-ink)); }" in CSS
    assert ".nav-sticky .nav-link { color: var(--tblr-secondary-color); }" in CSS


def test_the_briefs_numbers_and_icons_use_the_blue_mixed_with_ink():
    """The AI brief's step numbers were Tabler's blue on its own pale wash (about 2.8:1 in dark mode): the same mix as the
    blue badge, which test_badge_text_reaches_4_5 covers."""
    assert "--primary-ink: color-mix(in srgb, var(--tblr-blue) var(--tone-mix), var(--tone-ink))" in CSS
    for rule in (".brief-num", ".brief-step .ti", ".brief-section .ti"):
        assert re.search(re.escape(rule) + r" \{[^}]*color: var\(--primary-ink\)", CSS), rule
