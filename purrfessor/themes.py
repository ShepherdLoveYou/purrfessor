"""Themes: the page can wear another set of colours, chosen on the page and remembered on the device.
页面可以换一套主题：在页面上选，选择记在这台设备上。

A theme is an id, a name in Chinese and English, and for the light and the dark mode four colours: `page`, `card`, `text`, `accent`.
The built-in ones are in themes.toml (same shape as a theme in the personal config); your own go in the config's `[theme]` table
(`[[theme.custom]]`), so nothing inside this package is ever edited by the person who runs a copy. Everything else the page needs
(the grey of secondary text, the borders, the fill of the accent, the text on it, how much the labels are darkened) is DERIVED here
from those four, and checked: a theme whose text is hard to read on its card is dropped with a page alert, never drawn. The id
`default` is today's look: no attribute, no CSS.
主题 = id + 中英文名字 + 浅色、深色模式各四种颜色：page（页面底色）、card（卡片）、text（文字）、accent（强调色）。内置的写在 themes.toml 里，
和个人配置里的 `[theme]`（`[[theme.custom]]`）同一种写法，所以用这个项目的人不用改包里的任何文件。其余的颜色（次要文字的灰、边框、强调色的填充、
填充上的字、标签要压暗多少）都由这里根据四个颜色算出来并检查：文字在卡片上看不清的主题会被丢掉并在页面上提示，绝不会画出来。
id `default` 就是现在的样子：没有属性，没有 CSS。

The word in the page is "palette" (`data-palette` on <html>), never `data-theme` or a class `theme-*`: Tabler turns dark on those.
Every colour from the config is re-validated before it reaches CSS or the script; ids and colours are the only config values there.
页面里用 "palette"（<html> 上的 data-palette），不能用 data-theme 或 theme-* 这样的 class：Tabler 看见它们会变深色。配置里的颜色进 CSS 或脚本之前
都会再验证一次；进 CSS 和脚本的配置内容只有 id 和颜色。
"""
from __future__ import annotations

import difflib
import html
import json
import math
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from . import pictures
from .changelog import CJK
from .i18n import T

FILE = Path(__file__).resolve().parent / "themes.toml"
KEY = "purrfessor-theme"                  # the localStorage key of the choice
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,23}")
COLOUR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", re.ASCII)
SOLID = re.compile(r"#[0-9a-f]{6}")
SLOTS = ("page", "card", "text", "accent")
MODES = ("light", "dark")
MAX_CUSTOM = 8
STYLES = ("auto", "switch", "swatches")    # [theme] picker_style
NAME_MAX = 24
LOGO_BOX = 52                              # the header's logo is 52 x 52

# What Tabler draws when a mode has no colour of its own (a theme that sets only the light mode keeps Tabler's dark one; one that sets
# some of the four gets these for the rest). They are Tabler 1.7.5's oklch values as sRGB (the light card is white, the light text its
# gray-700); tests/test_theme_page.py reads what Chrome computes and compares, so an upgrade that moves one shows up there.
TABLER = {"light": {"page": "#fafafa", "card": "#ffffff", "text": "#404040", "accent": "#066fd1"},
          "dark": {"page": "#171717", "card": "#262626", "text": "#e5e5e5", "accent": "#066fd1"}}
INK = {"light": "#000000", "dark": "#ffffff"}          # the page's --tone-ink: the labels are mixed toward it
# Copies of the page's own tables, so that the audit runs where the theme is read (render.py imports this module, and so cannot be
# imported here); tests/test_themes.py compares them with tests/test_contrast.py's PALETTE and render.HEX.
TONES = {"red": "#d73938", "orange": "#f76707", "yellow": "#f59f00", "lime": "#74b816", "green": "#2eb345", "teal": "#0da679",
         "cyan": "#17a2b8", "azure": "#4299e1", "blue": "#066fd1", "indigo": "#4262ea", "purple": "#af3ec8", "pink": "#d7336d"}
COURSE_HEX = {"blue": "#066fd1", "pink": "#d6336c", "teal": "#0ca678", "orange": "#f76707", "purple": "#ae3ec9",
              "green": "#2fb344", "indigo": "#4263eb", "red": "#d63939", "cyan": "#17a2b8", "yellow": "#f59f00",
              "lime": "#74b816", "azure": "#4299e1", "secondary": "#667382"}
PLAIN_TEXT = ("red", "green")                          # .text-danger and .text-success sit on the card itself, not on a wash
WASH, ALERT_WASH, ACCENT_WASH, TERTIARY_WASH = .10, .08, .12, .04
FG_CHOICES = ("#fafafa", "#111111")
# the thresholds (WCAG 2): body text 4.5:1, a coloured piece of the interface 3:1; the derived greys and accent text are a little
# above 4.5 so that the sRGB model here and Chrome's own mixing never disagree about a pass
TEXT, UI, MUTED, ACCENT_TEXT = 4.5, 3.0, 4.8, 4.6
TONE_LADDER = (60, 55, 50, 45, 40)                     # a LOWER share of the colour = MORE ink = darker text
HOT_LADDER = (75, 70, 65, 60, 55, 50, 45, 40)
DEFAULT_TONE, DEFAULT_HOT = 60, 75
LIGHT_MIN = {"card": .60, "page": .50}                 # luminance a light mode needs; a dark mode needs both at 0.12 or less
DARK_MAX = .12


# ---------------------------------------------------------------- colour

def hex6(v) -> str | None:
    """'#abc', '#AABBCC', ' #abc ' → '#aabbcc'; anything else (a name, rgb(), an alpha form, '#fff;}', '#fff\\n', a number) → None."""
    if not isinstance(v, str):
        return None
    s = v.strip(" \t")
    if not COLOUR.fullmatch(s):
        return None
    s = s.lower()
    return "#" + "".join(c * 2 for c in s[1:]) if len(s) == 4 else s


