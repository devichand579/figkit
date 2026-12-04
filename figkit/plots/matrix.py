"""Heatmap and scatter plot types."""

from __future__ import annotations

import numpy as np

from figkit.plots._common import as_1d, as_2d, check_len
from figkit.registry import register_plot
from figkit.style import resolve_color, resolve_colors


@register_plot(
    "heatmap",
    tags=("composition", "matrix"),
    has_legend=False,
    example={"matrix": [[10, 7, 3], [2, 3, 0]], "x_labels": ["Stage 1", "Stage 2", "Stage 3"],
             "y_labels": ["Task A", "Task B"], "cmap": "Reds", "show_totals": True},
)
def heatmap(
    ax,
    matrix: list[list[float]],
    x_labels: list[str] | None = None,
    y_labels: list[str] | None = None,
    cmap: str = "Reds",
    vmin: float | None = None,
    vmax: float | None = None,
    annotate: bool = True,
    fmt: str = "{:.0f}",
    annotate_fontsize: float | None = None,
    colorbar: bool = True,
    cbar_label: str | None = None,
    cbar_ticks: list[float] | None = None,
    grid_color: str = "white",
    grid_width: float = 1.5,
    show_totals: bool = False,
    xtick_rotation: float = 0,
):
    """Matrix of colored cells with optional value annotations and row/column totals.

    Args:
        matrix: 2D values, shape (n_rows, n_cols).
        x_labels: Column labels.
        y_labels: Row labels.
        cmap: Matplotlib colormap name.
        vmin: Lower color limit.
        vmax: Upper color limit.
        annotate: Print each cell's value.
        fmt: Format string for annotations.
        annotate_fontsize: Annotation font size.
        colorbar: Draw a colorbar.
        cbar_label: Colorbar label.
        cbar_ticks: Explicit colorbar ticks.
        grid_color: Color of separators between cells.
        grid_width: Width of cell separators.
        show_totals: Append "(n=…)" row/column sums to the tick labels.
        xtick_rotation: Rotation of column labels in degrees.
    """
    data = as_2d(matrix, "matrix")
    n_rows, n_cols = data.shape
    check_len(x_labels, n_cols, "x_labels")
    check_len(y_labels, n_rows, "y_labels")
    mesh = ax.pcolormesh(data, cmap=cmap, vmin=vmin, vmax=vmax, edgecolors=grid_color, linewidth=grid_width)
    ax.set_xlim(0, n_cols)
    ax.set_ylim(n_rows, 0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0)

    if annotate:
        norm = mesh.norm
        for r in range(n_rows):
            for c in range(n_cols):
                value = data[r, c]
                text_color = "white" if norm(value) > 0.6 else "black"
                ax.text(c + 0.5, r + 0.5, fmt.format(value), ha="center", va="center",
                        color=text_color, fontsize=annotate_fontsize)

    def _with_total(labels, totals):
        return [f"{lbl}\n(n={fmt.format(t)})" for lbl, t in zip(labels, totals)]

    if x_labels is not None:
        xl = _with_total(x_labels, data.sum(axis=0)) if show_totals else x_labels
        ax.set_xticks(np.arange(n_cols) + 0.5, xl, rotation=xtick_rotation)
    else:
        ax.set_xticks([])
    if y_labels is not None:
        yl = _with_total(y_labels, data.sum(axis=1)) if show_totals else y_labels
        ax.set_yticks(np.arange(n_rows) + 0.5, yl)
    else:
        ax.set_yticks([])

    if colorbar:
        cbar = ax.figure.colorbar(mesh, ax=ax)
        cbar.outline.set_visible(False)
        if cbar_label:
            cbar.set_label(cbar_label)
        if cbar_ticks is not None:
            cbar.set_ticks(cbar_ticks)
    return mesh


@register_plot(
    "scatter",
    tags=("distribution", "embedding"),
    example={"x": [[0.1, 0.4, 0.5], [0.7, 0.8, 0.95]], "y": [[0.2, 0.5, 0.3], [0.6, 0.9, 0.7]],
             "labels": ["Group A", "Group B"], "colors": ["red_strong", "blue_main"]},
)
def scatter(
    ax,
    x: list[list[float]] | list[float],
    y: list[list[float]] | list[float],
    labels: list[str] | None = None,
    colors: list[str] | None = None,
    sizes: float = 50,
    alpha: float = 0.7,
    markers: list[str] | None = None,
    edgecolor: str | None = None,
    filled: list[bool] | None = None,
    marker_linewidth: float = 1.2,
    diagonal: bool = False,
):
    """Point clouds, one group per series (a single flat x/y list is one group).

    Hollow markers (filled=false) are the usual way to show a pass/fail split within one color.

    Args:
        x: One list of x coordinates per group (or a single flat list).
        y: Same structure as x.
        labels: Legend label per group.
        colors: Color per group.
        sizes: Marker area.
        alpha: Marker opacity.
        markers: Marker per group.
        edgecolor: Marker edge color.
        filled: Per group, false draws hollow rings in the group color.
        marker_linewidth: Ring width for hollow markers.
        diagonal: Draw a dashed y = x reference line (e.g. predicted vs. measured).
    """
    flat = not isinstance(x[0], (list, tuple, np.ndarray))
    xs = [as_1d(x, "x")] if flat else [as_1d(v, "x") for v in x]
    ys = [as_1d(y, "y")] if flat else [as_1d(v, "y") for v in y]
    check_len(ys, len(xs), "y (number of groups)")
    for xi, yi in zip(xs, ys):
        check_len(yi, len(xi), "each y group")
    check_len(labels, len(xs), "labels")
    check_len(markers, len(xs), "markers")
    check_len(filled, len(xs), "filled")
    cols = resolve_colors(colors, len(xs))
    out = []
    for i, (xi, yi) in enumerate(zip(xs, ys)):
        solid = filled[i] if filled is not None else True
        out.append(ax.scatter(
            xi, yi, s=sizes, alpha=alpha, marker=markers[i] if markers else "o",
            facecolors=cols[i] if solid else "none",
            edgecolors=(resolve_color(edgecolor) if edgecolor else cols[i]) if (edgecolor or not solid) else "none",
            linewidths=marker_linewidth if (edgecolor or not solid) else 0,
            label=labels[i] if labels else None,
        ))
    if diagonal:
        lo = min(min(v.min() for v in xs), min(v.min() for v in ys))
        hi = max(max(v.max() for v in xs), max(v.max() for v in ys))
        ax.plot([lo, hi], [lo, hi], linestyle="--", color="black", alpha=0.4, linewidth=1.5, zorder=0)
    return out
