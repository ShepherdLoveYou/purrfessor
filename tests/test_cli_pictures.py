"""`purrfessor image FILE` (a picture's type, size and cost in the config's secret, and the text to paste) and what `config-upload` checks before it
asks GitHub for anything. gh is faked, as in test_cli.py. 命令 `purrfessor image`，以及 `config-upload` 在联系 GitHub 之前做的检查。"""
from __future__ import annotations

import tomllib

import pytest
from pics import gif, jpeg, png, png_header, svg, uri, webp
from test_cli import FakeGH

from purrfessor import cli, pictures

FILES = {"png": (png(100, 150), "PNG", (100, 150)), "jpeg": (jpeg(300, 200), "JPEG", (300, 200)), "gif": (gif(40, 30), "GIF", (40, 30)),
         "webp": (webp("VP8X", 120, 90), "WEBP", (120, 90)), "svg": (svg(64, 48), "SVG", (64, 48))}


NO_CONFIG = "no-such-folder/purrfessor.toml"


def run(args, capsys, code=0):
    """`purrfessor image` reads ./purrfessor.toml to say how much of the secret is left, so without --config the result would depend on the
    config of whoever runs the tests: a big real config (a copy with pictures in it) made a 12 KB picture "too many" and the exit code 1.
    A config that is not there is skipped by the command, so every call that names none gets this one.
    不带 --config 时命令会读运行目录里的 purrfessor.toml 来算"还剩多少"，结果就取决于运行测试的人的配置：真配置很大时（已经放了图片的副本），
    12 KB 的图片会"超出"、退出码变成 1。指向一个不存在的配置，命令会跳过这一部分，所以没写 --config 的调用都用它。"""
    args = [str(a) for a in args]
    if "--config" not in args:
        args += ["--config", NO_CONFIG]
    if code:
        with pytest.raises(SystemExit) as e:
            cli.main(["image", *args])
        assert e.value.code == code
    else:
        cli.main(["image", *args])
    return capsys.readouterr().out


def block_of(out: str) -> str:
    return out[out.index('image = """'):]


@pytest.mark.parametrize("kind", list(FILES))
def test_a_picture_is_described_with_its_type_size_cost_and_the_biggest_it_is_drawn(tmp_path, capsys, kind):
    data, name, (w, h) = FILES[kind]
    (tmp_path / "pic").write_bytes(data)
    out = run([tmp_path / "pic", "--config", tmp_path / "none.toml"], capsys)
    assert f"{name}, {w} x {h} pixels, {len(data):,} bytes" in out and "characters" in out
    shown = pictures.display_cap(pictures.Picture(kind, data, w, h), 2.0)
    assert f"at most {shown} x " in out and "twice its own" in out
    assert "has " not in out.split("GitHub says")[0].replace("GitHub secret holds", "")            # no config: no "now has" part
    assert "GitHub says \"48 KB\" and not whether that is 1,000 or 1,024" in out and "按小的算" in out


def test_the_paste_block_reads_back_as_exactly_the_data_uri_with_short_lines(tmp_path, capsys):
    data = png(100, 150)
    (tmp_path / "p.png").write_bytes(data)
    for wrap in (76, 40, 200):
        block = block_of(run([tmp_path / "p.png", "--wrap", wrap], capsys))
        assert tomllib.loads(block)["image"] == uri(data)
        lines = block.splitlines()
        assert lines[0] == 'image = """\\' and max(len(x) for x in lines[1:]) <= wrap + 4
    assert tomllib.loads(block_of(run([tmp_path / "p.png"], capsys)))["image"] == uri(data)


@pytest.mark.parametrize("wrap", [8, 40, 76, 120])
def test_every_line_of_the_block_has_exactly_the_wrap_width_and_a_backslash_and_the_last_has_the_closing_quotes(tmp_path, capsys, wrap):
    """The line width was only bounded by wrap + 4: a line of 77 passed for --wrap 76."""
    data = png(100, 150)
    (tmp_path / "p.png").write_bytes(data)
    lines = block_of(run([tmp_path / "p.png", "--wrap", wrap], capsys)).splitlines()
    assert lines[0] == 'image = """\\'
    body, last = lines[1:-1], lines[-1]
    assert body and all(len(x) == wrap + 1 and x.endswith("\\") for x in body), sorted({len(x) for x in body})
    assert 3 < len(last) <= wrap + 3 and last.endswith('"""')
    assert tomllib.loads("\n".join(lines))["image"] == uri(data)
    assert len(cli.paste_block(uri(data), 76).splitlines()[1]) == 77 and cli.paste_block("x" * 76, 76).splitlines()[1] == "x" * 76 + '"""'


