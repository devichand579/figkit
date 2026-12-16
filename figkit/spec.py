"""Declarative figure specs (YAML/JSON) -> rendered multi-panel figures.

Spec shape (all keys except `panels` are optional):

    style: large                      # preset name or {preset: ..., font_size: ...}
    plugins: [./my_plots.py]          # extra plot types to load (paths or module names)
    data: {methods: [...]}            # reusable values; reference with {$ref: methods}
                                      # any value can also be {$file: results.json, key: a.b},
                                      # {$file: runs.csv, column: acc} / {columns: [x, y]}, or {$file: emb.npy}
    figure: {size: [28, 6], grid: [1, 4], width_ratios: [...], height_ratios: [...]}
    panels:
      - type: bar                     # any registered plot type, or "legend" / "empty"
        id: auroc                     # optional; lets legend panels pick sources
        at: [0, 1]                    # optional [row, col] or [[row0, row1], [col0, col1]] (end-exclusive span)
        params: {...}                 # plot-type params (see `figkit describe <type>`)
        axes: {ylabel: AUROC, ylim: [0.5, 0.9]}   # shared decoration (see AXES_KEYS)
        layers: [{type: event_markers, params: {...}}]  # more plot types drawn on the same axes
      - type: legend
        from: [auroc, f1]             # panel ids/indices; default: every data panel
        params: {loc: center, ncols: 1}
    output: {path: figures/name, formats: [png, pdf], dpi: 300, pad: 2, tight_bbox: false}

For GIFs, add animation: {frames: [spec overrides], fps: 10, loop: 0}.
Each frame independently merges dictionaries with the base; lists replace. output.formats defaults to [gif].
"""

from __future__ import annotations

import copy
import csv
import inspect
import json
import os
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import yaml
from matplotlib import gridspec
from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from figkit.context import asset_dir, resolve_asset
from figkit.export import finalize_figure
from figkit.layout import legend_panel, style_axes
from figkit.registry import get_plot, load_plugin, load_plugins
from figkit.style import apply_publication_style, resolve_style

SPECIAL_PANELS = ("legend", "empty")
AXES_KEYS = tuple(p for p in inspect.signature(style_axes).parameters if p != "ax")
TOP_LEVEL_KEYS = ("version", "style", "plugins", "data", "figure", "panels", "output", "description")
PANEL_KEYS = ("type", "id", "at", "params", "axes", "layers", "from")


