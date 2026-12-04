import json

import matplotlib

matplotlib.use("Agg")

import pytest  # noqa: E402

import figkit  # noqa: E402
from figkit import mcp_server  # noqa: E402
from figkit.fit import fit_texts, fit_within  # noqa: E402


def test_file_refs_load_json_keys_and_csv_columns(tmp_path):
    (tmp_path / "res.json").write_text(json.dumps({"runs": {"acc": [0.7, 0.8]}}))
    (tmp_path / "res.csv").write_text("method,score\nA,0.5\nB,0.9\n")
    spec = {
        "data": {"names": {"$file": "res.csv", "column": "method"}},
        "figure": {"grid": [1, 2]},
        "panels": [
            {"type": "bar", "params": {"values": {"$file": "res.json", "key": "runs.acc"}, "labels": {"$ref": "names"}}},
            {"type": "bar", "params": {"values": {"$file": "res.csv", "column": "score"}}},
        ],
    }
    assert figkit.validate_spec(spec, tmp_path) == []
    fig = figkit.build_figure(spec, tmp_path)
    heights = [round(p.get_height(), 2) for p in fig.axes[1].patches]
    assert heights == [0.5, 0.9]


@pytest.mark.parametrize(
    "ref, fragment",
    [({"$file": "missing.json"}, "does not exist"), ({"$file": "res.csv", "column": "nope"}, "no column 'nope'")],
)
def test_file_ref_errors_are_reported(tmp_path, ref, fragment):
    (tmp_path / "res.csv").write_text("a\n1\n")
    errors = figkit.validate_spec({"panels": [{"type": "bar", "params": {"values": ref}}]}, tmp_path)
    assert any(fragment in e for e in errors), errors


def test_diagram_rejects_unknown_keys_and_bad_edges():
    fig, axes = figkit.create_subplots()
    with pytest.raises(ValueError, match="unknown keys \\['colour'\\]"):
        figkit.plot("diagram", axes[0], nodes=[{"id": "a", "colour": "red"}])
    with pytest.raises(ValueError, match="unknown node 'ghost'"):
        figkit.plot("diagram", axes[0], nodes=[{"id": "a", "x": 0, "y": 0}], edges=[{"from": "a", "to": "ghost"}])


def test_diagram_auto_layout_orders_layers_along_edges():
    fig, axes = figkit.create_subplots()
    figkit.plot("diagram", axes[0], nodes=[{"id": n, "label": n} for n in "cab"],
                edges=[{"from": "a", "to": "b"}, {"from": "b", "to": "c"}])
    x = {t.get_text(): t.get_position()[0] for t in axes[0].texts}
    assert x["a"] < x["b"] < x["c"]


def test_diagram_embeds_plots_inside_nodes():
    fig, axes = figkit.create_subplots()
    figkit.plot("diagram", axes[0], nodes=[{"id": "a", "x": 1, "y": 1, "w": 2, "h": 1.5, "label": "Step",
                                             "label_pos": "top", "plot": {"type": "line", "params": {"x": [0, 1, 2], "y": [[0, 1, 0]]}}}])
    assert len(axes[0].child_axes) == 1
    assert axes[0].child_axes[0].lines


def test_diagram_group_header_and_bubble_tail():
    fig, axes = figkit.create_subplots()
    figkit.plot("diagram", axes[0],
                nodes=[{"id": "a", "label": "hi", "x": 2, "y": 2, "w": 2, "h": 0.8, "tail": [0.5, 3.5]}],
                groups=[{"label": "Ours", "x": 0, "y": 0, "w": 4, "h": 4, "header": {"color": "red_1", "height": 0.6},
                         "label_pos": "top"}])
    ax = axes[0]
    band = next(p for p in ax.patches if type(p).__name__ == "Rectangle")
    assert band.get_height() == 0.6 and band.get_clip_path() is not None
    ours = next(t for t in ax.texts if t.get_text() == "Ours")
    assert ours.get_position()[1] == 0.3
    tails = [p for p in ax.patches if type(p).__name__ == "Polygon"]
    assert len(tails) == 2 and all(tuple(p.get_xy()[1]) == (0.5, 3.5) for p in tails)


