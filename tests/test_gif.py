import copy
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import pytest
from matplotlib import pyplot as plt
from PIL import Image, ImageDraw, ImageSequence

import figkit
from figkit import mcp_server
from figkit.animation import animation_frames
from figkit.cli import example_spec, main


def _images():
    return [Image.new("RGB", (32, 24), color) for color in ("red", "blue", "green")]


def _spec():
    return {
        "data": {"values": [1, 2]},
        "figure": {"size": [4, 3]},
        "panels": [{"type": "bar", "params": {"values": {"$ref": "values"}}, "axes": {"ylim": [0, 5]}}],
        "animation": {"frames": [{}, {"data": {"values": [3, 4]}}], "duration": [120, 340]},
        "output": {"dpi": 40},
    }


def test_gif_decoded_frames_timing_palette_and_loop(tmp_path):
    frames = _images()
    originals = [f.tobytes() for f in frames]
    path = figkit.save_gif(iter(frames), tmp_path / "nested" / "movie", duration=[125, 230, 340], loop=3,
                           colors=8, dither=False)
    assert path.suffix == ".gif"
    with Image.open(path) as gif:
        assert gif.format == "GIF" and gif.n_frames == 3 and gif.info["loop"] == 3
        assert gif.size == (32, 24)
        durations, pixels = [], []
        for frame in ImageSequence.Iterator(gif):
            durations.append(frame.info["duration"])
            pixels.append(frame.convert("RGB").getpixel((0, 0)))
        assert durations == [130, 230, 340]
        assert pixels == [(255, 0, 0), (0, 0, 255), (0, 128, 0)]
    assert [f.tobytes() for f in frames] == originals


@pytest.mark.parametrize("optimize", [False, True])
def test_transparent_moving_content_clears_previous_frame(tmp_path, optimize):
    frames = []
    for x in (2, 18):
        frame = Image.new("RGBA", (32, 24))
        ImageDraw.Draw(frame).rectangle((x, 4, x + 6, 12), fill="black")
        frames.append(frame)
    path = figkit.save_gif(frames, tmp_path / "alpha.gif", background=None, optimize=optimize, loop=None)
    with Image.open(path) as gif:
        assert "loop" not in gif.info
        assert gif.convert("RGBA").getpixel((3, 5)) == (0, 0, 0, 255)
        gif.seek(1)
        decoded = gif.convert("RGBA")
        assert decoded.getpixel((3, 5))[3] == 0
        assert decoded.getpixel((19, 5)) == (0, 0, 0, 255)


def test_fit_pad_and_matte(tmp_path):
    frames = [Image.new("RGBA", (20, 10), (255, 0, 0, 128)), Image.new("RGB", (10, 20), "blue")]
    path = figkit.save_gif(frames, tmp_path / "fit.gif", size=[40, 40], background="white", fps=20)
    with Image.open(path) as gif:
        assert gif.size == (40, 40) and gif.info["duration"] == 50
        rgb = gif.convert("RGB")
        assert rgb.getpixel((0, 0)) == (255, 255, 255)
        assert rgb.getpixel((20, 20)) == (255, 127, 127)
    with pytest.raises(ValueError, match="set size"):
        figkit.save_gif(frames, tmp_path / "bad.gif")


def test_duplicate_frames_preserve_total_duration(tmp_path):
    frame = _images()[0]
    path = figkit.save_gif([frame, frame, _images()[1]], tmp_path / "dup.gif", duration=[100, 200, 300])
    with Image.open(path) as gif:
        assert sum(f.info["duration"] for f in ImageSequence.Iterator(gif)) == 600


