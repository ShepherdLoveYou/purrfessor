"""The front-end files the page loads (Tabler's CSS, FullCalendar with its theme and language): which ones, from where, and how
to put them on the site itself. 页面用到的前端文件（Tabler 样式、FullCalendar 及其主题和语言包）：用哪些、从哪里来、怎样放到网站上。

  purrfessor vendor fetch --out _site/today/vendor     in the workflow: npm pack the pinned packages, keep only the files below
  purrfessor vendor check --out DIR --page FILE --base /repo/today/vendor/      every file the built page links to is there

Two ways to serve them. Without `--vendor-base` the page links to the pinned jsDelivr URLs (a local run, the tests). With it
(the workflow sets it) the page links to the same files on its own site, as absolute paths: a snapshot page is one folder
deeper than the page, so a relative path would be right for one of them only. The files are fetched at deploy time, not
committed: the workflow fails when one is missing, so a page is never published without its styles.
不加 `--vendor-base` 时页面链接到钉死版本的 jsDelivr（本地运行、测试用）；加了（工作流会加）就链接到本站同样的文件，写成绝对路径：
历史快照比页面深一层，相对路径只能对其中一个。文件在部署时下载、不提交进仓库；缺一个工作流就失败，不会发布没有样式的页面。

To upgrade: change a version here (the one place; Dependabot cannot see it), then look at the page. A new version is a new
folder, so the snapshots made before the change (up to 30 days of them) still point at a folder that is no longer published:
they lose their styles, not their content, until they age out (README, "The trade-off"). Standard library only.
升级：改这里的版本号（只有这一处，Dependabot 看不到），然后看一眼页面。新版本是新文件夹：改动之前生成的历史快照（最多 30 天）
还指向不再发布的旧文件夹，它们会没有样式、但内容都在，直到过期（README 的 "The trade-off"）。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

CDN = "https://cdn.jsdelivr.net/npm/"
# Does what jsDelivr does for a `.min.js` URL: FullCalendar's npm package has no minified file (all/global.js is 864 KB, the
# minified one 326 KB), so the workflow minifies it. Pinned like the packages; terser keeps the `/*! … */` licence banner.
# jsDelivr 对 `.min.js` 会现场压缩；FullCalendar 的 npm 包里没有压缩版（864 KB，压缩后 326 KB），所以工作流自己压缩。
TERSER = "terser@5.51.2"
TRIES = 3                  # `npm pack` and the minifier download from npm first: one hiccup there must not cost a deploy


@dataclass(frozen=True)
class Package:
    key: str                 # the folder under vendor/ is "<key>-<version>": a new version never serves the old file
    npm: str
    version: str
    files: tuple[str, ...]   # what the page needs from the package, by its path in the package
    notice: str = ""         # the package's licence file, published beside its files (Tabler's CSS carries its own banner)

    @property
    def folder(self) -> str:
        return f"{self.key}-{self.version}"


FULLCALENDAR = "7.1.0"
PACKAGES = (
    Package("tabler", "@tabler/core", "1.7.5", ("dist/css/tabler.min.css",)),
    Package("fullcalendar", "fullcalendar", FULLCALENDAR,
            ("skeleton.css", "themes/forma/theme.css", "themes/forma/palettes/blue.css", "all/global.min.js",
             "themes/forma/global.min.js", "locales/zh-cn/global.js"), notice="LICENSE.md"),
)
BY_KEY = {p.key: p for p in PACKAGES}


class VendorError(RuntimeError):
    """Something the workflow must stop for (it prints the message as an error annotation)."""


def url(key: str, file: str, base: str = "") -> str:
    """Where the page gets `file` of package `key`: the pinned jsDelivr URL, or `base` + the folder on the site. A file that is not
    in the table above is a KeyError at build time: the workflow would not fetch it, and the page would be unstyled."""
    pkg = BY_KEY[key]
    if file not in pkg.files:
        raise KeyError(f"{key} {pkg.version}: {file!r} is not in vendor.PACKAGES, so the workflow would not publish it")
    return f"{base.rstrip('/')}/{pkg.folder}/{file}" if base else f"{CDN}{pkg.npm}@{pkg.version}/{file}"


def locale_file(locale: str) -> str | None:
    """FullCalendar's language file for a UI locale ("zh-cn"); English is built in."""
    return None if locale == "en" else f"locales/{locale}/global.js"