def rgb(h: str) -> list[int]:
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def hx(c) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v + .5))) for v in c)


def luminance(h: str) -> float:
    s = [v / 255 / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4 for v in rgb(h)]
    return .2126 * s[0] + .7152 * s[1] + .0722 * s[2]


def contrast(a: str, b: str) -> float:
    x, y = luminance(a), luminance(b)
    return (max(x, y) + .05) / (min(x, y) + .05)


def mix(a: str, b: str, share: float) -> str:
    """color-mix(in srgb, a share, b), rounded to a colour (every mixed colour is rounded before it is used again)."""
    return hx([x * share + y * (1 - share) for x, y in zip(rgb(a), rgb(b))])


# ---------------------------------------------------------------- the audit and the fitter

class Drop(Exception):
    """A mode that cannot be made readable: the whole theme is dropped. `code` is polarity | text | accent | labels | final; for `final`
    `row` is the audit row that failed (the message names the real pair)."""

    def __init__(self, code: str, ratio: float = 0.0, row: str = ""):
        super().__init__(code)
        self.code, self.ratio, self.row = code, ratio, row


@dataclass(frozen=True)
class Fit:
    """One mode of a theme after the build has derived the rest: what is written to the page."""
    page: str
    card: str
    text: str
    accent: str            # what the person wrote
    fill: str              # the accent as a coloured piece (bars, ticked box, buttons)
    fg: str                # text on the fill
    muted: str             # secondary text, the tick box's border
    link: str              # the accent as text (links, the active pill, numbers)
    k: int = DEFAULT_TONE  # share of a label's colour kept (the rest is ink)
    hot: int = DEFAULT_HOT

    @property
    def tertiary(self) -> str:
        return mix(self.text, self.card, TERTIARY_WASH)

    @property
    def border(self) -> str:
        return mix(self.text, self.card, .14)

    @property
    def adjusted(self) -> bool:
        return self.fill != self.accent or self.k != DEFAULT_TONE or self.hot != DEFAULT_HOT


def best_fg(fill: str) -> str:
    return max(FG_CHOICES, key=lambda c: contrast(c, fill))


def hover(fill: str) -> str:
    return mix(fill, "#000000", .85)


def ring(mode: str, fill: str) -> str:
    return fill if mode == "light" else mix(fill, "#ffffff", .55)


def polarity_ok(mode: str, page: str, card: str) -> bool:
    if mode == "light":
        return luminance(card) >= LIGHT_MIN["card"] and luminance(page) >= LIGHT_MIN["page"]
    return luminance(card) <= DARK_MAX and luminance(page) <= DARK_MAX


def tone_pairs(mode: str, page: str, card: str, muted: str, k: int, hot: int) -> list[tuple[str, str, str]]:
    """Every small coloured text the page draws, as (name, text colour, what is behind it); all need 4.5:1."""
    ink, out = INK[mode], []
    for name, c in TONES.items():
        text = mix(c, ink, k / 100)
        out.append((f"badge {name}", text, mix(c, card, WASH)))
        if name in PLAIN_TEXT:
            out.append((f"text {name}", text, card))
    out.append(("badge secondary", mix(muted, ink, k / 100), mix(muted, card, WASH)))
    for name, c in COURSE_HEX.items():
        out.append((f"next class {name}", mix(c, ink, k / 100), card))
    for name in ("red", "orange"):
        out.append((f"countdown {name}", mix(TONES[name], ink, hot / 100), card))
    y = TONES["yellow"]
    out.append(("deadline alert", mix(y, ink, k / 100), mix(y, card, ALERT_WASH)))
    out.append(("old-data line", mix(y, ink, k / 100), page))
    return out


def audit(mode: str, f: Fit) -> list[tuple[str, float, float]]:
    """Every pair of the page that a theme's colours decide, as (name, ratio, needed). Text is 4.5:1, a piece of the interface 3:1.
    The single list for the build, for the tests and for the fitter's last look."""
    wash, hov = mix(f.fill, f.card, ACCENT_WASH), hover(f.fill)
    rows = [("text on page", contrast(f.text, f.page), TEXT), ("text on card", contrast(f.text, f.card), TEXT),
            ("text on accent wash", contrast(f.text, wash), TEXT),
            ("grey on page", contrast(f.muted, f.page), TEXT), ("grey on card", contrast(f.muted, f.card), TEXT),
            ("grey on accent wash", contrast(f.muted, wash), TEXT), ("grey on tertiary", contrast(f.muted, f.tertiary), TEXT),
            ("tick box on card", contrast(f.muted, f.card), UI),
            ("fill on page", contrast(f.fill, f.page), UI), ("fill on card", contrast(f.fill, f.card), UI),
            ("focus ring on card", contrast(ring(mode, f.fill), f.card), UI),
            ("accent text on page", contrast(f.link, f.page), TEXT), ("accent text on card", contrast(f.link, f.card), TEXT),
            ("accent text on wash", contrast(f.link, wash), TEXT),
            ("text on fill", contrast(f.fg, f.fill), TEXT), ("text on hover fill", contrast(f.fg, hov), TEXT),
            # the check mark of a ticked box is drawn in the text colour of the fill (ROUTING below): the pair is a piece of the interface (3:1);
            # weaker than "text on fill" on purpose, named so that a change of the routing has a row to fail on
            ("check mark on fill", contrast(f.fg, f.fill), UI),
            # the switch of two themes sits on the page, and a card could hold it as well: its track is edged in the grey of the tick box (3:1 on both)
            # and filled with the card colour, its knob is the focus ring's colour (3:1 on that fill, in both positions: the knob is one colour), the
            # chosen name is the text colour and the other one the grey (4.5:1 on the page), and its focus ring is drawn on the page
            ("switch track on page", contrast(f.muted, f.page), UI), ("switch track on card", contrast(f.muted, f.card), UI),
            ("switch knob on track", contrast(ring(mode, f.fill), f.card), UI),
            ("switch chosen name on page", contrast(f.text, f.page), TEXT), ("switch other name on page", contrast(f.muted, f.page), TEXT),
            ("switch focus ring on page", contrast(ring(mode, f.fill), f.page), UI)]
    rows += [(name, contrast(a, b), TEXT) for name, a, b in tone_pairs(mode, f.page, f.card, f.muted, f.k, f.hot)]
    return rows


