"""Radar (spider) plot type."""

from __future__ import annotations

import numpy as np

from figkit.plots._common import as_2d, check_len
from figkit.registry import register_plot
from figkit.style import resolve_colors


@register_plot(
    "radar",
    projection="polar",
    tags=("comparison", "multi_benchmark"),
    example={"axes": ["POPE", "MathVista", "MMBench", "MMMU"],
             "values": [[82.8, 48.0, 71.2, 40.1], [86.9, 49.5, 72.5, 43.0]],
             "labels": ["DPO", "Ours"], "colors": ["red_soft", "blue_main"],
             "ranges": [[75, 90], [40, 55], [65, 80], [35, 50]]},
)
def radar(
    ax,
    axes: list[str],
    values: list[list[float]],
    labels: list[str] | None = None,
    colors: list[str] | None = None,
    ranges: list[list[float]] | None = None,
    levels: int = 4,
    inner_radius: float = 0.25,
    fill_alpha: float = 0.05,
    linewidth: float = 2,
    show_tick_values: bool = True,
    tick_fontsize: float = 11,
    label_fontsize: float = 13,
    label_offset: float = 0.12,
):
    """Radar chart where every spoke has its own value range, so benchmarks on different scales share one plot.

    Args:
        axes: Spoke label per metric/benchmark (newlines allowed).
        values: Shape (n_series, n_axes).
        labels: Legend label per series.
        colors: Color per series.
        ranges: [min, max] per spoke; defaults to the data range on that spoke with padding.
        levels: Number of concentric reference polygons.
        inner_radius: Radius (0-1) where each spoke's minimum sits; keeps low values off the center.
        fill_alpha: Opacity of polygon fills.
        linewidth: Polygon line width.
        show_tick_values: Print each spoke's level values along the spoke.
        tick_fontsize: Font size of spoke level values.
        label_fontsize: Font size of spoke labels.
        label_offset: Distance of spoke labels beyond the outer ring.
    """
    data = as_2d(values, "values")
    n_series, n_axes = data.shape
    check_len(axes, n_axes, "axes (must match values columns)")
    check_len(labels, n_series, "labels")
    check_len(ranges, n_axes, "ranges")
    if ranges is None:
        lo, hi = np.nanmin(data, axis=0), np.nanmax(data, axis=0)
        pad = np.where(hi > lo, 0.25 * (hi - lo), 1.0)
        rng = np.stack([lo - pad, hi + pad], axis=1)
    else:
        rng = np.asarray(ranges, dtype=float)

    def to_radius(v, i):
        lo_i, hi_i = rng[i]
        frac = 0.5 if hi_i <= lo_i else np.clip((v - lo_i) / (hi_i - lo_i), 0, 1)
        return inner_radius + (1 - inner_radius) * frac

    angles = np.linspace(0, 2 * np.pi, n_axes, endpoint=False)
    closed = np.append(angles, angles[0])
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_ylim(0, 1)
    ax.grid(False)
    ax.spines["polar"].set_visible(False)
    ax.set_xticks(angles, [""] * n_axes)
    ax.set_yticks([])

    for k in range(levels):
        r = inner_radius + (1 - inner_radius) * k / max(levels - 1, 1)
        ax.plot(closed, np.full(n_axes + 1, r), color="k", linewidth=0.8 if k == levels - 1 else 0.5, zorder=1)
    for a in angles:
        ax.plot([a, a], [inner_radius, 1], color="gray", linewidth=0.5, zorder=1)

    cols = resolve_colors(colors, n_series)
    for s in range(n_series):
        r = np.array([to_radius(v, i) for i, v in enumerate(data[s])])
        ax.plot(closed, np.append(r, r[0]), color=cols[s], linewidth=linewidth, label=labels[s] if labels else None, zorder=3)
        ax.fill(closed, np.append(r, r[0]), color=cols[s], alpha=fill_alpha, zorder=2)
        ax.scatter(angles, r, color=cols[s], s=18, zorder=4)

    for i, (a, name) in enumerate(zip(angles, axes)):
        dx, dy = np.sin(a), np.cos(a)
        ha = "left" if dx > 0.1 else "right" if dx < -0.1 else "center"
        va = "bottom" if dy > 0.1 else "top" if dy < -0.1 else "center"
        ax.text(a, 1 + label_offset, name, ha=ha, va=va, fontsize=label_fontsize, clip_on=False)
        if show_tick_values:
            for k in range(1, levels):
                frac = k / max(levels - 1, 1)
                value = rng[i, 0] + frac * (rng[i, 1] - rng[i, 0])
                ax.text(a, inner_radius + (1 - inner_radius) * frac + 0.03, f"{value:g}" if value == int(value) else f"{value:.1f}",
                        fontsize=tick_fontsize, ha="center", va="center", color="dimgray", clip_on=False)