def head_tags(locale: str, base: str = "") -> str:
    """The stylesheets and scripts for the page's <head>. The scripts are deferred: the page's own script runs first and the
    countdowns, ticks and counters never wait for a file; it starts the calendar when FullCalendar and its theme have arrived
    (or shows this week as a list when they have not: without the theme the calendar is raw buttons and columns). `data-fc`
    says which script is which, for that decision. 页面 <head> 里的样式表和脚本；脚本 defer，页面自己的脚本不等它们；
    `data-fc` 标明哪个脚本是哪个：日历要 FullCalendar 和它的主题都到了才画，缺主题的日历只是一堆没样式的按钮和文字。"""
    fc = lambda f: url("fullcalendar", f, base)  # noqa: E731
    tags = [f'<link rel="stylesheet" href="{url("tabler", "dist/css/tabler.min.css", base)}">',
            f'<link rel="stylesheet" href="{fc("skeleton.css")}">',
            f'<link rel="stylesheet" href="{fc("themes/forma/theme.css")}">',
            f'<link rel="stylesheet" href="{fc("themes/forma/palettes/blue.css")}">',
            f'<script defer src="{fc("all/global.min.js")}" data-fc="core"></script>',
            f'<script defer src="{fc("themes/forma/global.min.js")}" data-fc="theme"></script>']
    if locale_file(locale):
        tags.append(f'<script defer src="{fc(locale_file(locale))}" data-fc="locale"></script>')
    return "\n".join(tags)


def all_urls(base: str = "") -> list[str]:
    return [url(p.key, f, base) for p in PACKAGES for f in p.files]


# ---------------------------------------------------------------- fetch

def pack(pkg: Package, dest: Path, npm: str = "npm", sleep=time.sleep) -> Path:
    """`npm pack` the pinned version into dest → the .tgz (npm checks it against the registry's integrity hash)."""
    for attempt in range(1, TRIES + 1):
        done = subprocess.run([npm, "pack", f"{pkg.npm}@{pkg.version}", "--pack-destination", str(dest), "--silent"],
                              capture_output=True, text=True, cwd=dest)
        if done.returncode == 0 and done.stdout.strip():
            tarball = dest / done.stdout.strip().splitlines()[-1]
            if tarball.is_file():
                return tarball
        if attempt == TRIES:
            raise VendorError(f"npm pack {pkg.npm}@{pkg.version} failed {TRIES} times: " + (done.stderr or done.stdout).strip()[-300:])
        sleep(attempt * 5)
    raise AssertionError("unreachable")


def minify(source: bytes, npx: str = "npx", sleep=time.sleep) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in.js", Path(tmp) / "out.js"
        src.write_bytes(source)
        for attempt in range(1, TRIES + 1):
            done = subprocess.run([npx, "--yes", TERSER, str(src), "--compress", "--mangle", "-o", str(out)],
                                  capture_output=True, text=True)
            if done.returncode == 0 and out.is_file() and out.stat().st_size:
                break
            if attempt == TRIES:
                raise VendorError(f"{TERSER} failed {TRIES} times: " + (done.stderr or done.stdout).strip()[-300:])
            sleep(attempt * 5)
        result = out.read_bytes()
    if len(result) >= len(source):
        raise VendorError(f"{TERSER} made the file no smaller ({len(source)} → {len(result)} bytes)")
    return result