def failures(mode: str, f: Fit) -> list[tuple[str, float, float]]:
    return [r for r in audit(mode, f) if r[1] < r[2]]


def fit(mode: str, slots: dict) -> Fit:
    """The four colours of one mode → everything the page needs, or Drop. The person's page, card and text are never changed (they
    are what the theme is); the accent is darkened (lightened in dark mode) until it works as a piece of the interface, and
    again until it works as text; the rest is derived. The numbers are those of tests/test_contrast.py."""
    page, card, text, accent = (slots[k] for k in SLOTS)
    ink = INK[mode]
    if not polarity_ok(mode, page, card):
        raise Drop("polarity")
    ratio = min(contrast(text, page), contrast(text, card))
    if ratio < TEXT:
        raise Drop("text", ratio)
    fill = fg = None
    for step in range(0, 101, 5):                        # the accent as a coloured piece
        c = mix(ink, accent, step / 100)
        if contrast(c, page) >= UI and contrast(c, card) >= UI:
            best = best_fg(c)
            if contrast(best, c) >= TEXT and contrast(best, hover(c)) >= TEXT:
                fill, fg = c, best
                break
    if fill is None:
        raise Drop("accent")
    wash = mix(fill, card, ACCENT_WASH)
    muted = text                                          # the smallest share of the text colour that is still grey enough
    for share in range(60, 101):
        c = mix(text, card, share / 100)
        if (contrast(c, page) >= MUTED and contrast(c, card) >= MUTED and contrast(c, wash) >= TEXT
                and contrast(c, mix(text, card, TERTIARY_WASH)) >= TEXT):
            muted = c
            break
    link = None                                           # the accent as text
    for step in range(0, 101, 5):
        c = mix(ink, fill, step / 100)
        if min(contrast(c, page), contrast(c, card), contrast(c, wash)) >= ACCENT_TEXT:
            link = c
            break
    if link is None:
        raise Drop("accent")
    for k in TONE_LADDER:
        for hot in HOT_LADDER:
            if hot > DEFAULT_HOT or hot < k:
                continue
            if all(contrast(a, b) >= TEXT for _, a, b in tone_pairs(mode, page, card, muted, k, hot)):
                done = Fit(page, card, text, accent, fill, fg, muted, link, k, hot)
                bad = failures(mode, done)
                if bad:
                    raise Drop("final", bad[0][1], bad[0][0])
                return done
    raise Drop("labels")


# ---------------------------------------------------------------- text of the config

def sane(key) -> str:
    """A key name that is safe to print in a build log: letters, digits, '_' and '-', at most 24 of them; any other character is '?'."""
    return re.sub(r"[^A-Za-z0-9_-]", "?", str(key))[:24]


def cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def pick(value, lang: str) -> str:
    """The text of a setting that may be a plain string or {zh = "…", en = "…"}, for one page language; "" = nothing usable.
    A plain string serves both languages unless it has Chinese in it (then the Chinese page only). A table gives its own language; the
    Chinese page falls back on the English text. The English page never takes a text with Chinese in it, in any form."""
    if isinstance(value, str):
        text = value.strip()
        return text if text and (lang == "zh" or not CJK.search(text)) else ""
    if isinstance(value, dict):
        for key in ((lang,) if lang == "en" else ("zh", "en")):
            text = value.get(key)
            text = text.strip() if isinstance(text, str) else ""
            if text and (lang == "zh" or not CJK.search(text)):
                return text
    return ""


# ---------------------------------------------------------------- reading the themes

@dataclass
class Theme:
    id: str
    builtin: bool
    name: object                     # a string, {zh, en}, or None (a built-in's name comes from i18n.py)
    slots: dict                      # mode → the colours written for it (own and inherited), before the rest is filled in
    fits: dict                       # mode → Fit (a mode without a colour of its own is not here: Tabler's own look shows)
    logo_ref: object = None
    logo: pictures.Picture | None = None
    n: int = 0                       # its place among the [[theme.custom]] blocks of the config (0 = a built-in one): what an alert says

    def label(self, t: T) -> str:
        text = t(f"theme_{self.id}") if self.builtin else pick(self.name, t.lang)
        return cut(text or self.id, NAME_MAX)


def read_blocks(path: Path = FILE) -> list:
    with open(path, "rb") as f:
        return tomllib.load(f).get("theme", [])


@dataclass
class Notes:
    """The page alerts of one run: already translated, and only ever a position, a fixed phrase, a number or a sanitised key."""
    t: T
    lines: list = field(default_factory=list)
    shape: bool = False
    shape_key: str = "warn_theme_shape"            # the text for "wrong kind of value" (the picture card has its own)

    def add(self, message: str, /, **params) -> None:
        self.lines.append(self.t(message, **params))

    def wrong_shape(self) -> None:
        if not self.shape:
            self.shape = True
            self.add(self.shape_key)

    def keys(self, table: dict, allowed, where: str, message: str = "warn_theme_key") -> None:
        """One alert for the first setting the page does not use. The person's own word is never printed (a table named after a private id
        would reach the public log): only a word of OUR list, and only when it is close to what was written."""
        bad = [k for k in table if k not in allowed]
        if bad:
            near = next((m for k in bad if (m := difflib.get_close_matches(sane(k), sorted(allowed), n=1, cutoff=.7))), [])
            self.add(message, where=where, hint=self.t("hint_word", word=near[0]) if near else "")


