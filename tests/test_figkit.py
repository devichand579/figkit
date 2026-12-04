import json

import matplotlib

matplotlib.use("Agg")

import pytest  # noqa: E402

import figkit  # noqa: E402
from figkit.cli import example_spec, main  # noqa: E402

PLOT_NAMES = [p.name for p in figkit.list_plots()]


@pytest.mark.parametrize("name", PLOT_NAMES)
def test_every_plot_type_renders_its_example(name, tmp_path):
    saved = figkit.render_spec(example_spec(name), out_path=tmp_path / name)
    assert [p.suffix for p in saved] == [".png", ".pdf"]
    assert all(p.stat().st_size > 0 for p in saved)


@pytest.mark.parametrize("name", PLOT_NAMES)
def test_every_plot_type_documents_its_params(name):
    plot = figkit.get_plot(name)
    assert plot.summary
    undocumented = [p.name for p in plot.params if not p.help]
    assert not undocumented, f"{name} params missing Args docs: {undocumented}"


def _spec(**panel):
    return {"panels": [{"type": "bar", "params": {"values": [1, 2]}, **panel}]}


@pytest.mark.parametrize(
    "spec, fragment",
    [
        (_spec(params={"values": [1, 2], "colour": ["red"]}), "unknown params ['colour']"),
        (_spec(params={}), "missing required params ['values']"),
        ({"panels": [{"type": "nope"}]}, "Unknown plot type 'nope'"),
        (_spec(params={"values": {"$ref": "missing"}}), "$ref 'missing' not found"),
        (_spec(axes={"y_label": "x"}), "unknown key 'y_label'"),
        ({"panels": [{"type": "empty", "at": [0, 0]}, {"type": "empty", "at": [0, 0]}], "figure": {"grid": [1, 1]}},
         "overlaps panels[0]"),
        ({"panels": [{"type": "empty"}, {"type": "empty"}], "figure": {"grid": [1, 1]}}, "no free grid cell"),
        ({"panels": [{"type": "legend", "from": ["ghost"]}]}, "'ghost' is not a panel index or id"),
        ({"panels": [{"type": "empty"}], "style": "huge"}, "Unknown style preset"),
    ],
)
def test_validation_reports_problems(spec, fragment):
    errors = figkit.validate_spec(spec)
    assert any(fragment in e for e in errors), errors


def test_auto_placement_skips_cells_taken_by_spans():
    panels = [{"type": "empty", "at": [0, [0, 2]]}, {"type": "empty"}, {"type": "empty"}]
    slots = figkit.spec.assign_slots(panels, 2, 2)
    assert [(s[0].start, s[1].start) for s in slots] == [(0, 0), (1, 0), (1, 1)]


def test_refs_are_shared_across_panels(tmp_path):
    spec = {
        "data": {"labels": ["A", "B"]},
        "figure": {"grid": [1, 3]},
        "panels": [
            {"type": "bar", "id": "m1", "params": {"values": [1, 2], "labels": {"$ref": "labels"}}},
            {"type": "bar", "params": {"values": [3, 4], "labels": {"$ref": "labels"}}},
            {"type": "legend", "from": ["m1"]},
        ],
    }
    fig = figkit.build_figure(spec)
    legend = fig.axes[2].get_legend()
    assert [t.get_text() for t in legend.get_texts()] == ["A", "B"]


def test_stacked_bar_color_by_bar_adds_proxy_legend_entries():
    fig, axes = figkit.create_subplots(1, 2)
    figkit.plot("stacked_bar", axes[0], values=[[0.4, 0.6], [0.5, 0.5]], components=["x", "y"],
                bar_labels=["m1", "m2"], hatches=["/", ""], color_by="bar")
    figkit.legend_panel(axes[1], axes[:1])
    assert [t.get_text() for t in axes[1].get_legend().get_texts()] == ["m1", "m2", "x", "y"]


def test_plugin_file_registers_new_plot_type(tmp_path):
    plugin = tmp_path / "dots.py"
    plugin.write_text(
        "from figkit import register_plot\n\n"
        "@register_plot('dots_test', example={'n': 3})\n"
        "def dots(ax, n: int = 3):\n"
        "    \"\"\"Draw n dots.\n\n    Args:\n        n: How many dots.\n    \"\"\"\n"
        "    ax.scatter(range(n), range(n))\n"
    )
    spec = {"plugins": [plugin.name], "panels": [{"type": "dots_test", "params": {"n": 4}}]}
    assert figkit.validate_spec(spec, base_dir=tmp_path) == []
    assert figkit.render_spec(spec, base_dir=tmp_path, out_path=tmp_path / "out.png")[0].exists()
    assert figkit.get_plot("dots_test").params[0].help == "How many dots."


def test_finalize_figure_formats(tmp_path):
    fig, _ = figkit.create_subplots()
    saved = figkit.finalize_figure(fig, tmp_path / "a" / "fig.svg")
    assert saved == [tmp_path / "a" / "fig.svg"]
    with pytest.raises(ValueError):
        figkit.finalize_figure(*figkit.create_subplots()[:1], tmp_path / "x", formats=["bmp"])


def test_cli_json_contract(tmp_path, capsys):
    assert main(["list", "--json"]) == 0
    assert {p["name"] for p in json.loads(capsys.readouterr().out)} >= {"bar", "line", "radar"}

    assert main(["describe", "grouped_bar", "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert {p["name"] for p in info["params"] if p["required"]} == {"categories", "series", "labels"}

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"panels": [{"type": "bar", "params": {}}]}))
    assert main(["validate", str(bad), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False

    spec = tmp_path / "s.yaml"
    assert main(["example", "line", "-o", str(spec)]) == 0
    capsys.readouterr()
    assert main(["render", str(spec), "-o", str(tmp_path / "out"), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["files"]) == 2
