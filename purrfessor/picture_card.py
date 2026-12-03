"""A before / after picture card in the wizard cat's place, one meme at a time: two pictures with captions, an arrow with a title and a note, a
footer line with a small copy of a picture. Everything comes from the personal config's `[picture_card]` table; nothing here is a picture of anything.
Which meme the page shows is decided by the theme: in the themes the card is limited to (`themes = [...]`) the card is shown and the cat is hidden,
in every other theme the cat is shown and the card is hidden; a card for every theme takes the cat's place for good and the cat is not on the page.
猫猫位置上的"前后对比"卡片，页面一次只显示一个表情包：两张图加说明、一支带标题和注释的箭头、底部一行带小图的文字。全部来自个人配置里的 `[picture_card]`，这里没有任何图片。
显示哪一个由主题决定：在卡片限定的主题（`themes = [...]`）里显示卡片、隐藏猫猫，其他主题里显示猫猫、隐藏卡片；不限主题的卡片永远取代猫猫，页面里不再有猫猫。

No JavaScript. Every picture is an <img> with a data: URI that pictures.load() made (a relative path in the config is read at build time and
never reaches the page), with its own width and height, so the page never shifts; the card draws a picture at most twice its own pixels, in a
rounded frame, and a picture of any shape works (a wide one stacks the card, a tall one is cut at 360 px). A badge is a small round label
the page draws in a corner of the picture; the arrow is CSS and an inline chevron. Every text may be one string or {zh, en}; the English
page never shows a text with Chinese in it. Every field is optional: a card with one picture works, a card with no usable picture is left out
with one alert. prepare() NEVER raises; an alert holds only fixed phrases, numbers and a sanitised key, never a value of the config.
没有 JavaScript。每张图都是 <img>，data: URI 由 pictures.load() 生成（配置里的相对路径在生成页面时读取，不会出现在页面里），带自己的宽高，
页面不会跳动；图最多按原始像素的两倍显示，放在圆角框里，任何形状都行（横图让卡片改成竖排，竖图最高 360 像素）。角标是页面在图片角上画的小圆标签；
箭头是 CSS 加一个内联的小箭头。每段文字可以是一个字符串或 {zh, en}；英文页面不会出现带中文的文字。每个字段都可以不写：只有一张图也行，
没有能用的图就不显示这张卡片并给一条提示。prepare() 永远不抛异常；提示里只有固定的话、数字和清理过的设置名，不含配置里的任何值。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import pictures, themes
from .i18n import T
from .themes import Notes, cut, pick
from .themes import html_escape as esc

KEYS = {"title", "themes", "before", "arrow", "after", "footer"}
PART_KEYS = {"image", "caption", "badge", "corner", "size"}
ARROW_KEYS = {"title", "note"}
FOOTER_KEYS = {"image", "text", "badge"}
CORNERS = {"top-left": "pc-tl", "top-right": "pc-tr", "bottom-left": "pc-bl", "bottom-right": "pc-br"}
SIZES = {"small": 1.0, "normal": 1.5, "large": 2.0}      # how many times its own pixels a picture is drawn at most
LIMITS = {"title": 80, "caption": 120, "arrow_title": 60, "note": 160, "footer": 160, "badge": 6}
LANDSCAPE = 1.2                                          # wider than this (width / height): the card stacks its pictures
MINI = 56                                                # the footer's small copy: at most this many CSS pixels wide
# The arrow's column: a little over a quarter of the card, never under 5rem and never over 8.5rem: at 360 px it is 5rem, so a word of 13 letters
# ("Consolidation") at 12 px stays on one line. (minmax(5rem, 8.5rem) next to two fr tracks would always take the 8.5rem first and leave a phone's
# pictures 50 px wide: a track that is not flexible is grown to its maximum before the fr ones share.)
ARROW_COLUMN = "clamp(5rem,28cqw,8.5rem)"
BADGE_MIN = 56                                           # a round label is drawn only on a picture whose frame is at least this wide AND this tall: smaller, it would cover the picture
BADGE_MIN_MINI = 40                                      # ... and on the footer's small copy this wide and tall (a wide strip would clip the label)
STACKED = 240                                            # a picture with a row to itself is drawn at least this wide (about 247 px of card on a 320 px phone): how tall a wide one is there
LABELS = {"before": "where_before", "after": "where_after", "footer": "where_footer"}

# The first rule is a flag for the head script (themes.FADE_JS): the page with this card is not as tall in the themes that show the card as in the others, so a change of
# theme eases with a class and not with the browser's cross-fade, which would draw everything below the card twice. 第一条规则是给头部脚本的标记：有这张卡片的页面，
# 在显示卡片的主题里和在别的主题里高度不同，所以换主题时用类让颜色渐变，不用浏览器的整页淡入淡出（那会把卡片下面的所有内容画两遍）。
CSS = """:root{--look-moves:1}
.pc{container-type:inline-size;width:100%;max-width:560px;margin-inline:auto}
.pc-title{text-align:center;font-weight:600;line-height:1.35;margin-bottom:.75rem;overflow-wrap:anywhere;text-wrap:balance}
.pc-row{display:grid;grid-template-columns:var(--cols);column-gap:.5rem;align-items:center}
.pc-solo .pc-row{grid-template-columns:minmax(0,1fr);justify-items:center}
.pc-fig{margin:0;min-width:0;width:100%;display:flex;flex-direction:column;align-items:center}
.pc-frame{position:relative;width:100%;max-width:calc(var(--cap) + 2px);margin-inline:auto;border:1px solid var(--tblr-border-color,rgba(128,128,128,.35));border-radius:.75rem;overflow:hidden;background:var(--tblr-body-bg);line-height:0}
.pc-img{display:block;width:100%;height:auto}
:root[data-bs-theme="dark"] .pc-img{filter:brightness(.85) contrast(1.05)}
.pc-cap{margin-top:.375rem;font-size:.8125rem;line-height:1.3;text-align:center;color:var(--tblr-secondary-color);overflow-wrap:anywhere}
.pc-badge{position:absolute;display:grid;place-items:center;min-width:1.625rem;height:1.625rem;padding:0 .3rem;border-radius:999px;font-size:.75rem;font-weight:700;line-height:1;white-space:nowrap;color:var(--tblr-body-color);background:var(--tblr-bg-surface);border:1px solid var(--tblr-border-color,rgba(128,128,128,.35));box-shadow:0 0 0 2px var(--tblr-bg-surface,#fff)}
.pc-tl{top:.3rem;left:.3rem}.pc-tr{top:.3rem;right:.3rem}.pc-bl{bottom:.3rem;left:.3rem}.pc-br{bottom:.3rem;right:.3rem}
.pc-arrow{display:flex;flex-direction:column;align-items:stretch;text-align:center;color:var(--primary-ink);min-width:0}
.pc-arrow-title{color:var(--tblr-body-color);font-weight:700;font-size:.875rem;line-height:1.25;overflow-wrap:anywhere;text-wrap:balance}
.pc-arrow-note{color:var(--tblr-secondary-color);font-size:.75rem;line-height:1.3;overflow-wrap:anywhere}
.pc-arrow-line{display:flex;align-items:center;margin:.375rem 0}
.pc-shaft{flex:1;height:3px;border-radius:2px;background:currentColor}
.pc-head{flex:none;width:1rem;height:1rem;margin-left:-.5rem;fill:none;stroke:currentColor;stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}
.pc-foot{display:flex;align-items:center;justify-content:center;gap:.625rem;margin-top:.875rem;padding-top:.75rem;border-top:1px solid var(--tblr-border-color,rgba(128,128,128,.35));font-size:.8125rem}
.pc-foot-text{min-width:0;overflow-wrap:anywhere}
.pc-mini{flex:none;width:100%;max-width:calc(var(--cap) + 2px);margin-inline:0}.pc-mini-badge{min-width:1.125rem;height:1.125rem;padding:0 .2rem;font-size:.625rem}
.pc-stack .pc-row{grid-template-columns:minmax(0,1fr);row-gap:.75rem;justify-items:center}
.pc-stack .pc-arrow-line{flex-direction:column;align-self:center;height:3rem}
.pc-stack .pc-shaft{width:3px;height:auto;flex:1}
.pc-stack .pc-head{transform:rotate(90deg);margin:-.5rem 0 0}
@container (max-width:15rem){.pc-row{grid-template-columns:minmax(0,1fr);row-gap:.75rem;justify-items:center}
.pc-arrow-line{flex-direction:column;align-self:center;height:3rem}
.pc-shaft{width:3px;height:auto;flex:1}
.pc-head{transform:rotate(90deg);margin:-.5rem 0 0}}
@media (forced-colors:active){.pc-shaft{forced-color-adjust:none;background:CanvasText}}"""

CHEVRON = '<svg class="pc-head" viewBox="0 0 12 12" focusable="false"><path d="M3 1.5 8.5 6 3 10.5"/></svg>'


@dataclass
class Part:
    """One picture of the card as it will be drawn."""
    pic: pictures.Picture
    caption: str = ""
    badge: str = ""
    corner: str = "pc-tr"
    factor: float = SIZES["normal"]

    @property
    def cap(self) -> int:
        return pictures.display_cap(self.pic, self.factor)

    def frame(self, cap: int, mini: bool = False, alt: str = "") -> str:
        drawn = cap if mini else min(cap, STACKED)          # the width the picture is really drawn at, in its narrowest layout
        short = min(drawn, drawn * self.pic.height / self.pic.width)                   # its shorter side there: a flat strip is as short as a small picture
        shown = self.badge and short >= (BADGE_MIN_MINI if mini else BADGE_MIN)        # on a picture too small for it the label would cover or leave the picture: none
        badge = f'<span class="pc-badge{" pc-mini-badge" if mini else ""} {self.corner}" aria-hidden="true">{esc(self.badge)}</span>' if shown else ""
        img = f'<img class="pc-img" src="{self.pic.uri}" width="{self.pic.width}" height="{self.pic.height}" alt="{esc(alt)}" decoding="async">'
        return f'<{"span" if mini else "div"} class="pc-frame{" pc-mini" if mini else ""}" style="--cap:{cap}px">{img}{badge}</{"span" if mini else "div"}>'

    def figure(self) -> str:
        alt = re.sub(r"\s+", " ", self.caption)
        caption = f'<figcaption class="pc-cap" aria-hidden="true">{lines(self.caption)}</figcaption>' if self.caption else ""
        return f'<figure class="pc-fig">{self.frame(self.cap, alt=alt)}{caption}</figure>'


def lines(text: str) -> str:
    """Text for a page: escaped, with a line break where the config has one."""
    return esc(text).replace("\n", "<br>")


def sel(ident: str) -> str:
    """The selector of <html> while this theme is chosen ('default' = the attribute is absent)."""
    assert themes.ID.fullmatch(ident)
    return ":root:not([data-palette])" if ident == "default" else ':root[data-palette="' + ident + '"]'


@dataclass
class Card:
    """What the page takes from the [picture_card] settings (the defaults are no card at all)."""
    inner: str = ""                 # <div class="card pcard">…</div>
    allowed: list | None = None     # the themes in which it takes the cat's place (None = every theme: the cat is not on the page)
    show: str = ""                  # the rule that shows the card in those themes ("" = no limit)
    hide: str = ""                  # the rule that hides the cat in the same themes, from the same list of selectors
    problems: list = field(default_factory=list)
    log: str = "not configured"
    chars: int = 0                  # characters of picture data it adds to the page

    @property
    def ok(self) -> bool:
        return bool(self.inner)

    def column(self) -> str:
        """The card in its grid column, a whole row like the cat's. A card that is limited to some themes starts hidden (fail closed: if the
        page's style or script is ever missing, the cat shows and the card does not); the show rule below un-hides it in its themes."""
        if not self.inner:
            return ""
        return '<div class="col-12" id="pcard-col"' + (' style="display:none"' if self.show else "") + ">" + self.inner + "</div>"

    def css(self, cat: bool) -> str:
        """The card's CSS and, when it is limited to some themes, the rule that shows it there and (when the cat is on the page) the rule
        that hides the cat there. Both lists of selectors are made from the same ids, so in any state of the attribute exactly one of the
        two columns is displayed. 卡片的 CSS；限定主题时再加：在这些主题里显示卡片、隐藏猫猫的两条规则（用同一份 id 生成，所以永远只显示一个）。"""
        if not self.inner:
            return ""
        return "\n".join([CSS] + ([self.show] if self.show else []) + ([self.hide] if self.show and cat else []))


class Reader:
    """The settings of one build, read: its alerts, and how many texts the English page could not show."""

    def __init__(self, S, t: T):
        self.t, self.S, self.lost = t, S, 0
        self.notes = Notes(t, shape_key="warn_card_shape")

    def text(self, value, limit: int, multiline: bool = False) -> str:
        if value is None:
            return ""
        if not isinstance(value, (str, dict)):
            self.notes.wrong_shape()
            return ""
        got = pick(value, self.t.lang)
        if not got and (isinstance(value, str) and value.strip() or isinstance(value, dict) and any(isinstance(v, str) and v.strip() for v in value.values())):
            self.lost += 1                                    # there was a text, in a language this page cannot show
        if not multiline:
            got = re.sub(r"\s+", " ", got)
        return cut(got, limit)

    def table(self, raw, allowed: set) -> dict | None:
        if raw is None:
            return None
        if not isinstance(raw, dict):
            self.notes.wrong_shape()
            return None
        self.notes.keys(raw, allowed, "", "warn_card_key")
        return raw

    def badge(self, value) -> str:
        """The small round label: at most six characters, on one line."""
        return self.text(value, 40)[:LIMITS["badge"]].strip()

    def choice(self, value, options, where: str):
        """`corner` / `size`: one of the words, else the standard and one alert."""
        if value is None:
            return None
        if isinstance(value, str) and value.strip().lower() in options:
            return value.strip().lower()
        self.notes.add("warn_card_value", where=where)
        return None

    def picture(self, ref, where_key: str, limit: int = pictures.MAX_BYTES) -> pictures.Picture | None:
        try:
            return pictures.load(ref, getattr(self.S, "base", None) or Path.cwd(), limit)
        except pictures.PictureError as e:
            self.notes.add("warn_card_picture", where=self.t(where_key), why=themes.picture_why(self.t, e.code, limit))
            return None

    def part(self, raw, key: str) -> Part | None:
        tbl = self.table(raw, PART_KEYS)
        if tbl is None:
            return None
        pic = self.picture(tbl.get("image"), LABELS[key])
        if pic is None:
            return None
        where = self.t(LABELS[key])
        corner = self.choice(tbl.get("corner"), CORNERS, f"{where} / {self.t('where_corner')}")
        size = self.choice(tbl.get("size"), SIZES, f"{where} / {self.t('where_size')}")
        return Part(pic, self.text(tbl.get("caption"), LIMITS["caption"], True), self.badge(tbl.get("badge")),
                    CORNERS[corner or "top-right"], SIZES[size or "normal"])


def arrow_html(title: str, note: str) -> str:
    head = f'<div class="pc-arrow-title">{esc(title)}</div>' if title else ""
    tail = f'<div class="pc-arrow-note">{lines(note)}</div>' if note else ""
    return f'<div class="pc-arrow">{head}<div class="pc-arrow-line" aria-hidden="true"><span class="pc-shaft"></span>{CHEVRON}</div>{tail}</div>'


def build(S, t: T, look: themes.Look) -> Card:
    if not S.on("picture_card"):
        return Card(log="off")
    cfg = getattr(S, "picture_card", None)
    if cfg is None:
        return Card()
    rd = Reader(S, t)
    cfg = rd.table(cfg, KEYS)
    if cfg is None:
        return Card(problems=rd.notes.lines, log="left out")
    before, after = rd.part(cfg.get("before"), "before"), rd.part(cfg.get("after"), "after")
    arrow = rd.table(cfg.get("arrow"), ARROW_KEYS) or {}
    a_title, a_note = rd.text(arrow.get("title"), LIMITS["arrow_title"]), rd.text(arrow.get("note"), LIMITS["note"], True)
    title = rd.text(cfg.get("title"), LIMITS["title"])

    foot_raw = rd.table(cfg.get("footer"), FOOTER_KEYS)
    foot_text, foot_pic, own_pic = "", None, False
    if foot_raw is not None:
        foot_text = rd.text(foot_raw.get("text"), LIMITS["footer"])
        ref = foot_raw.get("image")
        copy = ref.strip() if isinstance(ref, str) else None
        if copy in ("before", "after"):
            source = before if copy == "before" else after         # a copy of a picture the card already has: no second one in the secret
            foot_pic = Part(source.pic, badge=source.badge, corner=source.corner) if source else None
        elif ref is not None:
            own = rd.picture(ref, "where_footer")
            foot_pic, own_pic = (Part(own), True) if own else (None, False)
        if foot_pic and foot_raw.get("badge") is not None:
            foot_pic.badge = rd.badge(foot_raw.get("badge"))

    if not (before or after or own_pic):
        rd.notes.add("warn_card_none")
        return Card(problems=rd.notes.lines, log="left out")

    wanted, allowed, show, hide = cfg.get("themes"), None, "", ""       # `themes`: the themes in which the card takes the cat's place (no `themes` = all of them)
    if wanted is not None:
        if isinstance(wanted, str):
            wanted = [wanted]
        names = wanted if isinstance(wanted, list) and all(isinstance(x, str) for x in wanted) else []
        kept = [i for i in look.reachable if i in names]                    # only ids the page can ever show: nothing of the config reaches the CSS
        if not kept:
            rd.notes.add("warn_card_themes")                                # nothing to honour: the card is left out and the cat stays
            return Card(problems=rd.notes.lines, log="left out")
        if len(set(names)) > len(kept):
            rd.notes.add("warn_card_theme_some", n=len(set(names)) - len(kept))
        if len(kept) < len(look.reachable):
            allowed = kept
            show = ",".join(sel(i) + " #pcard-col" for i in allowed) + "{display:block!important}"      # beats the inline display:none, nothing else needs !important
            hide = ",".join(sel(i) + " #meme-col" for i in allowed) + "{display:none}"

    mains = [x for x in (before, after) if x]
    stack = any(m.pic.width / m.pic.height > LANDSCAPE for m in mains)
    body = []
    if title:
        body.append(f'<div class="pc-title" id="pcard-title">{esc(title)}</div>')
    if before or after:
        if before and after:
            cols = f"minmax(0,{before.cap}fr) {ARROW_COLUMN} minmax(0,{after.cap}fr)"
            body.append(f'<div class="pc-row" style="--cols:{cols}">{before.figure()}{arrow_html(a_title, a_note)}{after.figure()}</div>')
        else:
            body.append(f'<div class="pc-row">{mains[0].figure()}</div>')          # an arrow between nothing is no arrow: its texts are dropped
    if foot_pic or foot_text:
        mini = ""
        if foot_pic:
            mini = foot_pic.frame(min(MINI, pictures.display_cap(foot_pic.pic, pictures.MAX_FACTOR)), mini=True)
        words = f'<span class="pc-foot-text">{esc(foot_text)}</span>' if foot_text else ""
        body.append(f'<div class="pc-foot">{mini}{words}</div>')
    if rd.lost:
        rd.notes.add("warn_card_text", n=rd.lost)
    label = ' role="group" aria-labelledby="pcard-title"' if title else ""
    inner = (f'<div class="card pcard" id="pcard"{label}><div class="card-body"><div class="pc{" pc-solo" if len(mains) < 2 else ""}'
             f'{" pc-stack" if stack else ""}">{"".join(body)}</div></div></div>')
    chars = sum(len(u) for u in re.findall(r'src="(data:[^"]+)"', inner))
    log = "shown in every theme" if allowed is None else f"shown in {len(allowed)} of {len(look.reachable)} themes"
    return Card(inner, allowed, show, hide, rd.notes.lines, log, chars)


def prepare(S, t: T, look: themes.Look) -> Card:
    """The [picture_card] settings of a build, read. NEVER raises: any trouble is an alert and no card, never a failed build.
    读取 [picture_card] 设置。永远不抛异常：任何问题都变成一条提示和"不显示卡片"，不会让生成失败。"""
    try:
        card = build(S, t, look)
        total = card.chars + look.logo_chars               # every page, and every one of the 30 snapshots, carries these characters
        if total > pictures.PAGE_BUDGET:
            card.problems.append(t("warn_pictures_heavy", kb=total // 1000))
        return card
    except Exception as e:  # noqa: BLE001 - see the docstring
        print(f"  · picture card: not applied ({type(e).__name__})")
        try:
            note = t("warn_card_broken")
        except Exception:  # noqa: BLE001
            note = "The picture card could not be used, so it is left out."
        return Card(problems=[note], log="left out")