def why(t: T, code: str, mode: str = "", ratio: float = 0.0, row: str = "") -> str:
    """The reason a mode was dropped, as a sentence. The ratio is rounded DOWN to two decimals: a pair that fails never reads "4.5"."""
    m = t(f"mode_{mode}") if mode else ""
    return {"polarity": lambda: t("why_polarity", mode=m), "text": lambda: t("why_text", mode=m, ratio=f"{math.floor(ratio * 100) / 100:.2f}"),
            "accent": lambda: t("why_accent", mode=m), "labels": lambda: t("why_labels", mode=m),
            "final": lambda: t("why_wash" if "wash" in row else "why_labels", mode=m)}[code]()


def parse_theme(raw, n: int, known: dict, notes: Notes, builtin: bool = False) -> Theme | None:
    """One theme block → a Theme, or None (and the reason in `notes`). `known` = the themes above it (the only ones it can extend)."""
    t = notes.t
    where = f"[[theme.custom]] {n}"

    def drop(reason: str) -> None:
        notes.add("warn_theme_dropped", n=n, why=reason)

    if not isinstance(raw, dict):
        notes.wrong_shape()
        return None
    notes.keys(raw, {"id", "extends", "name", "logo", "accent", "light", "dark"}, where)
    ident = raw.get("id")
    if (not isinstance(ident, str) or not ID.fullmatch(ident) or ident == "default" or ident in known
            or (not builtin and ident in BUILTIN_IDS)):
        drop(t("why_id"))
        return None
    parent = None
    if "extends" in raw:
        want = raw["extends"]
        if not isinstance(want, str) or (want != "default" and want not in known):
            drop(t("why_extends"))
            return None
        parent = known.get(want)
    own: dict = {m: {} for m in MODES}
    bad_colour, notes_after = False, []                   # part notices wait until the block is known to be kept: a dropped block gets one alert
    for mode in MODES:
        table = raw.get(mode)
        if table is None:
            continue
        if not isinstance(table, dict):
            notes.wrong_shape()
            continue
        notes.keys(table, SLOTS, where)
        for slot in SLOTS:
            if slot in table:
                h = hex6(table[slot])
                if h:
                    own[mode][slot] = h
                else:
                    bad_colour = True
    if "accent" in raw:
        h = hex6(raw["accent"])
        for mode in MODES:
            if h:
                own[mode].setdefault("accent", h)
        bad_colour = bad_colour or not h
    if bad_colour:
        notes_after.append(t("why_colour"))
    slots = {m: {**(parent.slots[m] if parent else {}), **own[m]} for m in MODES}
    name = raw.get("name")
    if not builtin and name is not None:                  # no name at all is fine (the id is shown); one the page cannot show is said
        if not isinstance(name, (str, dict)):
            notes.wrong_shape()
            name = None
        elif not pick(name, t.lang):
            notes_after.append(t("why_name"))
    fits = {}
    for mode in MODES:
        if slots[mode]:
            try:
                fits[mode] = fit(mode, {**TABLER[mode], **slots[mode]})
            except Drop as e:
                drop(why(t, e.code, mode, e.ratio, e.row))
                return None
    for reason in notes_after:
        notes.add("warn_theme_part", n=n, why=reason)
    return Theme(ident, builtin, name if not builtin else None, slots, fits, raw.get("logo") if not builtin else None, n=0 if builtin else n)


def builtin_themes(notes: Notes) -> dict:
    known: dict = {}
    for n, raw in enumerate(read_blocks(), 1):
        theme = parse_theme(raw, n, known, notes, builtin=True)
        if theme:
            known[theme.id] = theme
    return known


def _builtin_ids() -> tuple:
    try:
        return tuple(b.get("id") for b in read_blocks())
    except Exception:  # noqa: BLE001 - a damaged themes.toml must not fail the import: every command of the CLI imports this module
        return ()


BUILTIN_IDS = _builtin_ids()


# ---------------------------------------------------------------- what goes into the page

def palette_rules(theme: Theme) -> str:
    """The CSS of one theme: for each mode it has colours for, one rule on <html> (Tabler resolves its derived variables there) that
    excludes the other mode, and one for FullCalendar. Plain hex only. The light rule says :not([data-bs-theme="dark"]) because the
    page's own dark rule is weaker than a rule with an attribute and an id: without it a light theme would show through in dark mode."""
    out = []
    for mode in MODES:
        f = theme.fits.get(mode)
        if not f:
            continue
        sel = f':root[data-palette="{theme.id}"]' + (':not([data-bs-theme="dark"])' if mode == "light" else '[data-bs-theme="dark"]')
        d = [("--tblr-body-bg", f.page), ("--tblr-bg-surface", f.card), ("--tblr-bg-surface-secondary", f.tertiary),
             ("--tblr-body-color", f.text), ("--tblr-heading-color", f.text), ("--tblr-emphasis-color", f.text),
             ("--tblr-secondary", f.muted), ("--tblr-secondary-color", f.muted), ("--tblr-muted", f.muted), ("--tblr-tertiary", f.muted),
             ("--tblr-border-color", f.border), ("--tblr-border-color-translucent", f.border),
             ("--tblr-primary", f.fill), ("--tblr-primary-fg", f.fg), ("--tblr-link-color", f.link), ("--tblr-link-hover-color", f.link),
             ("--primary-ink", f.link)]
        if f.k != DEFAULT_TONE:
            d.append(("--tone-mix", f"{f.k}%"))
        if f.hot != DEFAULT_HOT:
            d.append(("--tone-mix-hot", f"{f.hot}%"))
        fc = [("--fc-forma-primary", f.fill), ("--fc-forma-primary-over", mix(f.fill, INK[mode], .85)),
              ("--fc-forma-primary-down", mix(f.fill, INK[mode], .70)), ("--fc-forma-primary-foreground", f.fg),
              ("--fc-forma-highlight", f"color-mix(in srgb, {f.fill} 12%, transparent)")]
        for selector, decl in ((sel, d), (f"{sel} #calendar", fc)):
            body = ";".join(f"{k}:{v}" for k, v in decl)
            assert re.fullmatch(r"[-\w:;#%(), ]+", body), "a colour that is not plain"       # defence in depth: only our own values get here
            out.append(f"{selector}{{{body}}}")
    return "\n".join(out)


