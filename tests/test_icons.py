import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from figkit import icons, mcp_server
from figkit.cli import main as cli_main

SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
       b'<circle cx="32" cy="32" r="20" fill="#0F4D92"/></svg>')


def _sheet(path, n=3):
    img = Image.new("RGB", (100 * n, 100), "white")
    d = ImageDraw.Draw(img)
    for i in range(n):
        d.ellipse((100 * i + 20, 20, 100 * i + 80, 80), fill=(200, 40, 40), outline="black", width=4)
        d.ellipse((100 * i + 42, 42, 100 * i + 58, 58), fill="white")
    img.save(path)
    return path


def test_cutout_keeps_enclosed_white(tmp_path):
    img = icons.cutout(Image.open(_sheet(tmp_path / "s.png", 1)))
    alpha = np.asarray(img.getchannel("A"))
    assert alpha[0, 0] == 0 and alpha[50, 50] == 255 and alpha[50, 22] == 255


def test_prepare_splits_names_and_recolors(tmp_path):
    paths = icons.prepare(_sheet(tmp_path / "s.png"), tmp_path / "out", ["a", "b", "c"])
    assert [p.name for p in paths] == ["a.png", "b.png", "c.png"]
    assert Image.open(paths[0]).size == (65, 65)
    with pytest.raises(icons.IconError, match="found 3 icons but got 2 names"):
        icons.prepare(tmp_path / "s.png", tmp_path / "out", ["a", "b"])

    blue, = icons.prepare(paths[0], tmp_path / "out", ["blue"], ["#0F4D92"])
    px = np.asarray(Image.open(blue).convert("RGBA"))
    ring, center = px[12, 32], px[32, 32]
    assert ring[2] > ring[0] and tuple(center[:3]) == (255, 255, 255)


def _fake_http(monkeypatch, routes):
    calls = []

    def http(url, data=None, headers=None, timeout=120):
        calls.append((url, json.loads(data) if data else None, headers))
        for prefix, body in routes.items():
            if url.startswith(prefix):
                return body(url) if callable(body) else body
        raise AssertionError(f"unexpected request {url}")

    monkeypatch.setattr(icons, "_http", http)
    return calls


def test_search_and_fetch_report_licenses(tmp_path, monkeypatch):
    lic = {"ph": {"license": {"title": "MIT"}, "author": {"name": "Phosphor Icons"}}}
    calls = _fake_http(monkeypatch, {
        f"{icons.ICONIFY_URL}/search": json.dumps({"icons": ["ph:robot", "ph:robot-bold"], "collections": lic}).encode(),
        f"{icons.ICONIFY_URL}/collections": json.dumps(lic).encode(),
        f"{icons.ICONIFY_URL}/ph/robot.svg": SVG,
    })
    found = icons.search("robot", ["ph"], limit=1)
    assert found == {"icons": ["ph:robot"], "licenses": {"ph": "MIT (Phosphor Icons)"}}
    path, license_ = icons.fetch("ph:robot", tmp_path / "robot", color="#0F4D92")
    assert license_ == "MIT (Phosphor Icons)" and "color=%230F4D92" in calls[1][0]
    img = Image.open(path)
    assert img.mode == "RGBA" and img.getpixel((0, 0))[3] == 0 and max(img.size) == pytest.approx(icons.ICON_PX * 40 / 64, abs=2)
    with pytest.raises(icons.IconError, match="look like 'openmoji:robot'"):
        icons.fetch("robot", tmp_path / "x")


def test_draw_svg_and_pixel_grid(tmp_path):
    path = icons.draw(tmp_path / "rack", svg="Here it is:\n" + SVG.decode())
    img = Image.open(path)
    assert img.mode == "RGBA" and img.getpixel((0, 0))[3] == 0 and (tmp_path / "rack.svg").read_bytes() == SVG

    grid = ["....", ".KR.", ".RK.", "...."]
    img = Image.open(icons.draw(tmp_path / "b", pixels=grid, palette={"K": "#000000", "R": "#ff0000"}, px=64))
    assert img.size == (32, 32) and img.getpixel((0, 0)) == (0, 0, 0, 255) and img.getpixel((31, 0)) == (255, 0, 0, 255)


@pytest.mark.parametrize("kwargs, message", [
    ({}, "exactly one of svg or pixels"),
    ({"svg": "<svg/>", "pixels": ["K"]}, "exactly one of svg or pixels"),
    ({"svg": "<rect/>"}, "must contain <svg"),
    ({"pixels": ["KX"], "palette": {"K": "#000000"}}, "missing from the palette: \\['X'\\]"),
    ({"pixels": ["K"], "palette": {"K": "black"}}, "must be '#rrggbb'"),
], ids=["neither", "both", "not svg", "unknown char", "bad hex"])
def test_draw_errors(tmp_path, kwargs, message):
    with pytest.raises(icons.IconError, match=message):
        icons.draw(tmp_path / "x", **kwargs)


def test_icon_tools_and_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIGKIT_OUTPUT_DIR", str(tmp_path / "out"))
    sheet = _sheet(tmp_path / "s.png", 2)
    out = mcp_server.icon_prepare(str(sheet), ["x", "y"])
    info = json.loads(out[0].text)
    assert info["ok"] and [p.rsplit("/", 1)[1] for p in info["files"]] == ["x.png", "y.png"] and out[1].type == "image"
    drawn = mcp_server.icon_draw("dot", pixels=["KK", "KK"], palette={"K": "#0F4D92"})
    assert json.loads(drawn[0].text)["file"].endswith("icons/dot.png") and drawn[1].type == "image"
    err = json.loads(mcp_server.icon_draw("z")[0].text)
    assert not err["ok"] and "exactly one of svg or pixels" in err["errors"][0]

    assert cli_main(["icons", "prepare", str(sheet), "--names", "p,q", "-o", str(tmp_path / "cli"), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["files"]) == 2
    (tmp_path / "grid.json").write_text(json.dumps({"pixels": ["K."], "palette": {"K": "#000000"}}))
    (tmp_path / "c.svg").write_bytes(SVG)
    for src in ("grid.json", "c.svg"):
        assert cli_main(["icons", "draw", str(tmp_path / src), "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["file"] == str(tmp_path / src).rsplit(".", 1)[0] + ".png"
