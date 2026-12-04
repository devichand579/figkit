"""Categorical cell grid (e.g. per-item pass/fail across models)."""

from __future__ import annotations

from typing import Any

import numpy as np
from matplotlib.patches import Patch, Rectangle

from figkit.legend import add_legend_entry
from figkit.registry import register_plot
from figkit.style import resolve_color


@register_plot(
    "cell_grid",
    tags=("matrix", "categorical", "pass_fail"),
    example={"matrix": [[1, 0, 1, 1], [0, 0, 1, 0], [1, 1, 1, 0]],
             "row_labels": ["Item A", "Item B", "Item C"], "col_labels": ["model-1", "model-2", "model-3", "model-4"],
             "colors": {"0": "white", "1": "#E57373"}, "legend_labels": {"1": "invalid"},
             "highlight": [{"row": 0, "col": 2, "color": "black"}]},
)
def cell_grid(
    ax,
    matrix: list[list[Any]],
    row_labels: list[str] | None = None,
    col_labels: list[str] | None = None,
    colors: dict[str, str] | None = None,
    legend_labels: dict[str, str] | None = None,
    gap: float = 0.18,
    edgecolor: str = "black",
    linewidth: float = 1.0,
    col_label_rotation: float = 60,
    row_label_weight: str = "bold",
    label_fontsize: float | None = None,
    col_label_colors: list[str] | None = None,
    highlight: list[dict] | None = None,
    labels_on_top: bool = False,
):
    """Grid of separated square cells colored by category: the classic "which model failed which item" matrix.

    Pair it with an `annotations` layer (callouts with `target: [col, row]`) to explain individual cells.
    Cell (row r, col c) is centered at data coordinates (c, r) with row 0 at the top.

    Args:
        matrix: Rows of category values (ints, bools, or strings); each value is looked up in colors.
        row_labels: Label per row (left side).
        col_labels: Label per column (bottom, rotated).
        colors: Category value (as string) -> color. Defaults: 0/false -> white, 1/true -> red_2.
        legend_labels: Category value -> legend label; only listed categories get legend entries.
        gap: Space between cells as a fraction of a cell.
        edgecolor: Cell border color.
        linewidth: Cell border width.
        col_label_rotation: Rotation of column labels in degrees.
        row_label_weight: Font weight of row labels.
        label_fontsize: Font size of row/column labels.
        col_label_colors: Text color per column label (e.g. by model family).
        highlight: Cells to outline: [{row, col, color, linewidth}].
        labels_on_top: Put column labels above the grid instead of below.
    """
    rows = [list(r) for r in matrix]
    n_rows, n_cols = len(rows), max(len(r) for r in rows)
    palette = {"0": "white", "False": "white", "false": "white", "1": resolve_color("red_2"),
               "True": resolve_color("red_2"), "true": resolve_color("red_2")}
    palette.update({str(k): resolve_color(v) for k, v in (colors or {}).items()})
    size = 1 - gap
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            key = str(value)
            if key not in palette:
                raise ValueError(f"cell_grid: no color for category {value!r}; add it to `colors`")
            ax.add_patch(Rectangle((c - size / 2, r - size / 2), size, size, facecolor=palette[key],
                                   edgecolor=resolve_color(edgecolor), linewidth=linewidth))
    for h in highlight or []:
        ax.add_patch(Rectangle((h["col"] - 0.5 + gap / 4, h["row"] - 0.5 + gap / 4), 1 - gap / 2, 1 - gap / 2,
                               fill=False, edgecolor=resolve_color(h.get("color", "black")),
                               linewidth=h.get("linewidth", 2.5), zorder=3))
    for key, label in (legend_labels or {}).items():
        add_legend_entry(ax, Patch(facecolor=palette[str(key)], edgecolor=resolve_color(edgecolor)), label)

    ax.set_xlim(-0.5, n_cols - 0.5)
    ax.set_ylim(n_rows - 0.5, -0.5)
    ax.set_aspect("equal")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0)
    if row_labels is not None:
        ax.set_yticks(np.arange(n_rows), row_labels, fontweight=row_label_weight, fontsize=label_fontsize)
    else:
        ax.set_yticks([])
    if col_labels is not None:
        if labels_on_top:
            ax.xaxis.tick_top()
        ax.set_xticks(np.arange(n_cols), col_labels, rotation=col_label_rotation, fontsize=label_fontsize,
                      ha="left" if labels_on_top else "right", rotation_mode="anchor")
        for tick, color in zip(ax.get_xticklabels(), col_label_colors or []):
            tick.set_color(resolve_color(color))
    else:
        ax.set_xticks([])