ROUTING = (':root[data-palette] .text-primary{color:var(--primary-ink) !important}\n'
           ':root[data-palette] .nav-sticky .nav-link.active{color:var(--primary-ink)}\n'
           ':root[data-palette] .wn-fresh{border-left-color:var(--tblr-primary)}\n'
           # Tabler draws the check mark of a ticked box in a fixed white (--tblr-form-check-icon-color:#fff), which is 1.7 to 2.2:1 on the
           # pale fills of a dark theme: the mark takes the text colour of the fill instead (specificity 0,3,0 beats Tabler's 0,1,0)
           ':root[data-palette] .tick{--tblr-form-check-icon-color:var(--tblr-primary-fg)}')

PICKER_CSS = """.look{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:.25rem .5rem}
.look[hidden]{display:none}
.look-opt{position:relative;display:inline-flex;align-items:center;gap:.5rem;min-width:2.75rem;min-height:2.75rem;padding:0 .5rem;cursor:pointer}
.look-opt input{position:absolute;width:1px;height:1px;opacity:0;margin:0}
.look-sw{--sw1:var(--l1);--sw2:var(--l2);flex:none;width:1.5rem;height:1.5rem;border-radius:50%;border:1px solid var(--tblr-border-color);background:linear-gradient(135deg,var(--sw1) 50%,var(--sw2) 50%)}
:root[data-bs-theme="dark"] .look-sw{--sw1:var(--d1);--sw2:var(--d2)}
.look-opt input:focus-visible+.look-sw{outline:2px solid var(--ring);outline-offset:2px}
.look-opt input:checked+.look-sw{box-shadow:0 0 0 2px var(--tblr-bg-surface),0 0 0 4px var(--tblr-body-color)}
.look-opt input:checked~.look-name{font-weight:700}
@media (forced-colors:active){.look-sw{forced-color-adjust:none}.look-opt input:checked+.look-sw{outline:3px solid Highlight;outline-offset:2px}}"""

# The switch of two themes (a slim bar at the very top of the page). The two radios come first and are siblings of everything the CSS
# moves, so the track, the knob and the names follow the checked one with sibling combinators only (no :has(): older iPhones lack it).
# The bar has its height from the first paint and the control is only `visibility:hidden` until the script reveals it (the script flips
# `hidden`), so the page never moves when it appears. The knob has a view-transition name of its own: when the page cross-fades (FADE_CSS) it slides from one
# side to the other instead of two knobs blending. 两个主题的开关：页面最顶上的一条窄栏。栏从第一帧起就占着高度，开关本身只是不可见，脚本一显示它，页面不会动。
# 滑块有自己的 view-transition 名字：整页淡入淡出时，它从一边滑到另一边，而不是两个滑块叠着淡入淡出。
SWITCH_CSS = """.look-bar{display:flex;justify-content:flex-end;align-items:center;min-height:2.75rem}
.look-switch{position:relative;display:flex;align-items:center;gap:.5rem;min-width:0;max-width:100%}
.look-switch[hidden]{display:flex !important;visibility:hidden}
.look-in{position:absolute;width:1px;height:1px;opacity:0;margin:0}
.look-lab{display:flex;align-items:center;min-width:1.5rem;min-height:2.75rem;margin:0;cursor:pointer}
.look-lab-a{justify-content:flex-end;text-align:end}
.look-name{display:flex;flex-direction:column;min-width:0;overflow-wrap:anywhere;color:var(--tblr-secondary-color)}
.look-name::after{content:attr(data-name);display:block;height:0;overflow:hidden;visibility:hidden;font-weight:700}
.look-in-a:checked~.look-lab-a .look-name,.look-in-b:checked~.look-lab-b .look-name{color:var(--tblr-body-color);font-weight:700}
.look-track{position:relative;flex:none;box-sizing:border-box;width:3rem;height:1.75rem;border:2px solid var(--tick-line);border-radius:.875rem;background:var(--tblr-bg-surface)}
.look-knob{position:absolute;top:2px;left:2px;width:1.25rem;height:1.25rem;border-radius:50%;background:var(--ring);pointer-events:none}
.look-in-b:checked~.look-track .look-knob{transform:translateX(1.25rem)}
.look-switch:hover .look-knob,.look-switch:focus-within .look-knob{transition:transform .15s}
.look-half{position:absolute;top:-.625rem;bottom:-.625rem;margin:0;cursor:pointer}
.look-half-a{left:-.5rem;right:50%}
.look-half-b{left:50%;right:-.5rem}
.look-in:focus-visible~.look-track{outline:2px solid var(--ring);outline-offset:2px}
@media (prefers-reduced-motion:reduce){.look-switch .look-knob{transition:none !important}}
@media (prefers-reduced-motion:no-preference){.look-knob{view-transition-name:look-knob}}
@media (forced-colors:active){.look-track{forced-color-adjust:none;border-color:CanvasText;background:Canvas}.look-knob{forced-color-adjust:none;background:Highlight}.look-in-a:checked~.look-lab-a .look-name,.look-in-b:checked~.look-lab-b .look-name{text-decoration:underline}.look-in:focus-visible~.look-track{outline-color:Highlight}}"""
NOSCRIPT = "<noscript><style>.look-bar{display:none}</style></noscript>"      # without JavaScript the control is never revealed: the empty bar takes no room