def extract(pkg: Package, tarball: Path, dest: Path, npx: str = "npx", sleep=time.sleep) -> None:
    """The files the page needs, and nothing else of the package, into dest/<key>-<version>/. A `.min.js` the package does not
    have is made from the plain `.js`. Only exact names from the table are read, so nothing in the archive can write elsewhere."""
    with tarfile.open(tarball) as tar:
        def member(name: str) -> bytes | None:
            try:
                m = tar.getmember(f"package/{name}")
            except KeyError:
                return None
            f = tar.extractfile(m) if m.isfile() else None
            return f.read() if f else None
        for name in (*pkg.files, *([pkg.notice] if pkg.notice else [])):
            data = member(name)
            if data is None and name.endswith(".min.js"):
                plain = member(name[:-len(".min.js")] + ".js")
                data = minify(plain, npx, sleep) if plain else None
            if not data:
                raise VendorError(f"{pkg.npm}@{pkg.version} has no usable {name}")
            target = dest / pkg.folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def missing(out: Path) -> list[str]:
    """The files of the table that are not in `out`, or are empty."""
    return [f"{p.folder}/{f}" for p in PACKAGES for f in (*p.files, *([p.notice] if p.notice else []))
            if not (out / p.folder / f).is_file() or (out / p.folder / f).stat().st_size == 0]


def fetch(out: Path, npm: str = "npm", npx: str = "npx", sleep=time.sleep) -> list[str]:
    """npm pack every package, put its files into `out`, and check that all of them are there. → the files, relative to out."""
    with tempfile.TemporaryDirectory() as tmp:
        for pkg in PACKAGES:
            extract(pkg, pack(pkg, Path(tmp), npm, sleep), out, npx, sleep)
    absent = missing(out)
    if absent:
        raise VendorError("missing or empty after the fetch: " + ", ".join(absent))
    return sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())


def check_page(html: str, base: str, out: Path) -> list[str]:
    """Every file a built page links to under `base` is in `out` and not empty; the page does not link to jsDelivr (the base was
    lost on the way) and links to at least one file of ours. → the files it links to."""
    if re.search(r'<(?:link|script)\b[^>]*\b(?:href|src)="https://cdn\.jsdelivr\.net/', html):
        raise VendorError("the page still links to jsDelivr: --vendor-base did not reach the build")
    base = base.rstrip("/") + "/"
    linked = re.findall(rf'<(?:link|script)\b[^>]*\b(?:href|src)="({re.escape(base)}[^"#?]+)"', html)
    if not linked:
        raise VendorError(f"the page links to no file under {base}")
    bad = [u for u in linked if not (out / u[len(base):]).is_file() or (out / u[len(base):]).stat().st_size == 0]
    if bad:
        raise VendorError("the page links to files that are not on the site (or are empty): " + ", ".join(bad))
    return linked


def cli(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="purrfessor vendor", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="npm pack the pinned packages and keep the files the page needs")
    f.add_argument("--out", required=True, type=Path, help="e.g. _site/today/vendor")
    c = sub.add_parser("check", help="fail when a file is missing, or the built page links to one that is")
    c.add_argument("--out", required=True, type=Path)
    c.add_argument("--page", type=Path, help="the built page: every file it links to under --base must be in --out")
    c.add_argument("--base", help="the --vendor-base the page was built with")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "fetch":
            files = fetch(args.out)
            print(f"fetched {len(files)} files into {args.out}:")
            for name in files:
                print(f"  {name}  {(args.out / name).stat().st_size:,} bytes")
        else:
            absent = missing(args.out)
            if absent:
                raise VendorError("missing or empty: " + ", ".join(absent))
            if args.page:
                if not args.base:
                    ap.error("--page needs --base")
                linked = check_page(args.page.read_text(encoding="utf-8"), args.base, args.out)
                print(f"the page links to {len(linked)} files, all on the site")
            else:
                print(f"all {sum(len(p.files) for p in PACKAGES)} files are in {args.out}")
    except VendorError as e:
        print(f"::error::{e}", file=sys.stderr)
        raise SystemExit(1) from None