def load_spec(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    text = path.read_text()
    if path.suffix.lower() in (".yaml", ".yml"):
        return yaml.safe_load(text)
    return json.loads(text)


def _load_file_value(ref: Mapping[str, Any]) -> Any:
    """`{$file: path, key: "a.b"}` for JSON/YAML, `{$file: x.csv, column: c}` or `columns: [..]`, `{$file: x.npy}`."""
    path = resolve_asset(ref["$file"])
    if not path.exists():
        raise KeyError(f"$file {str(path)!r} does not exist")
    suffix = path.suffix.lower()
    if suffix == ".npy":
        value: Any = np.load(path).tolist()
    elif suffix == ".csv":
        with path.open(newline="") as fh:
            rows = list(csv.DictReader(fh))

        def column(name: str) -> list[Any]:
            if rows and name not in rows[0]:
                raise KeyError(f"$file {path.name}: no column {name!r} (have {list(rows[0])})")
            out = [r[name] for r in rows]
            try:
                return [float(v) for v in out]
            except ValueError:
                return out

        if "column" in ref:
            value = column(ref["column"])
        elif "columns" in ref:
            value = [column(c) for c in ref["columns"]]
        else:
            value = rows
    else:
        value = load_spec(path)
    for part in filter(None, str(ref.get("key", "")).split(".")):
        if isinstance(value, list):
            value = value[int(part)]
        elif isinstance(value, Mapping) and part in value:
            value = value[part]
        else:
            raise KeyError(f"$file {path.name}: key {ref['key']!r} not found")
    return value


def _resolve_refs(value: Any, data: Mapping[str, Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$ref"}:
            key = value["$ref"]
            if key not in data:
                raise KeyError(f"$ref {key!r} not found in spec data (have {sorted(data)})")
            return _resolve_refs(copy.deepcopy(data[key]), data)
        if "$file" in value:
            return _load_file_value(value)
        return {k: _resolve_refs(v, data) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_refs(v, data) for v in value]
    return value


def _grid_shape(spec: Mapping[str, Any]) -> tuple[int, int]:
    grid = spec.get("figure", {}).get("grid")
    if grid:
        return int(grid[0]), int(grid[1])
    return 1, len(spec["panels"])


def _explicit_slot(at: Any) -> tuple[slice, slice]:
    rows, cols = at
    rs = slice(rows[0], rows[1]) if isinstance(rows, list) else slice(rows, rows + 1)
    cs = slice(cols[0], cols[1]) if isinstance(cols, list) else slice(cols, cols + 1)
    return rs, cs


def assign_slots(panels: list[Mapping[str, Any]], nrows: int, ncols: int) -> list[tuple[slice, slice]]:
    """Place panels with `at` first, then fill remaining cells row-major. Raises ValueError on conflicts."""
    occupied = [[None] * ncols for _ in range(nrows)]
    slots: list[tuple[slice, slice] | None] = [None] * len(panels)

    def claim(i: int, rs: slice, cs: slice) -> None:
        if rs.start < 0 or cs.start < 0 or rs.stop > nrows or cs.stop > ncols or rs.start >= rs.stop or cs.start >= cs.stop:
            raise ValueError(f"panels[{i}].at is outside the {nrows}x{ncols} grid")
        for r in range(rs.start, rs.stop):
            for c in range(cs.start, cs.stop):
                if occupied[r][c] is not None:
                    raise ValueError(f"panels[{i}] overlaps panels[{occupied[r][c]}] at cell [{r}, {c}]")
                occupied[r][c] = i
        slots[i] = (rs, cs)

    for i, panel in enumerate(panels):
        if panel.get("at") is not None:
            try:
                claim(i, *_explicit_slot(panel["at"]))
            except (TypeError, IndexError):
                raise ValueError(f"panels[{i}].at must be [row, col] or [[row0, row1], [col0, col1]]") from None
    free = iter([(r, c) for r in range(nrows) for c in range(ncols) if occupied[r][c] is None])
    for i, panel in enumerate(panels):
        if slots[i] is None:
            cell = next(free, None)
            if cell is None:
                raise ValueError(f"panels[{i}]: no free grid cell left (grid is {nrows}x{ncols}); enlarge figure.grid")
            claim(i, slice(cell[0], cell[0] + 1), slice(cell[1], cell[1] + 1))
    return slots


def validate_spec(spec: Mapping[str, Any], base_dir: str | Path = ".") -> list[str]:
    """Return human-readable problems without rendering; empty list means the spec is valid."""
    if isinstance(spec, Mapping) and "animation" in spec:
        from figkit.animation import validate_animation
        return validate_animation(spec, base_dir)
    with asset_dir(base_dir):
        return _validate(spec, base_dir)


def _validate(spec: Mapping[str, Any], base_dir: str | Path) -> list[str]:
    errors: list[str] = []
    if not isinstance(spec, Mapping):
        return ["spec must be a mapping"]
    for key in set(spec) - set(TOP_LEVEL_KEYS):
        errors.append(f"unknown top-level key {key!r}; allowed: {list(TOP_LEVEL_KEYS)}")
    panels = spec.get("panels")
    if not isinstance(panels, list) or not panels:
        return errors + ["`panels` must be a non-empty list"]
    try:
        resolve_style(spec.get("style"))
    except ValueError as exc:
        errors.append(f"style: {exc}")
    try:
        _load_spec_plugins(spec, base_dir)
    except Exception as exc:  # surface any plugin import failure as a validation error
        errors.append(f"plugins: {exc}")

    data = spec.get("data", {})
    ids = {p.get("id") for p in panels if isinstance(p, Mapping)}
    if all(isinstance(p, Mapping) for p in panels):
        try:
            assign_slots(panels, *_grid_shape(spec))
        except ValueError as exc:
            errors.append(f"layout: {exc}")
    for i, panel in enumerate(panels):
        where = f"panels[{i}]"
        if not isinstance(panel, Mapping) or "type" not in panel:
            errors.append(f"{where}: must be a mapping with a `type`")
            continue
        for key in set(panel) - set(PANEL_KEYS):
            errors.append(f"{where}: unknown key {key!r}; allowed: {list(PANEL_KEYS)}")
        for key in set(panel.get("axes", {})) - set(AXES_KEYS):
            errors.append(f"{where}.axes: unknown key {key!r}; allowed: {list(AXES_KEYS)}")
        if panel["type"] == "legend":
            for src in panel.get("from", []) or []:
                if not (isinstance(src, int) and 0 <= src < len(panels)) and src not in ids:
                    errors.append(f"{where}.from: {src!r} is not a panel index or id")
            continue
        if panel["type"] == "empty":
            continue
        for j, layer in enumerate([panel, *panel.get("layers", [])]):
            label = where if j == 0 else f"{where}.layers[{j - 1}]"
            try:
                plot = get_plot(layer["type"])
                plot.validate(_resolve_refs(layer.get("params", {}), data))
            except (KeyError, ValueError) as exc:
                errors.append(f"{label}: {exc}")
    return errors


def _load_spec_plugins(spec: Mapping[str, Any], base_dir: str | Path) -> None:
    load_plugins()
    for target in spec.get("plugins", []) or []:
        candidate = Path(base_dir) / target
        load_plugin(candidate if str(target).endswith(".py") else target)


def build_figure(spec: Mapping[str, Any], base_dir: str | Path = ".") -> Figure:
    """Render a spec into a Figure without saving it."""
    if "animation" in spec:
        raise ValueError("Use render_spec or render_animation for animation specs")
    errors = validate_spec(spec, base_dir)
    if errors:
        raise ValueError("Invalid figure spec:\n  - " + "\n  - ".join(errors))
    with asset_dir(base_dir):
        return _build(spec)


def _build(spec: Mapping[str, Any]) -> Figure:
    apply_publication_style(spec.get("style"))
    data = spec.get("data", {})
    fig_cfg = spec.get("figure", {})
    nrows, ncols = _grid_shape(spec)
    fig = plt.figure(figsize=fig_cfg.get("size", (6 * ncols, 5 * nrows)))
    gs = gridspec.GridSpec(nrows, ncols, figure=fig, width_ratios=fig_cfg.get("width_ratios"),
                           height_ratios=fig_cfg.get("height_ratios"), wspace=fig_cfg.get("wspace"),
                           hspace=fig_cfg.get("hspace"))
    if fig_cfg.get("title"):
        fig.suptitle(fig_cfg["title"], fontsize=fig_cfg.get("title_fontsize"), fontweight=fig_cfg.get("title_weight", "bold"))

    axes_by_key: dict[Any, Any] = {}
    data_panels = []
    deferred_legends = []
    slots = assign_slots(spec["panels"], nrows, ncols)
    for i, panel in enumerate(spec["panels"]):
        rs, cs = slots[i]
        kind = panel["type"]
        projection = None if kind in SPECIAL_PANELS else get_plot(kind).projection
        ax = fig.add_subplot(gs[rs, cs], projection=projection)
        axes_by_key[i] = ax
        if panel.get("id") is not None:
            axes_by_key[panel["id"]] = ax

        if kind == "legend":
            deferred_legends.append((ax, panel))
            continue
        if kind == "empty":
            ax.set_axis_off()
            continue
        data_panels.append(ax)
        for layer in [panel, *panel.get("layers", [])]:
            get_plot(layer["type"])(ax, **_resolve_refs(layer.get("params", {}), data))
        style_axes(ax, **_resolve_refs(panel.get("axes", {}), data))

    for ax, panel in deferred_legends:
        sources = [axes_by_key[s] for s in panel.get("from", [])] or data_panels
        legend_panel(ax, sources, **_resolve_refs(panel.get("params", {}), data))
    return fig


def render_spec(spec: Mapping[str, Any] | str | Path, base_dir: str | Path | None = None,
                out_path: str | Path | None = None) -> list[Path]:
    """Render and save a spec (dict or path to .yaml/.json). Relative paths resolve against the spec's folder."""
    if isinstance(spec, (str, Path)):
        spec_path = Path(spec)
        base_dir = base_dir or spec_path.parent
        spec = load_spec(spec_path)
    base_dir = Path(base_dir or ".")
    if "animation" in spec:
        from figkit.animation import render_animation
        return render_animation(spec, base_dir, out_path)
    output = dict(spec.get("output", {}))
    path = output.pop("path", "figures/figure")
    target = Path(out_path) if out_path else Path(os.path.normpath(base_dir / path))
    fig = build_figure(spec, base_dir)
    tight = output.pop("tight_layout", "wspace" not in spec.get("figure", {}) and "hspace" not in spec.get("figure", {}))
    return finalize_figure(fig, target, formats=output.pop("formats", None), dpi=output.pop("dpi", 300),
                           pad=output.pop("pad", 2), tight_bbox=output.pop("tight_bbox", False), tight=tight, **output)