# The attribute the script sets on <html> is always one of Look.reachable (below): with a picker any offered id (a stored one that is not offered
# is ignored), without one only the configured default (LOCK = true). The picture card reads that list to know which themes it can be shown in.
BOOT = """<script>
(function () {
  var T = __MAP__, DEF = __DEF__, LOCK = __LOCK__, KEY = __KEY__;
  var root = document.documentElement, has = Object.prototype.hasOwnProperty, cur = DEF;
  var metas = [].slice.call(document.querySelectorAll('meta[name="theme-color"]')),
      slot = metas.map(function (m) { return /dark/.test(m.media) ? 1 : 0; }), orig = metas.map(function (m) { return m.content; });
  function known(id) { return typeof id === "string" && has.call(T, id); }
  function stored() { try { var v = window.localStorage.getItem(KEY); return known(v) ? v : null; } catch (e) { return null; } }
  function apply(id) {
    cur = id;
    if (id === "default") root.removeAttribute("data-palette"); else root.setAttribute("data-palette", id);
    metas.forEach(function (m, i) { m.content = (id !== "default" && T[id][slot[i]]) || orig[i]; });
  }
  function sync() { var box = document.getElementById("look"); if (!box) return;
    var r = box.querySelector('input[value="' + cur + '"]'); if (r) r.checked = true; box.hidden = false; }
  apply(LOCK ? DEF : (stored() || DEF));
  if (!LOCK) {
__FADE__    document.addEventListener("change", function (e) { var el = e.target;
      if (!el || el.name !== "theme" || !known(el.value)) return;
      __GO__(el.value); try { window.localStorage.setItem(KEY, cur); } catch (x) {} });
    window.addEventListener("storage", function (e) { if (e.key === KEY || e.key === null) { apply(stored() || DEF); sync(); } });
  }
  document.addEventListener("DOMContentLoaded", sync);
})();
</script>"""


# How a change made on the page eases in (only with a picker; a page that cannot be changed carries none of it). The browser's own View Transitions API
# cross-fades the old page into the new one (nothing to download, nothing to name); a browser without it, or one whose call throws, gets a class on <html>
# for 400 ms that eases the colours instead; reduced motion gets neither (the matchMedia is asked at the moment of the change).
# A page that says its height depends on the theme (the custom property --look-moves, which the picture card's stylesheet sets: the card takes the cat's place
# in some themes and is not as tall) gets the class too, never the cross-fade: the cross-fade blends two pictures of a page whose layout has already moved, so
# everything below that place is drawn twice, offset, for a fifth of a second. The cross-fade also keeps taps away from the page while it plays (about 0.35 s: a
# second tap in that time is lost, the state stays consistent); the class does not.
# `want` is the choice a transition is about to apply: however the browser gets there, and however fast the person taps, the page ends in the LAST choice and
# apply runs for it once. If a change from another tab has been applied in between (`cur` is no longer `want`), that one stands, as the stored value says
# (`cur` is always a theme id, so `cur === want` is also false when there is nothing to do). At load and for a change that comes from another tab nothing eases.
# 在页面上换主题时的过渡：只有带选择器的页面才有。用浏览器自带的 View Transitions 让旧页面淡出、新页面淡入（不用下载任何东西）；没有它、或调用出错，就给 <html>
# 加 400 毫秒的类，让颜色缓动；开了"减少动效"就两样都不用（每次换的那一刻才去问）。
# 声明"页面高度随主题变"的页面（自定义属性 --look-moves，由对比图卡片的样式设置：卡片在有的主题里取代猫猫，高度和猫猫不同）也只用这个类、不用淡入淡出：淡入淡出会把
# "版面已经挪动"的两张图叠在一起，那个位置下面的所有内容会错开重叠约五分之一秒。淡入淡出播放时（约 0.35 秒）浏览器还不把点击交给页面，这时的第二次点击会丢，
# 状态仍然一致；用类就没有这个问题。
# want 是等着过渡去应用的那次选择：浏览器怎么走到那一步、手点得多快，页面最后都停在最后一次选择上，apply 只跑一次；这期间如果别的标签页的变化已经应用
# （cur 不再等于 want），就以那个为准，和存着的值一致（cur 一定是主题 id，所以没有事可做时 cur === want 也不成立）。加载时和别的标签页引起的变化不做过渡。
FADE_JS = """    var want = null, timer = 0;
    function go(id) {
      var run = function () { var w = want; want = null; if (cur === w) apply(w); };
      cur = want = id;
      if (!window.matchMedia || !matchMedia("(prefers-reduced-motion: no-preference)").matches) return run();
      if (document.startViewTransition && !getComputedStyle(root).getPropertyValue("--look-moves")) try {
        var vt = document.startViewTransition(run);
        [vt.ready, vt.finished, vt.updateCallbackDone].forEach(function (p) { if (p && p.catch) p.catch(function () {}); });
        setTimeout(run, 1000); return;
      } catch (x) {}
      root.classList.add("look-fade"); run();
      clearTimeout(timer); timer = setTimeout(function () { root.classList.remove("look-fade"); }, 400);
    }
"""
FADE_CSS = """@media (prefers-reduced-motion:no-preference){
::view-transition-old(root),::view-transition-new(root){animation-duration:.35s;animation-timing-function:ease}
html.look-fade,html.look-fade *,html.look-fade *::before,html.look-fade *::after{transition:background-color .3s ease,color .3s ease,border-color .3s ease,fill .3s ease,stroke .3s ease,box-shadow .3s ease,outline-color .3s ease,transform .2s ease !important}}"""