def test_a_block_of_a_big_picture_has_no_line_longer_than_80_characters(tmp_path, capsys):
    data = png(150, 200)
    (tmp_path / "p.png").write_bytes(data)
    block = block_of(run([tmp_path / "p.png"], capsys))
    assert len(block) > 2000 and max(len(x) for x in block.splitlines()) <= 80 and tomllib.loads(block)["image"] == uri(data)


def test_the_block_can_be_pasted_into_a_real_config_and_the_card_uses_it(tmp_path, capsys):
    (tmp_path / "p.png").write_bytes(png(100, 150))
    block = block_of(run([tmp_path / "p.png"], capsys))
    config = tmp_path / "purrfessor.toml"
    config.write_text(f"[picture_card.before]\n{block}", encoding="utf-8")
    from types import SimpleNamespace

    from purrfessor import config as cfg
    from purrfessor import picture_card, themes
    from purrfessor.i18n import T
    S = cfg.load(config)
    card = picture_card.prepare(S, T("en"), themes.prepare(S, T("en")))
    assert card.ok and card.problems == [] and uri(png(100, 150)) in card.inner and isinstance(S, cfg.Settings) and SimpleNamespace


def test_out_writes_the_block_as_utf8_and_prints_only_the_summary(tmp_path, capsys):
    (tmp_path / "p.png").write_bytes(png(100, 150))
    out = run([tmp_path / "p.png", "--out", tmp_path / "block.txt"], capsys)
    assert 'image = """' not in out and "data:image" not in out and "block.txt" in out
    written = (tmp_path / "block.txt").read_bytes()
    assert not written.startswith((b"\xff\xfe", b"\xfe\xff")) and tomllib.loads(written.decode("utf-8"))["image"] == uri(png(100, 150))


def test_how_much_of_the_secret_is_left_is_said_when_there_is_a_config(tmp_path, capsys):
    (tmp_path / "p.png").write_bytes(png(100, 150))
    config = tmp_path / "purrfessor.toml"
    config.write_text("# " + "x" * 2997 + "\n", encoding="utf-8")                                     # 3,000 bytes
    out = run([tmp_path / "p.png", "--config", config], capsys)
    cost = len(block_of(out))
    assert f"has 3,000 bytes; with this picture {3000 + cost:,} of the 48,000" in out and f"{48_000 - 3000 - cost:,} left" in out
    assert "还剩" in out and "1,000 or 1,024" in out


def test_a_picture_that_would_take_the_config_over_the_limit_exits_1_but_is_still_printed(tmp_path, capsys):
    (tmp_path / "p.png").write_bytes(png(60, 40))
    config = tmp_path / "purrfessor.toml"
    config.write_text("#" * 47_900, encoding="utf-8")
    out = run([tmp_path / "p.png", "--config", config], capsys, code=1)
    assert "too many" in out and "超出" in out and 'image = """' in out


def test_a_picture_over_10_kb_says_that_this_command_cannot_make_it_smaller(tmp_path, capsys):
    (tmp_path / "big.png").write_bytes(png(60, 40).ljust(12_000, b"\0"))
    out = run([tmp_path / "big.png"], capsys)
    assert "cannot make a picture smaller" in out and "sips -s format jpeg" in out and "Windows 11" in out and "100 to 300 pixels" in out
    (tmp_path / "small.png").write_bytes(png(60, 40))
    assert "cannot make a picture smaller" not in run([tmp_path / "small.png"], capsys)


@pytest.mark.parametrize("make, why", [
    (lambda: b"hello world", "not a PNG"), (lambda: b"", "empty"), (lambda: png(20, 20).ljust(60_001, b"\0"), "bigger than 60 KB"),
    (lambda: png_header(60000, 60000), "claims more than 4096"), (lambda: png()[:12], "cannot be read"), (lambda: svg(extra="<script/>"), "not a PNG"),
    (lambda: svg("9" * 400, 30), "cannot be read"), (lambda: svg(None, None, box="0 0 1e999 1e999"), "cannot be read")])