def test_fit_texts_shrinks_oversized_labels():
    fig, axes = figkit.create_subplots(figsize=(3, 3))
    ax = axes[0]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    text = ax.text(5, 5, "a very long label that cannot fit", fontsize=30, ha="center")
    fit_within(text, 2, 1)
    fit_texts(fig)
    assert text.get_fontsize() < 30


def test_callout_and_cell_grid_compose_with_layers(tmp_path):
    spec = {"panels": [{
        "type": "cell_grid", "params": {"matrix": [[1, 0], [0, 1]]},
        "layers": [{"type": "annotations", "params": {"items": [
            {"kind": "callout", "x": 0, "y": 1.3, "title": "m1", "text": "why it failed", "mark": "cross", "target": [0, 0]}]}}],
    }]}
    assert figkit.render_spec(spec, out_path=tmp_path / "grid.png")[0].exists()


def test_annotations_reject_unknown_kind():
    fig, axes = figkit.create_subplots()
    with pytest.raises(ValueError, match="kind must be one of"):
        figkit.plot("annotations", axes[0], items=[{"kind": "banner"}])


def test_mcp_tools_render_and_report_errors(tmp_path, monkeypatch):
    monkeypatch.setenv("FIGKIT_OUTPUT_DIR", str(tmp_path))
    listed = json.loads(mcp_server.list_figure_types(tag="architecture"))
    assert [p["name"] for p in listed] == ["diagram"]
    assert "diagram" in mcp_server.figure_guide()

    result = mcp_server.quick_plot(type="bar", params={"values": [1, 2]}, name="q")
    payload = json.loads(result[0].text)
    assert payload["ok"] and {p.rsplit(".", 1)[1] for p in payload["files"]} == {"pdf", "png"}
    assert result[1].type == "image" and result[1].mimeType == "image/png"

    bad = mcp_server.render_figure(spec={"panels": [{"type": "bar", "params": {}}]})
    assert json.loads(bad[0].text)["ok"] is False

    spec = json.loads(mcp_server.example_figure_spec("radar"))
    good = mcp_server.render_figure(spec=spec, name="../../escape", formats=["svg"], preview=False)
    files = json.loads(good[0].text)["files"]
    assert files and all(str(tmp_path) in f for f in files)

    vector = mcp_server.render_figure(spec=spec, name="vec", formats=["svg", "pdf"])
    assert sorted(p.name for p in tmp_path.glob("vec.*")) == ["vec.pdf", "vec.svg"] and vector[1].type == "image"


def test_line_error_bars_and_horizontal_stacked_bar():
    fig = figkit.build_figure({"panels": [
        {"type": "line", "params": {"x": [1, 2, 4], "y": [[1, 2, 3]], "errors": [[0.1, 0.2, 0.3]]}},
        {"type": "stacked_bar", "params": {"values": [[1, 2], [3, 1]], "components": ["a", "b"],
                                           "bar_labels": ["top", "bottom"], "horizontal": True,
                                           "show_xticklabels": True}},
    ], "figure": {"grid": [1, 2]}})
    line_ax, bar_ax = fig.axes
    assert len(line_ax.collections) == 1 and len(line_ax.collections[0].get_segments()) == 3
    widths = [round(p.get_width(), 2) for p in bar_ax.patches]
    ticks = {t.get_text(): y for t, y in zip(bar_ax.get_yticklabels(), bar_ax.get_yticks())}
    assert widths == [1, 3, 2, 1] and ticks["top"] > ticks["bottom"]
    with pytest.raises(Exception, match="errors shape"):
        figkit.build_figure({"panels": [{"type": "line", "params": {"x": [1, 2], "y": [[1, 2]], "errors": [[1]]}}]})