def logo_size(pic: pictures.Picture) -> tuple[int, int]:
    """The logo fits in the header's 52 x 52 box and is never drawn above twice its own pixels."""
    scale = min(LOGO_BOX / pic.width, LOGO_BOX / pic.height, pictures.MAX_FACTOR)
    return max(1, round(pic.width * scale)), max(1, round(pic.height * scale))


@dataclass
class Look:
    """Everything the page takes from the theme settings: built once per build by prepare(); the defaults are no theme at all."""
    ids: list = field(default_factory=lambda: ["default"])       # what the picker offers, in order
    default: str = "default"
    picker: bool = False                                         # a picker is drawn and a stored choice is honoured
    switch: bool = False                                         # ... and it is the switch of two themes at the top of the page (else the swatch row above the footer)
    css: str = ""
    script: str = ""
    picker_html: str = ""
    logos_html: str = ""
    problems: list = field(default_factory=list)
    log: str = ""
    default_name: str = ""                                       # what the built-in theme is called in the picker ("" = the stock name)
    adjusted: int = 0
    mine: int = 0
    logo_chars: int = 0

    @property
    def active(self) -> bool:
        return bool(self.css or self.script)

    @property
    def reachable(self) -> list:
        """The theme ids this page can ever put in data-palette: every offered one while there is a picker, otherwise only the default (the
        script locks everyone to it). The single definition: a card limited to themes is compared with this list and nothing else."""
        return list(self.ids) if self.picker else [self.default]


def swatch(theme: Theme | None, mode: str) -> tuple[str, str]:
    f = theme.fits.get(mode) if theme else None
    return (f.page, f.fill) if f else (TABLER[mode]["page"], TABLER[mode]["accent"])


def picker_markup(offered: list, default: str, t: T, default_name: str = "") -> str:
    label = t("theme_label")
    opts = []
    for theme in offered:
        (l1, l2), (d1, d2) = swatch(theme, "light"), swatch(theme, "dark")
        name = theme.label(t) if theme else (default_name or t("theme_default"))          # the name is escaped below, and is in no script or style
        ident = theme.id if theme else "default"
        checked = " checked" if ident == default else ""
        opts.append(f'<label class="look-opt"><input type="radio" name="theme" value="{ident}"{checked}>'
                    f'<span class="look-sw" style="--l1:{l1};--l2:{l2};--d1:{d1};--d2:{d2}" aria-hidden="true"></span>'
                    f'<span class="look-name">{html_escape(name)}</span></label>')
    return (f'<div id="look" class="look text-center small mt-4" role="radiogroup" aria-label="{html_escape(label)}" hidden>'
            f'<span class="look-label text-secondary">{html_escape(label)}</span>{"".join(opts)}</div>')


def switch_markup(offered: list, default: str, t: T, default_name: str = "") -> str:
    """The switch of exactly two themes, in a bar of its own. The two radios keep the names and values of the swatch row (the script that applies
    and stores the choice is the same); the track and the knob are drawn by CSS from the checked one. The name of each side is also written in
    `data-name`: its bold twin (invisible, no height) keeps the width of a name, so that bold moving from one name to the other never re-wraps the bar."""
    label = t("theme_label")
    sides = []
    for k, theme in zip("ab", offered):
        name = html_escape(theme.label(t) if theme else (default_name or t("theme_default")))
        ident = theme.id if theme else "default"
        sides.append((k, ident, name, " checked" if ident == default else ""))
    radios = "".join(f'<input class="look-in look-in-{k}" type="radio" name="theme" id="look-{k}" value="{ident}"{checked}>' for k, ident, _, checked in sides)
    labels = [f'<label class="look-lab look-lab-{k}" for="look-{k}"><span data-name="{name}" class="look-name">{name}</span></label>' for k, _, name, _ in sides]
    track = ('<span class="look-track" aria-hidden="true"><label class="look-half look-half-a" for="look-a"></label>'
             '<label class="look-half look-half-b" for="look-b"></label><span class="look-knob"></span></span>')
    return (f'<div class="look-bar"><div id="look" class="look look-switch" role="radiogroup" aria-label="{html_escape(label)}" hidden>'
            f'{radios}{labels[0]}{track}{labels[1]}</div></div>')


def html_escape(s) -> str:
    return html.escape(str(s), quote=True)


