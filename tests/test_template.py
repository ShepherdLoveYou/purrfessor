"""The page template's placeholders ({{BODY}}, {{DATA}}, {{icon:x}}…) are filled in one pass, so text that came from Canvas, the config or
the changelog is never read as a placeholder itself: a title that says {{DATA}} must not turn into the JSON blob (in which "<" is not
escaped, so any other title becomes live markup). 页面模板的占位符一次填完：来自 Canvas、配置或更新日志的文字不会被当成占位符；
标题写 {{DATA}} 不能变成 JSON（里面的 < 没有转义，别的标题就成了真正的标签）。"""
from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from browser import PLAIN, needs_chrome, run_page
from conftest import CONFIG, FakeCanvas, announcement, item, pt

from purrfessor import render
from purrfessor.render import TEMPLATE, fill

NOW = pt("2026-10-01 08:00")
HOSTILE = '<img src=x onerror=alert(document.domain)>'
NAMES = ["DATA", "BODY", "TITLE", "ASSETS", "LANG", "FAVICON", "SNAP_LATEST", "LOOK", "icon:history"]


class Live(HTMLParser):
    """What a browser would make of the page: every tag that is really there, and its attributes."""

    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def live_tags(html: str) -> list[tuple[str, dict]]:
    p = Live()
    p.feed(html)
    return p.tags


def hostile_canvas() -> FakeCanvas:
    """Two titles that name a placeholder, next to one that is markup: the order the old code read them in made the second a tag."""
    planner = [item(i + 1, 1001, f"{{{{{n}}}}}", pt(f"2026-10-0{2 + i % 7} 23:59")) for i, n in enumerate(NAMES)]
    planner.append(item(20, 1001, HOSTILE, pt("2026-10-03 12:00")))
    news = [announcement(5, 1001, "{{DATA}}", f"{{{{BODY}}}} {HOSTILE}", NOW), announcement(6, 1001, HOSTILE, "{{icon:history}}", NOW)]
    return FakeCanvas(planner=planner, announcements=news)


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_text_that_looks_like_a_placeholder_is_text(build, lang):
    page = build(NOW, hostile_canvas(), lang=lang)
    for name in NAMES:                                      # each one is on the page as written, not filled in
        assert f"{{{{{name}}}}}" in page.html, name
    assert page.html.count('id="data"') == 1 and page.html.count("<title>") == 1
    assert sorted(t["title"] for t in page.data["tasks"] if t["title"].startswith("{{")) == sorted(f"{{{{{n}}}}}" for n in NAMES)
    assert any(t["title"] == HOSTILE for t in page.data["tasks"])


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_no_title_becomes_a_tag(build, lang):
    page = build(NOW, hostile_canvas(), lang=lang)
    tags = live_tags(page.html)
    assert not [a for _, a in tags if any(k.startswith("on") for k in a)], "an event handler is live"
    assert not [a for t, a in tags if t == "img" and a.get("src") == "x"], "an <img> that nobody wrote is on the page"
    assert "&lt;img src=x onerror=alert(document.domain)&gt;" in page.html            # the title, as text
    assert page.html.count("<script") == page.html.count("</script>")                 # nothing opened or closed one


def test_the_data_blob_is_where_the_template_puts_it_and_nowhere_else(build):
    """A title that says {{DATA}} used to be replaced by the blob itself: the blob was in the page twice."""
    page = build(NOW, hostile_canvas())
    assert page.html.count('"calendar":') == 1 and page.html.count('"fcLocale"') == 1


def test_a_name_in_the_config_may_say_a_placeholder(build):
    """The page title and the greeting come from the config: they are text too."""
    config = CONFIG.replace('name = "Tester"', 'name = "{{BODY}} {{DATA}}"')
    page = build(NOW, config=config)
    assert "{{BODY}} {{DATA}}" in page.html.split("</title>")[0] and page.html.count('id="data"') == 1


def test_a_changelog_entry_may_say_a_placeholder(build):
    """changelog.py used to refuse "{{" in an entry because of this; it needs no rule now."""
    from test_changelog import entry, release
    page = build(NOW, changelog=[release("0.1.0", "2026-09-30", entry("new", title="Uses {{BODY}}", body="and {{DATA}} and {{icon:x}}"))])
    assert "Uses {{BODY}}" in page.html and "and {{DATA}} and {{icon:x}}" in page.html and page.html.count('id="data"') == 1


