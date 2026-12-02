"""purrfessor — command line. 命令行。

  purrfessor init             one-time setup in your copy of the template (asks a few questions, sets GitHub secrets)
                              一次性配置：回答几个问题，自动设置 GitHub Secrets、开启 Pages、触发第一次部署
  purrfessor build ...        build the page (same as python -m purrfessor.build)
  purrfessor config-upload    after editing purrfessor.toml: check it, upload it as the PURRFESSOR_CONFIG secret and redeploy
  purrfessor image FILE       check a picture and print the text to paste into purrfessor.toml, and how much room is left
                              检查一张图片，打印可以贴进 purrfessor.toml 的文字，并告诉你配置还剩多少空间
  purrfessor snapshot ...     used by the workflow (fetch / add)
  purrfessor lock-args        used by the workflow: Staticrypt password-page texts in the configured language
  purrfessor ci-env ...       used by the workflow: where the page goes ([site] path) and the Staticrypt salt
  purrfessor vendor ...       used by the workflow: fetch Tabler and FullCalendar onto the site (fetch / check)

Secrets are read with getpass (never echoed) and handed to `gh secret set` on stdin. 口令和 token 不回显，经 stdin 交给 gh。
Running init again keeps the secrets you already set (press Enter). 再次运行 init 时，已设置的 secret 回车即可保留。
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import picture_card, pictures, themes
from .config import PKG, load, presets
from .pictures import SECRET_LIMIT

CONFIG = Path("purrfessor.toml")
EXAMPLE = PKG / "templates" / "purrfessor.example.toml"
KEEP = " (already set — Enter keeps it / 已设置，回车保留)"
SHORT_PASSWORD = 14      # Staticrypt's own line: below this it asks "use the shorter password anyway? [y/N]" (deploy.yml passes --short)


def ask(prompt: str, default: str = "") -> str:
    got = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return got or default


def gh(*args: str, stdin: str | None = None, check: bool = True) -> str:
    """Run gh. What goes in is sent as UTF-8 bytes: text mode would write every line break as the OS's own (CRLF on Windows), so the secret
    that arrived would be longer than the number of bytes the preflight counted. 送进去的是 UTF-8 字节：文本模式在 Windows 上会把每个换行写成 CRLF，
    上传的 secret 就会比预检查数的字节数多。"""
    r = subprocess.run(["gh", *args], input=None if stdin is None else stdin.encode("utf-8"), capture_output=True)
    if check and r.returncode != 0:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {r.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return r.stdout.decode("utf-8", "replace").strip()


def gh_ok(*args: str) -> bool:
    return subprocess.run(["gh", *args], capture_output=True, text=True).returncode == 0


def canvas_whoami(base: str, token: str) -> str | None:
    req = urllib.request.Request(f"{base.rstrip('/')}/api/v1/users/self", headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r).get("name")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def your_repo() -> str:
    """owner/name of your copy, from the `origin` remote. (gh's own default prefers a remote named `upstream`,
    which is the template once you pull framework updates.) Never the template itself.
    你的仓库：取自 origin 远程（gh 默认会优先用名为 upstream 的远程，也就是模板本身）。"""
    url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url)
    repo = m.group(1) if m else gh("repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", check=False)
    if not repo:
        raise SystemExit("Run this inside your copy of the Purrfessor template (a GitHub repo).\n"
                         "请在你用模板创建的 GitHub 仓库目录里运行。")
    if gh("api", f"repos/{repo}", "--jq", ".is_template", check=False) == "true":
        raise SystemExit(f"{repo} is a template. Run this in your own copy (Use this template → Create a new repository).\n"
                         "这是模板仓库本身，请在你用模板创建的仓库里运行。")
    return repo


def set_secret(repo: str, name: str, value: str) -> None:
    gh("secret", "set", name, "-R", repo, stdin=value)
    print(f"  ✓ secret {name}")


def init() -> None:
    if not shutil.which("gh"):
        raise SystemExit("Please install the GitHub CLI (https://cli.github.com) and run `gh auth login` first.\n"
                         "请先安装 GitHub CLI 并登录（gh auth login）。")
    repo = your_repo()
    print(f"🧙🐱 Purrfessor · 喵教授 — setting up {repo}\n")

    if CONFIG.exists() and ask(f"Use the existing {CONFIG}? / 使用现有的 {CONFIG}？ (Y/n)", "y").lower() != "n":
        S = load(CONFIG)
        preset, base = S.preset, S.canvas_url
        print(f"  ✓ {S.school} · {S.language} · {S.name}")
    else:
        preset, base = write_config()

    existing = set(gh("secret", "list", "-R", repo, "--json", "name", "-q", ".[].name", check=False).split())
    while True:
        token = getpass.getpass("Canvas token (Account → Settings → New Access Token; hidden / 不显示)"
                                + (KEEP if "CANVAS_TOKEN" in existing else "") + ": ").strip()
        if not token and "CANVAS_TOKEN" in existing:
            print("  ✓ keeping the current Canvas token / 保留现有 token")
            break
        who = canvas_whoami(base, token) if token else None
        if who:
            print(f"  ✓ Canvas: {who}")
            break
        print("  ✗ That token doesn't work with this Canvas. Try again. / token 不可用，请重试。")
    while True:
        pw = getpass.getpass("Site password / 网站口令 (hidden / 不显示)" + (KEEP if "SITE_PASSWORD" in existing else "") + ": ")
        if not pw and "SITE_PASSWORD" in existing:
            print("  ✓ keeping the current password / 保留现有口令")
            break
        if pw and pw == getpass.getpass("Again / 再输一次: "):
            break
        print("  ✗ Didn't match. / 两次不一致。")
    if pw and len(pw) < SHORT_PASSWORD:       # said here, in your own terminal: a deploy log would be public if the repo is
        print(f"  ! That password has fewer than {SHORT_PASSWORD} characters. The page and its 30 snapshots are public files, so\n"
              "    anyone can try passwords on them offline, and the password is all that protects them. A longer one (a few\n"
              "    random words) is much safer; run `purrfessor init` again to change it. It works as it is.\n"
              f"    口令不到 {SHORT_PASSWORD} 个字符。页面和 30 份快照都是公开文件，任何人都可以离线试口令，口令是唯一的防线：\n"
              "    用更长的（几个随机单词）安全得多，想换就再运行一次 `purrfessor init`。现在这个也能用。")
    gemini = getpass.getpass("Gemini API key (optional / 可选; hidden)"
                             + (KEEP if "GEMINI_API_KEY" in existing else " (Enter to skip / 回车跳过)") + ": ").strip()

    if token:
        set_secret(repo, "CANVAS_TOKEN", token)
    if pw:
        set_secret(repo, "SITE_PASSWORD", pw)
    if gemini:
        set_secret(repo, "GEMINI_API_KEY", gemini)
    set_secret(repo, "PURRFESSOR_CONFIG", CONFIG.read_text(encoding="utf-8"))
    gh("variable", "set", "PURRFESSOR_ENABLED", "-R", repo, "--body", "true")
    print("  ✓ variable PURRFESSOR_ENABLED=true")
    pages = f"repos/{repo}/pages"
    if gh("api", pages, "--jq", ".build_type", check=False) == "workflow" or \
            gh_ok("api", "-X", "POST", pages, "-f", "build_type=workflow") or \
            gh_ok("api", "-X", "PUT", pages, "-f", "build_type=workflow"):
        print("  ✓ GitHub Pages → GitHub Actions")
    else:
        print(f"  ! Please enable Pages by hand: https://github.com/{repo}/settings/pages → Source: GitHub Actions\n"
              "    请手动开启：Settings → Pages → Source 选 GitHub Actions")

    gh("workflow", "run", "deploy.yml", "-R", repo, check=False)
    print("  ✓ deploy started (takes ~3 min) / 已触发部署（约 3 分钟）")
    S = load(CONFIG)
    if preset == "generic" and not (S.term.get("week1_monday") and S.classes):
        print("\n  ! Set [term] week1_monday / last_class_day and your [[classes]] in purrfessor.toml,\n"
              "    then run `purrfessor config-upload`. / 请在 purrfessor.toml 里填写学期日期和课表，再运行 config-upload。")
    owner, _, rest = repo.partition("/")
    print(f"\nYour page / 你的页面: https://{owner.lower()}.github.io/{rest}/{S.page_path}  🎉")


def write_config() -> tuple[str, str]:
    """Ask for preset, school, language and name; write purrfessor.toml from the example. → (preset, Canvas URL)"""
    names = presets()
    print("School presets / 学校预设: " + ", ".join(names) + "  (generic = any Canvas school / 其他 Canvas 学校)")
    preset = ask("Preset / 预设", "ucr" if "ucr" in names else "generic")
    school = {}
    if preset == "generic":
        school = {"name": ask("School name / 学校名称", "My School"),
                  "canvas_url": ask("Canvas URL (e.g. https://canvas.myschool.edu)"),
                  "timezone": ask("Time zone / 时区", "America/New_York")}
    language = ask("Language / 语言 (zh = 中文, en = English)", "zh").lower()
    language = language if language in ("zh", "en") else "en"
    name = ask("Your name on the page / 页面上显示的名字", "Me")
    text = EXAMPLE.read_text(encoding="utf-8")
    text = (text.replace('preset = "ucr"', f'preset = "{preset}"').replace('language = "zh"', f'language = "{language}"')
                .replace('name = "Alex"', f'name = "{name}"'))
    if school:
        text += "\n[school]\n" + "".join(f'{k} = "{v}"\n' for k, v in school.items())
    CONFIG.write_text(text, encoding="utf-8")
    print(f"  ✓ wrote {CONFIG} (private — git-ignored / 私密，不进仓库)")
    return preset, school.get("canvas_url") or _preset_canvas(preset)


def _preset_canvas(preset: str) -> str:
    import tomllib
    with open(PKG / "presets" / f"{preset}.toml", "rb") as f:
        return tomllib.load(f).get("school", {}).get("canvas_url", "")


SECRET_STOP = 49_152     # 48 KiB: over this GitHub refuses the secret even if "48 KB" means 1,024 bytes
SECRET_CLOSE = 44_000    # from here on a few more words in the config can be too many


def preflight(path: Path, text: str) -> None:
    """What `config-upload` checks before it asks GitHub for anything: the file is valid TOML (a syntax error used to be uploaded and then
    fail the deploy, which reads the secret unguarded), it fits in a secret, and the settings of the page can be read. A problem with the
    page's themes or picture card is shown and does not stop the upload: the page says it too, and still builds.
    上传前先检查：是不是合法的 TOML（以前写错了也会上传，然后部署失败）、放不放得进 secret、页面的设置读不读得了。主题或图片卡片的问题只提示，不阻止上传。"""
    import tomllib

    from .i18n import T
    try:
        tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"{path} is not valid TOML, so nothing was uploaded: {e}\n"
                         f"{path} 的写法有误，所以没有上传：{e}") from None
    size = len(text.encode("utf-8"))
    if size > SECRET_STOP:
        raise SystemExit(f"{path} is {size:,} bytes: a GitHub secret holds at most 48 KB (48,000 or 49,152 bytes, GitHub does not say which). "
                         f"Nothing was uploaded; make the pictures smaller (`purrfessor image` says how much each costs).\n"
                         f"{path} 有 {size:,} 字节，GitHub secret 最多 48 KB。没有上传；请把图片弄小一点（`purrfessor image` 会告诉你每张要占多少）。")
    if size > SECRET_LIMIT:
        print(f"  ! {path} is {size:,} bytes, over 48,000: GitHub may refuse the secret. / 超过 48,000 字节，GitHub 可能不接受。")
    elif size > SECRET_CLOSE:
        print(f"  ! {path} is {size:,} bytes: close to the 48 KB limit of a secret. / 已接近 48 KB 的上限。")
    try:
        S = load(path)
    except Exception as e:  # noqa: BLE001 - the deploy would fail on it too: better here
        raise SystemExit(f"{path} cannot be read ({type(e).__name__}: {e}), so nothing was uploaded.\n{path} 读不了，所以没有上传。") from None
    t = T(S.language)
    look = themes.prepare(S, t)
    card = picture_card.prepare(S, t, look)
    print(f"  · look: {look.log} · picture card: {card.log}")                  # counts only: the person sees the card is limited as meant before uploading
    for problem in look.problems + card.problems:
        print(f"  ! {problem}")


def config_upload() -> None:
    text = CONFIG.read_text(encoding="utf-8")
    preflight(CONFIG, text)
    repo = your_repo()
    set_secret(repo, "PURRFESSOR_CONFIG", text)
    gh("workflow", "run", "deploy.yml", "-R", repo)
    print("  ✓ redeploy started / 已触发重新部署")


def paste_block(uri: str, wrap: int = 76) -> str:
    """`image = "..."` as a TOML multi-line string whose lines end in a backslash: the editor never shows a 40,000-character line, and
    TOML joins the lines again (a line-ending backslash drops the line break and the spaces after it)."""
    wrap = max(wrap, 8)
    parts = [uri[i:i + wrap] for i in range(0, len(uri), wrap)]
    return 'image = """\\\n' + "\\\n".join(parts) + '"""\n'


def image(argv: list[str]) -> int:
    """purrfessor image FILE: what a picture is, what it costs in the config's secret, and the text to paste. Exit 0 = fine, 1 = usable but
    the config would be over 48,000 bytes, 2 = not a usable picture. It cannot make a picture smaller (no image library, and the page
    never resizes): it says so.
    检查一张图片：是什么、在配置 secret 里占多少、可以贴进去的文字。退出码 0 = 可以，1 = 图片能用但配置会超过 48,000 字节，2 = 不能用。
    它不能把图片缩小（没有图像库，页面也不缩放），会直接说明。"""
    ap = argparse.ArgumentParser(prog="purrfessor image", description=image.__doc__.split("\n\n")[0])
    ap.add_argument("file", help="a PNG, JPEG, WebP, GIF or SVG picture")
    ap.add_argument("--config", default=str(CONFIG), help="your purrfessor.toml, to say how much of the secret is left (default: ./purrfessor.toml)")
    ap.add_argument("--out", help="write the text to paste to this file (UTF-8) instead of printing it")
    ap.add_argument("--wrap", type=int, default=76, help="characters per line of the text to paste (default 76)")
    args = ap.parse_args(argv)
    path = Path(args.file)
    try:
        if path.stat().st_size > pictures.MAX_BYTES:
            raise pictures.PictureError("big")
        with open(path, "rb") as f:
            data = f.read(pictures.MAX_BYTES + 1)
        pic = pictures.check(data)
    except OSError:
        print(f"Cannot read {path}. / 读不了 {path}。")
        return 2
    except pictures.PictureError as e:
        why = {"big": f"it is bigger than {pictures.MAX_BYTES // 1000} KB, more than a page should carry / 超过 {pictures.MAX_BYTES // 1000} KB，页面不该带这么大的图",
               "type": "it is not a PNG, JPEG, WebP, GIF or SVG picture / 不是 PNG、JPEG、WebP、GIF 或 SVG 图片",
               "pixels": "its header claims more than 4096 pixels a side or 4 million pixels / 文件头声称的尺寸超过 4096 像素或 400 万像素",
               "broken": "its size cannot be read, the file may be damaged / 读不出尺寸，文件可能已损坏",
               "empty": "the file is empty / 文件是空的"}.get(e.code, "it cannot be used / 不能用")
        print(f"{path}: {why}")
        return 2
    block = paste_block(pic.uri, args.wrap)
    shown = pictures.display_cap(pic, pictures.MAX_FACTOR)
    height = round(pic.height * shown / pic.width)
    now = Path(args.config).stat().st_size if Path(args.config).is_file() else None
    print(f"{path.name}: {pic.kind.upper()}, {pic.width} x {pic.height} pixels, {len(pic.data):,} bytes. / "
          f"{pic.kind.upper()}，{pic.width} x {pic.height} 像素，{len(pic.data):,} 字节。")
    print(f"As text in the config it is {len(block):,} characters (base64 makes bytes a third longer). / 写进配置是 {len(block):,} 个字符（base64 会让体积大三分之一）。")
    print(f"The page draws it at most {shown} x {height} pixels (twice its own, never taller than {pictures.MAX_HEIGHT}). / 页面里最多显示 {shown} x {height} 像素（原图的两倍，不会高过 {pictures.MAX_HEIGHT}）。")
    code = 0
    if now is not None:
        total = now + len(block)
        left = SECRET_LIMIT - total
        print(f"{args.config} has {now:,} bytes; with this picture {total:,} of the {SECRET_LIMIT:,} a secret holds: "
              + (f"{left:,} left." if left >= 0 else f"{-left:,} too many.") + " / "
              + f"{args.config} 现有 {now:,} 字节，加上这张图是 {total:,}，secret 最多 {SECRET_LIMIT:,}：" + (f"还剩 {left:,}。" if left >= 0 else f"超出 {-left:,}。"))
        code = 1 if left < 0 else 0
    else:
        print(f"A GitHub secret holds {SECRET_LIMIT:,} bytes in all, and a config is usually 3,000 to 6,000. / GitHub secret 一共最多 {SECRET_LIMIT:,} 字节，一份配置通常 3,000 到 6,000。")
    print("GitHub says \"48 KB\" and not whether that is 1,000 or 1,024 bytes a KB: this counts the smaller. / GitHub 只说 48 KB，没说一 KB 是 1,000 还是 1,024 字节：这里按小的算。")
    if len(pic.data) > 10_000:
        print("This command cannot make a picture smaller. The sizes of the system do: macOS `sips -s format jpeg -s formatOptions 70 -Z 300 in.png --out out.jpg`; "
              "Windows 11: open it in Photos or Paint, Resize, save as JPEG. A picture 100 to 300 pixels wide is plenty. / "
              "这个命令不能缩小图片，系统自带的工具可以：macOS 用 `sips -s format jpeg -s formatOptions 70 -Z 300 in.png --out out.jpg`；"
              "Windows 11 用照片或画图，调整大小，另存为 JPEG。宽 100 到 300 像素就够了。")
    if args.out:
        Path(args.out).write_text(block, encoding="utf-8")
        print(f"Wrote the text to paste to {args.out} (UTF-8). / 已把要贴的文字写进 {args.out}（UTF-8）。")
    else:
        print("\nPaste this where the picture goes (for example under [picture_card.before]). / 把下面的文字贴到放图片的地方（比如 [picture_card.before] 下面）：\n")
        print(block, end="")
    return code


def lock_args(argv: list[str]) -> None:
    """One Staticrypt argument per line, for `mapfile -t ARGS < <(purrfessor lock-args)` in the workflow."""
    from .i18n import T
    path = argv[argv.index("--config") + 1] if "--config" in argv else CONFIG
    S = load(path)
    t = T(S.language)
    for flag, key in [("--template-title", "lock_title"), ("--template-instructions", "lock_instructions"),
                      ("--template-button", "lock_button"), ("--template-placeholder", "lock_placeholder"),
                      ("--template-remember", "lock_remember"), ("--template-error", "lock_error")]:
        print(flag)
        print(t(key, name=S.name))
    print("--template-color-primary")
    print("#2f6fd6")


def site_salt(repo_id: str, config: Path = Path(".staticrypt.json")) -> str:
    """The Staticrypt salt. Normally a hash of the repo id: stable across updates (so "remember me" keeps working)
    and different for every copy. A committed .staticrypt.json wins, so a site moved over from plain Staticrypt keeps
    its salt: old snapshots still decrypt and nobody has to log in again.
    盐：通常是仓库 id 的哈希；如果仓库里有 .staticrypt.json（从已有的 Staticrypt 网站迁移过来），就沿用它的盐。"""
    if config.exists():
        salt = str(json.loads(config.read_text(encoding="utf-8")).get("salt", ""))
        if re.fullmatch(r"[0-9a-f]{32}", salt):
            return salt
    return hashlib.sha256(f"purrfessor-{repo_id}".encode()).hexdigest()[:32]


def ci_env(argv: list[str]) -> None:
    """KEY=value lines for $GITHUB_ENV. PAGE is "" (site root) or "today/" ([site] path); ARCHIVE_BASE and VENDOR_BASE are
    the absolute paths of the snapshots and of the front-end files, under the site's own path ("/repo/today/archive/")."""
    ap = argparse.ArgumentParser(prog="purrfessor ci-env")
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--base-url", required=True, help="the Pages URL, from actions/configure-pages")
    ap.add_argument("--repo-id", required=True)
    args = ap.parse_args(argv)
    S = load(args.config)
    page, base = S.page_path, args.base_url.rstrip("/")
    root = urllib.parse.urlparse(base).path.rstrip("/")
    if not page and Path("site/index.html").exists():
        print("::warning::site/index.html is replaced by the dashboard; set [site] path to keep both", file=sys.stderr)
    print(f"SALT={site_salt(args.repo_id)}")
    print(f"PAGE={page}")
    print(f"PAGE_URL={base}/{page}")
    print(f"ARCHIVE_BASE={root}/{page}archive/")
    print(f"VENDOR_BASE={root}/{page}vendor/")           # absolute, like ARCHIVE_BASE: the snapshots are one folder deeper
    print(f"HOME_URL={root + '/' if S.site.get('home') else ''}")


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    cmd, rest = (argv[0], argv[1:]) if argv else ("help", [])
    if cmd == "init":
        try:
            init()
        except (EOFError, KeyboardInterrupt):
            raise SystemExit("\nCancelled. / 已取消。") from None
    elif cmd == "build":
        from .build import main as build
        build(rest)
    elif cmd == "config-upload":
        config_upload()
    elif cmd == "image":
        code = image(rest)
        if code:
            raise SystemExit(code)
    elif cmd == "lock-args":
        lock_args(rest)
    elif cmd == "ci-env":
        ci_env(rest)
    elif cmd == "snapshot":
        from .snapshot import cli as snapshot
        snapshot(rest)
    elif cmd == "vendor":
        from .vendor import cli as vendor
        vendor(rest)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