@pytest.mark.parametrize("settings, message", [
    ({"fps": 0}, "fps"), ({"fps": float("nan")}, "fps"), ({"fps": True}, "fps"),
    ({"fps": 101}, "fps"), ({"fps": 5, "duration": 100}, "either"),
    ({"duration": [100]}, "one value per frame"), ({"duration": 1}, "duration"),
    ({"duration": float("inf")}, "duration"), ({"duration": 655351}, "duration"),
    ({"loop": -1}, "loop"), ({"loop": True}, "loop"),
    ({"size": [0, 10]}, "size"), ({"size": [10]}, "size"),
    ({"colors": 257}, "colors"), ({"colors": 1}, "colors"),
    ({"dither": 1}, "dither"), ({"optimize": "yes"}, "optimize"),
    ({"background": "not-a-color"}, "background"), ({"background": "#ffffff00"}, "background"),
    ({"disposal": 4}, "disposal"),
])
def test_invalid_settings_leave_existing_file_intact(tmp_path, settings, message):
    path = tmp_path / "existing.gif"
    path.write_bytes(b"existing")
    with pytest.raises(ValueError, match=message):
        figkit.save_gif(_images(), path, **settings)
    assert path.read_bytes() == b"existing"


def test_empty_and_single_frame_and_static_export(tmp_path):
    with pytest.raises(ValueError, match="at least one"):
        figkit.save_gif([], tmp_path / "empty.gif")
    path = figkit.save_gif(_images()[:1], tmp_path / "one.gif", loop=None)
    with Image.open(path) as gif:
        assert gif.n_frames == 1
    fig, ax = plt.subplots()
    ax.plot([0, 1])
    path, = figkit.finalize_figure(fig, tmp_path / "static.gif", dpi=40)
    with Image.open(path) as gif:
        assert gif.format == "GIF"


def test_animation_merge_is_independent_and_does_not_mutate():
    spec = _spec()
    spec["animation"]["frames"].append({})
    spec["animation"]["duration"] = 100
    original = copy.deepcopy(spec)
    frames = animation_frames(spec)
    assert frames[1]["data"]["values"] == [3, 4]
    assert frames[2]["data"]["values"] == [1, 2]
    frames[0]["data"]["values"][0] = 99
    assert spec == original


def test_animation_render_static_companions_and_cleanup(tmp_path):
    spec = _spec()
    spec["output"]["formats"] = ["gif", "png", "pdf"]
    before = set(plt.get_fignums())
    paths = figkit.render_spec(spec, out_path=tmp_path / "movie.gif")
    assert [p.suffix for p in paths] == [".gif", ".png", ".pdf"]
    with Image.open(paths[0]) as gif:
        assert gif.n_frames == 2 and gif.size == (160, 120)
        first = gif.convert("RGB").tobytes()
        gif.seek(1)
        assert gif.convert("RGB").tobytes() != first
        assert gif.info["duration"] == 340
    assert set(plt.get_fignums()) == before


@pytest.mark.parametrize("name", [p.name for p in figkit.list_plots()])
def test_every_plot_type_can_animate(name, tmp_path):
    spec = example_spec(name)
    spec["output"] = {"dpi": 25}
    spec["animation"] = {"frames": [{"figure": {"title": "First"}}, {"figure": {"title": "Second"}}]}
    path, = figkit.render_spec(spec, out_path=tmp_path / name)
    with Image.open(path) as gif:
        assert gif.n_frames == 2


@pytest.mark.parametrize("animation, message", [
    (None, "mapping"), ({"frames": []}, "non-empty"), ({"frames": [5]}, "mapping"),
    ({"frames": [{"animation": {}}]}, "top level"),
    ({"frames": [{}], "speed": 3}, "unknown GIF"),
    ({"frames": [{"panels": [{"type": "missing"}]}]}, "Unknown plot type"),
])
def test_animation_validation(animation, message):
    spec = _spec()
    spec["animation"] = animation
    assert message in " ".join(figkit.validate_spec(spec))


def test_validation_checks_dimensions_output_and_frame_context():
    spec = _spec()
    spec["animation"]["frames"][1]["figure"] = {"size": [5, 4]}
    assert "frame dimensions differ" in " ".join(figkit.validate_spec(spec))
    spec["animation"]["size"] = [100, 80]
    assert figkit.validate_spec(spec) == []
    spec["output"]["tight_bbox"] = True
    assert "fixed canvas" in " ".join(figkit.validate_spec(spec))
    spec["output"] = {"formats": ["png"]}
    assert "include gif" in " ".join(figkit.validate_spec(spec))
    spec["output"] = {}
    spec["animation"]["frames"][1]["data"]["values"] = {"$ref": "missing"}
    assert "animation.frames[1]" in " ".join(figkit.validate_spec(spec))