def test_what_is_not_a_usable_picture_is_one_plain_sentence_and_exit_2(tmp_path, capsys, make, why):
    (tmp_path / "f").write_bytes(make())
    out = run([tmp_path / "f"], capsys, code=2)
    assert why in out and out.count("\n") == 1 and "data:image" not in out


def test_a_file_that_cannot_be_read_is_exit_2(tmp_path, capsys):
    out = run([tmp_path / "nope.png"], capsys, code=2)
    assert "Cannot read" in out and "读不了" in out
    (tmp_path / "dir").mkdir()
    assert "Cannot read" in run([tmp_path / "dir"], capsys, code=2)


def test_a_30_mb_file_is_refused_by_its_size_and_never_read(tmp_path, capsys, monkeypatch):
    path = tmp_path / "huge.png"
    with open(path, "wb") as f:
        f.truncate(30_000_000)
    real = open

    def no_read(p, mode="r", *a, **k):
        if str(p).endswith("huge.png"):
            raise AssertionError("the file was opened")
        return real(p, mode, *a, **k)
    monkeypatch.setattr("builtins.open", no_read)
    assert "bigger than 60 KB" in run([path], capsys, code=2)


def test_the_command_is_in_the_help_and_the_docstring(capsys):
    cli.main([])
    assert "purrfessor image FILE" in capsys.readouterr().out and "purrfessor image" in cli.__doc__


# ---------------------------------------------------------------- config-upload checks first

@pytest.fixture
def upload(tmp_path, monkeypatch, capsys):
    gh = FakeGH()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "gh", gh)

    def go(text, code=None):
        (tmp_path / "purrfessor.toml").write_text(text, encoding="utf-8")
        if code is None:
            cli.main(["config-upload"])
        else:
            with pytest.raises(SystemExit) as e:
                cli.main(["config-upload"])
            assert code in str(e.value)
        return gh, capsys.readouterr().out
    return go


def test_a_normal_config_is_uploaded_exactly_as_it_is(upload):
    text = 'preset = "ucr"\nlanguage = "en"\nname = "Sam"\n'
    gh, out = upload(text)
    assert gh.set == {"PURRFESSOR_CONFIG": text} and ("workflow", "run", "deploy.yml", "-R", "someone/my-today") in gh.calls and "!" not in out


def test_a_toml_syntax_error_stops_before_any_gh_call_and_names_the_line(upload):
    gh, out = upload('preset = "ucr"\nname = "unclosed\n', code="not valid TOML")
    assert gh.calls == [] and gh.set == {}
    gh, _ = upload('a = 1\n[theme]\n[theme]\n', code="line 3")
    assert gh.calls == []


def test_a_config_over_49152_bytes_is_not_uploaded(upload):
    gh, _ = upload("# " + "x" * 49_200 + "\n", code="at most 48 KB")
    assert gh.calls == [] and gh.set == {}


def test_a_config_just_under_49152_bytes_over_48000_warns_and_uploads(upload):
    gh, out = upload("# " + "x" * 48_500 + "\n")
    assert "PURRFESSOR_CONFIG" in gh.set and "over 48,000" in out and "may refuse" in out


def test_a_config_over_44000_bytes_says_it_is_close_and_uploads(upload):
    gh, out = upload("# " + "x" * 44_001 + "\n")
    assert "PURRFESSOR_CONFIG" in gh.set and "close to the 48 KB" in out and "over 48,000" not in out
    gh, out = upload("# " + "x" * 43_000 + "\n")
    assert "close to" not in out and "over 48,000" not in out


def test_the_boundaries_are_in_bytes_and_not_in_characters(upload):
    gh, out = upload("# " + "喵" * 15_000 + "\n")              # 15,000 characters, 45,000 bytes
    assert "close to the 48 KB" in out and gh.set


def test_problems_with_the_themes_or_the_picture_card_are_printed_and_do_not_stop_the_upload(upload):
    gh, out = upload('language = "en"\n[theme]\nmystery = 1\n[picture_card.before]\nimage = "missing.png"\n')
    assert "PURRFESSOR_CONFIG" in gh.set
    assert "  ! [theme]: one setting is not used by the page" in out and "mystery" not in out and "the before picture" in out and "no usable picture" in out and "missing.png" not in out