def test_every_placeholder_of_the_template_is_filled_in_a_built_page(build):
    """test_icons.py checks the {{icon:x}} ones; this is the same for the others, on a page whose text says nothing of the kind."""
    asked = set(re.findall(r"\{\{(icon:[a-z0-9-]+|[A-Z_]+)\}\}", TEMPLATE.read_text(encoding="utf-8")))
    assert asked == set(NAMES)                                  # the list at the top is the template's list
    assert not re.search(r"\{\{[\w:-]+\}\}", build(NOW).html)


def test_a_placeholder_nobody_fills_is_an_error_not_a_page_with_a_hole():
    with pytest.raises(KeyError, match="NOPE"):
        fill("a {{NOPE}} b", {"DATA": "x"})


def test_a_value_is_put_in_once_and_never_read_again():
    assert fill("{{DATA}}|{{DATA}}", {"DATA": "{{DATA}} <"}) == "{{DATA}} <|{{DATA}} <"
    assert fill("{{BODY}} {{DATA}}", {"BODY": "{{DATA}}", "DATA": "{{BODY}}"}) == "{{DATA}} {{BODY}}"
    assert fill("{{icon:check}}", {}).startswith('<svg class="ti ti-check"')
    assert fill("{{icon:check}}", {}) == render.svg_icon("check")
    assert fill("{x} {{ y }} {{lower}} {{icon:}}", {}) == "{x} {{ y }} {{lower}} {{icon:}}"             # only the template's own shape


SPOILERS = ["<!--<script>", "</script><script>alert(1)</script>", "<!-- -->", "a <script> b"]


def data_blob(html: str) -> str:
    return re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S).group(1)


def test_the_data_blob_holds_no_less_than_sign_so_no_title_can_end_or_confuse_the_block(build):
    """"</script>" ends the block, and "<!--<script>" makes the browser look for a second "</script>" (the page's own script is
    then part of the data and never runs). Every "<" is written \\u003c: still the same JSON."""
    planner = [item(i + 1, 1001, t, pt(f"2026-10-0{2 + i} 23:59")) for i, t in enumerate(SPOILERS)]
    page = build(NOW, FakeCanvas(planner=planner))
    blob = data_blob(page.html)
    assert "<" not in blob and "\\u003c!--\\u003cscript>" in blob
    assert sorted(t["title"] for t in page.data["tasks"] if t["title"] in SPOILERS) == sorted(SPOILERS)
    assert page.html.count("</script>") == page.html.count("<script")                # every script the template has, and no more


@needs_chrome
@pytest.mark.parametrize("title", SPOILERS[:2])
def test_a_title_that_opens_a_comment_does_not_stop_the_page_script(build, tmp_path, title):
    """The proof in a browser, one title at a time (a second one that says "-->" would close the comment again): the page's own
    script runs, and the title is read back out of the data."""
    got = run_page(build(NOW, FakeCanvas(planner=[item(1, 1001, title, pt("2026-10-02 23:59"))])), tmp_path, NOW,
                   "({fn: typeof whatsNew, data: JSON.parse(document.getElementById('data').textContent).tasks.map(function (t) { return t.title; })})")
    assert got["fn"] == "function" and title in got["data"]


ATTRIBUTE_BREAKER = 'x" onfocus="alert(1)" data-x="<b>&amp;'


def test_a_task_id_cannot_open_an_attribute_in_the_row(build):
    """The id of a task is Canvas's (or the config's platform name) and ends up in two attributes: the row's data-id and the tick
    box's data-key, which is what the device stores the tick under. With esc() missing from either, the quote ends the attribute and
    "onfocus" is a live handler on the page (two mutants that did exactly that survived 68 tests)."""
    page = build(NOW, FakeCanvas(planner=[item(ATTRIBUTE_BREAKER, 1001, "Essay", pt("2026-10-10 23:59"))]), config=PLAIN)   # no weekly homework rows
    tid = f"canvas-assignment-{ATTRIBUTE_BREAKER}"
    live = Live()
    live.feed(page.html)
    assert not [t for t in live.tags if "onfocus" in t[1] or "data-x" in t[1]], "the id opened an attribute"
    assert [a["data-id"] for _, a in live.tags if "data-id" in a] == [tid] and [a["data-key"] for _, a in live.tags if "data-key" in a] == [tid]
    assert f'data-id="{tid}"' not in page.html and f'data-key="{tid}"' not in page.html                       # not written raw
    assert page.data["state"]["tasks"][tid]["title"] == "Essay"                                                # and the id itself is unchanged