def test_relative_assets_and_complete_frame_specs(tmp_path):
    (tmp_path / "data.json").write_text('[3, 4]')
    spec = _spec()
    base = {k: v for k, v in spec.items() if k not in ("animation", "output")}
    second = copy.deepcopy(base)
    second["data"]["values"] = {"$file": "data.json"}
    spec = {"animation": {"frames": [base, second]}, "output": {"path": "out/test", "dpi": 30}}
    source = tmp_path / "animation.json"
    source.write_text(json.dumps(spec))
    path, = figkit.render_spec(source)
    assert path == tmp_path / "out" / "test.gif"


def test_cli_and_mcp(tmp_path, capsys, monkeypatch):
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(_spec()))
    assert main(["validate", str(spec_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert main(["render", str(spec_path), "-o", str(tmp_path / "render"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["files"] == [str(tmp_path / "render.gif")]
    paths = []
    for i, frame in enumerate(_images()):
        path = tmp_path / f"{i}.png"
        frame.save(path)
        paths.append(str(path))
    assert main(["gif", *paths, "-o", str(tmp_path / "cli"), "--duration", "100,200,300", "--once", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert main(["gif", *paths, "-o", str(tmp_path / "bad"), "--fps", "0", "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]

    monkeypatch.setenv("FIGKIT_OUTPUT_DIR", str(tmp_path / "mcp"))
    result = mcp_server.render_figure(_spec(), name="demo")
    payload = json.loads(result[0].text)
    assert payload["ok"] and payload["files"] == [str(tmp_path / "mcp" / "demo.gif")]
    assert result[1].mimeType == "image/png"
    result = mcp_server.images_to_gif([Path(p).name for p in paths], name="../combined", settings={"fps": 5}, base_dir=str(tmp_path))
    assert json.loads(result[0].text)["ok"] and result[1].type == "image"
    result = mcp_server.images_to_gif(paths, settings={"fps": 0})
    assert not json.loads(result[0].text)["ok"]


def test_plugin_animation_and_failed_render_cleanup(tmp_path):
    plugin = tmp_path / "moving.py"
    plugin.write_text(
        "from figkit import register_plot\n"
        "@register_plot('gif_custom', overwrite=True)\n"
        "def moving(ax, x: float):\n"
        "    if x < 0: raise ValueError('x must be positive')\n"
        "    ax.plot([0, x], [0, 1])\n"
    )
    spec = {
        "plugins": [plugin.name],
        "data": {"x": 1},
        "figure": {"size": [3, 2]},
        "panels": [{"type": "gif_custom", "params": {"x": {"$ref": "x"}}}],
        "animation": {"frames": [{}, {"data": {"x": 2}}]},
        "output": {"dpi": 30},
    }
    assert figkit.render_animation(spec, tmp_path, tmp_path / "plugin.gif")[0].exists()
    spec["animation"]["frames"][1]["data"]["x"] = -1
    before = set(plt.get_fignums())
    with pytest.raises(ValueError, match="x must be positive"):
        figkit.render_animation(spec, tmp_path, tmp_path / "bad.gif")
    assert set(plt.get_fignums()) == before
    assert not (tmp_path / "bad.gif").exists()


@pytest.mark.parametrize("output", [None, {"formats": "gif"}, {"formats": []}])
def test_mcp_invalid_animation_output_is_structured(output):
    spec = _spec()
    spec["output"] = output
    result = mcp_server.render_figure(spec)
    assert not json.loads(result[0].text)["ok"]


def test_encode_failure_preserves_existing_output(tmp_path, monkeypatch):
    path = tmp_path / "existing.gif"
    path.write_bytes(b"previous")

    def fail(*args, **kwargs):
        raise OSError("encoder failed")

    monkeypatch.setattr(Image.Image, "save", fail)
    with pytest.raises(OSError, match="encoder failed"):
        figkit.save_gif(_images(), path)
    assert path.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [path]