def test_crlf_line_endings_are_fine(upload):
    gh, out = upload('preset = "ucr"\r\nlanguage = "en"\r\n')
    assert gh.set and "!" not in out


def test_a_config_that_load_cannot_read_stops_the_upload(upload):
    gh, _ = upload('[school]\ntimezone = "Nowhere/Land"\n', code="cannot be read")
    assert gh.calls == []


def test_the_pictures_in_a_config_are_resolved_from_its_folder_during_the_check(upload, tmp_path):
    (tmp_path / "b.png").write_bytes(png(20, 30))
    gh, out = upload('language = "en"\n[picture_card.before]\nimage = "b.png"\n')
    assert gh.set and "!" not in out


# ---------------------------------------------------------------- what is counted is what is uploaded

class Ran:
    def __init__(self, out=b"", err=b"", code=0):
        self.stdout, self.stderr, self.returncode = out, err, code


def test_gh_sends_the_secret_as_the_utf8_bytes_that_were_counted_with_no_carriage_return(monkeypatch):
    """Text mode on Windows would write every line break as CRLF: the secret that arrived was longer than the number the preflight printed."""
    seen = {}

    def run(cmd, **kw):
        seen.update(kw, cmd=cmd)
        return Ran(b"ok \xe5\x96\xb5\n")
    monkeypatch.setattr(cli.subprocess, "run", run)
    text = 'a = 1\nname = "喵"\n'
    assert cli.gh("secret", "set", "X", stdin=text) == "ok 喵"
    assert seen["input"] == text.encode("utf-8") and b"\r" not in seen["input"] and len(seen["input"]) == len(text.encode("utf-8"))
    assert not seen.get("text") and not seen.get("universal_newlines") and seen["capture_output"] is True


def test_gh_without_stdin_sends_nothing_and_a_failure_is_one_sentence_with_the_decoded_error(monkeypatch):
    seen = {}

    def run(cmd, **kw):
        seen.update(kw)
        return Ran(b"", "no 喵 here".encode("utf-8"), 1)
    monkeypatch.setattr(cli.subprocess, "run", run)
    with pytest.raises(SystemExit) as e:
        cli.gh("secret", "list", "-R", "a/b")
    assert seen["input"] is None and "gh secret list -R failed: no 喵 here" in str(e.value)
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: Ran(b"\xff\xfe bad bytes", b"", 0))
    assert "bad bytes" in cli.gh("api", "x")                                       # a byte that is not UTF-8 is a replacement character, not a crash


def test_the_preflight_prints_the_look_and_the_card_as_counts_and_no_id(upload):
    gh, out = upload('language = "en"\n[theme]\ndefault = "mine"\noffer = ["default", "mine"]\n[[theme.custom]]\nid = "mine"\nextends = "honey"\n'
                     '[picture_card.before]\nimage = "' + uri(png(20, 30)) + '"\n')
    line = [x for x in out.splitlines() if x.startswith("  · look:")]
    assert len(line) == 1 and "2 themes offered (1 yours), picker on" in line[0] and line[0].endswith("picture card: shown in every theme")
    assert "mine" not in line[0] and gh.set
    gh, out = upload('language = "en"\n[theme]\ndefault = "mine"\noffer = ["default", "mine"]\n[[theme.custom]]\nid = "mine"\nextends = "honey"\n'
                     '[picture_card]\nthemes = ["mine"]\n[picture_card.before]\nimage = "' + uri(png(20, 30)) + '"\n')
    assert [x for x in out.splitlines() if x.startswith("  · look:")][0].endswith("picture card: shown in 1 of 2 themes")        # limited as meant, before uploading
    gh, out = upload('language = "en"\n[theme]\noffer = ["default", "mine"]\n[[theme.custom]]\nid = "mine"\nextends = "honey"\n'
                     '[picture_card]\nthemes = ["nope"]\n[picture_card.before]\nimage = "' + uri(png(20, 30)) + '"\n')
    assert [x for x in out.splitlines() if x.startswith("  · look:")][0].endswith("picture card: left out") and "nope" not in out and gh.set