def build(S, t: T) -> Look:
    notes = Notes(t)
    cfg = getattr(S, "theme", None)
    if cfg is None:
        cfg = {}
    elif not isinstance(cfg, dict):
        notes.wrong_shape()
        cfg = {}
    notes.keys(cfg, {"default", "picker", "offer", "custom", "default_name", "picker_style"}, "[theme]")
    named, dname = cfg.get("default_name"), ""                  # the name of the built-in theme in the picker: NOT which theme a new visitor sees (that is `default`)
    if named is not None:
        dname = cut(pick(named, t.lang), NAME_MAX) if isinstance(named, (str, dict)) else ""
        if not dname:
            notes.add("warn_theme_name", why=t("why_dname"))
    known = builtin_themes(Notes(t))
    builtin_ids = list(known)
    custom = cfg.get("custom", [])
    if not isinstance(custom, list):
        notes.wrong_shape()
        custom = []
    if len(custom) > MAX_CUSTOM:
        notes.add("warn_theme_dropped", n=MAX_CUSTOM + 1, why=t("why_many"))
        custom = custom[:MAX_CUSTOM]
    for n, raw in enumerate(custom, 1):
        theme = parse_theme(raw, n, known, notes)
        if theme:
            known[theme.id] = theme
    mine = [i for i in known if i not in builtin_ids]
    picker = cfg.get("picker", True)
    if not isinstance(picker, bool):
        notes.wrong_shape()
        picker = True

    offer = cfg.get("offer")
    if isinstance(offer, str):
        offer = [offer]
    if offer is not None and not (isinstance(offer, list) and all(isinstance(x, str) for x in offer)):
        notes.wrong_shape()
        offer = None
    ids = ["default"]
    wanted = offer if offer is not None else [*builtin_ids, *mine]
    skipped = False
    for ident in wanted:
        if ident == "default" or ident in ids:
            continue
        if ident in known:
            ids.append(ident)
        else:
            skipped = True
    if skipped:
        notes.add("warn_theme_pick", why=t("why_offer"))
    default = cfg.get("default", "default")
    if not isinstance(default, str):
        notes.wrong_shape()
        default = "default"
    if default not in ids:
        notes.add("warn_theme_pick", why=t("why_default"))
        default = "default"

    emitted = [known[i] for i in ids if i != "default"] if picker else ([known[default]] if default != "default" else [])
    for theme in emitted:                                        # a logo can only fail itself, never the theme
        if theme.logo_ref is not None:
            try:
                theme.logo = pictures.load(theme.logo_ref, getattr(S, "base", Path.cwd()), limit=pictures.MAX_LOGO_BYTES)
            except pictures.PictureError as e:
                notes.add("warn_theme_part", n=theme.n, why=f"{t('where_logo')}: {picture_why(t, e.code, pictures.MAX_LOGO_BYTES)}")
    style = cfg.get("picker_style", "auto")                      # how the picker looks: a switch for exactly two themes, a row of swatches for any number
    if not (isinstance(style, str) and style in STYLES):
        notes.add("warn_theme_style")
        style = "auto"
    shown = picker and len(ids) > 1
    if shown and style == "switch" and len(ids) != 2:
        notes.add("warn_theme_switch")
    look = Look(ids=ids, default=default, picker=shown, switch=shown and len(ids) == 2 and style != "swatches", problems=notes.lines,
                mine=len(mine), default_name=dname)
    look.adjusted = sum(any(f.adjusted for f in th.fits.values()) for th in emitted)
    css = [palette_rules(th) for th in emitted]
    if emitted:
        css.append(ROUTING)
    if look.picker:
        offered = [None if i == "default" else known[i] for i in ids]
        css.append(SWITCH_CSS if look.switch else PICKER_CSS)
        css.append(FADE_CSS)
        look.picker_html = (switch_markup if look.switch else picker_markup)(offered, default, t, dname)
    logos = [th for th in emitted if th.logo]
    if logos:
        css.append(".brand-alt{display:none}")
        for th in logos:
            css.append(f':root[data-palette="{th.id}"] .brand-logo:not(.brand-alt){{display:none}}\n'
                       f':root[data-palette="{th.id}"] .brand-alt[data-for="{th.id}"]{{display:block;object-fit:contain;border-radius:.75rem}}')
        look.logos_html = "".join(
            f'<img class="brand-logo brand-alt" data-for="{th.id}" src="{th.logo.uri}" alt="" width="{logo_size(th.logo)[0]}" '
            f'height="{logo_size(th.logo)[1]}">' for th in logos)
        look.logo_chars = sum(len(th.logo.uri) for th in logos)
    look.css = "\n".join(c for c in css if c)
    if look.picker or default != "default":
        colours = {"default": ["", ""]}
        for th in emitted:
            colours[th.id] = [th.fits[m].page if m in th.fits else "" for m in MODES]
        look.script = (BOOT.replace("__MAP__", json.dumps(colours, separators=(",", ":")).replace("<", "\\u003c"))
                       .replace("__DEF__", json.dumps(default)).replace("__LOCK__", "false" if look.picker else "true")
                       .replace("__KEY__", json.dumps(KEY)).replace("__FADE__", FADE_JS if look.picker else "")
                       .replace("__GO__", "go" if look.picker else "apply"))
    look.log = (f"{len(ids)} theme{'s' if len(ids) != 1 else ''} offered ({len(mine)} yours), picker {'on' if look.picker else 'off'}"
                + (" (switch)" if look.switch else "")
                + (f", {look.adjusted} adjusted" if look.adjusted else ""))
    return look


CODE_WHY = {"empty": "missing", "missing": "missing", "outside": "outside", "url": "url", "type": "type", "mime": "mime",
            "base64": "base64", "big": "big", "pixels": "pixels", "broken": "broken"}


def picture_why(t: T, code: str, limit: int) -> str:
    """A PictureError code as a fixed sentence that says what to do (never a name, a path or any value)."""
    return t("why_pic_" + CODE_WHY[code], kb=limit // 1000)


def prepare(S, t: T) -> Look:
    """The theme settings of a build, read. NEVER raises: whatever is wrong with them (and whatever this code did not foresee) is a
    page alert and the default look, so a typo in the config cannot cost a deploy. Only the type of an error is printed.
    读取主题设置。永远不抛异常：任何问题都变成页面上的一条提示和默认外观，配置里打错字不会让部署失败。日志里只写错误的类型。"""
    try:
        return build(S, t)
    except Exception as e:  # noqa: BLE001 - see the docstring
        print(f"  · look: not applied ({type(e).__name__})")
        try:
            note = t("warn_theme_broken")
        except Exception:  # noqa: BLE001
            note = "The theme settings could not be used: the default look is shown."
        return Look(problems=[note], log="theme settings not applied")


def head(look: Look, card_css: str = "") -> str:
    """What goes after the page's own <style>: the generated CSS and the script that applies the stored choice before the first paint.
    Nothing at all ("") when the page needs neither, so a page without themes is byte for byte the page it was."""
    css = "\n".join(c for c in (look.css, card_css) if c)
    return (f'<style id="look-css">{css}</style>' if css else "") + look.script + (NOSCRIPT if look.switch else "")
