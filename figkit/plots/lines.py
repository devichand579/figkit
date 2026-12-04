"""Line/trend plot types."""

from __future__ import annotations

import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

from figkit.legend import add_legend_entry
from figkit.plots._common import as_1d, as_2d, check_len
from figkit.registry import register_plot
from figkit.style import resolve_color, resolve_colors


@register_plot(
    "line",
    tags=("trend", "learning_curve"),
    example={"x": [0, 200, 400, 600, 800], "y": [[22, 25.5, 28.2, 29.5, 30.2], [22, 52.5, 56.8, 57.9, 58.5]],
             "labels": ["Baseline", "Ours"], "colors": ["red_soft", "blue_main"], "markers": ["o", "o"],
             "baseline": 22, "baseline_label": "SFT only"},
)
def line(
    ax,
    x: list[float] | list[str],
    y: list[list[float]],
    labels: list[str] | None = None,
    bands: list[list[float]] | None = None,
    errors: list[list[float]] | None = None,
    colors: list[str] | None = None,
    linestyles: list[str] | None = None,
    markers: list[str] | None = None,
    linewidth: float = 3,
    markersize: float = 8,
    band_alpha: float = 0.2,
    capsize: float = 3,
    categorical_x: bool = False,
    cumulative: bool = False,
    fill: bool = False,
    fill_alpha: float = 1.0,
    fill_colors: list[str] | None = None,
    fade: bool = False,
    baseline: float | None = None,
    baseline_label: str | None = None,
):
    """One or more lines over a shared x axis, with optional uncertainty bands.

    Args:
        x: Shared x values; strings (e.g. "2023-05") are plotted as evenly spaced categories.
        y: One list per series, each the same length as x.
        labels: Legend label per series.
        bands: Same shape as y; shaded +/- band around each line (e.g. std).
        errors: Same shape as y; symmetric error bar at each point (e.g. SE across seeds).
        colors: Line color per series.
        linestyles: Matplotlib linestyle per series, e.g. "-", "--".
        markers: Marker per series, e.g. "o", "s"; omit for no markers.
        linewidth: Line width.
        markersize: Marker size.
        band_alpha: Opacity of uncertainty bands.
        capsize: Error-bar cap size.
        categorical_x: Space x evenly and use x values as tick labels (e.g. training steps).
        cumulative: Plot the running sum of each series (cumulative counts).
        fill: Fill the area under each line down to zero.
        fill_alpha: Opacity of the area fill.
        fill_colors: Fill color per series (defaults to the line colors).
        fade: Draw each line with opacity rising left to right (emphasises progression).
        baseline: Draw a dashed horizontal reference line at this y.
        baseline_label: Legend label for the baseline.
    """
    data = as_2d(y, "y")
    n_series, n_pts = data.shape
    check_len(x, n_pts, "x (must match each y series)")
    for seq, name in ((labels, "labels"), (linestyles, "linestyles"), (markers, "markers"), (fill_colors, "fill_colors")):
        check_len(seq, n_series, name)
    if cumulative:
        data = np.cumsum(data, axis=1)
    band = as_2d(bands, "bands") if bands is not None else None
    if band is not None and band.shape != data.shape:
        raise ValueError(f"bands shape {band.shape} must match y shape {data.shape}")
    err = as_2d(errors, "errors") if errors is not None else None
    if err is not None and err.shape != data.shape:
        raise ValueError(f"errors shape {err.shape} must match y shape {data.shape}")

    is_str_x = isinstance(x[0], str)
    xs = np.arange(n_pts) if (categorical_x or is_str_x) else as_1d(x, "x")
    cols = resolve_colors(colors, n_series)
    fills = resolve_colors(fill_colors, n_series) if fill_colors else cols

    if baseline is not None:
        ax.axhline(baseline, color="black", alpha=0.3, linewidth=linewidth, linestyle="--", label=baseline_label)

    if fill:
        for i in np.argsort(-data[:, -1]):
            ax.fill_between(xs, 0, data[i], color=fills[i], alpha=fill_alpha, linewidth=0)
    lines = []
    for i in range(n_series):
        label = labels[i] if labels else None
        style = linestyles[i] if linestyles else "-"
        marker = markers[i] if markers else None
        if band is not None:
            ax.fill_between(xs, data[i] - band[i], data[i] + band[i], color=cols[i], alpha=band_alpha, linewidth=0)
        if err is not None:
            ax.errorbar(xs, data[i], yerr=err[i], fmt="none", ecolor=cols[i], elinewidth=max(1.0, linewidth * 0.6),
                        capsize=capsize, zorder=2.5)
        if fade:
            pts = np.column_stack([xs, data[i]])
            segments = np.stack([pts[:-1], pts[1:]], axis=1)
            rgb = to_rgba(cols[i])[:3]
            seg_colors = [(*rgb, a) for a in np.linspace(0.3, 0.9, len(segments))]
            ax.add_collection(LineCollection(segments, colors=seg_colors, linewidths=linewidth,
                                             linestyles=style, capstyle="round"))
            ax.plot(xs, data[i], linewidth=0, marker=marker, markersize=markersize, color=cols[i])
            if label:
                add_legend_entry(ax, Line2D([0], [0], color=cols[i], linewidth=linewidth, linestyle=style,
                                            marker=marker, markersize=markersize), label)
            ax.autoscale_view()
        else:
            (ln,) = ax.plot(xs, data[i], color=cols[i], linewidth=linewidth, linestyle=style,
                            marker=marker, markersize=markersize, label=label)
            lines.append(ln)

    if categorical_x or is_str_x:
        step = max(1, n_pts // 8) if is_str_x and not categorical_x else 1
        ax.set_xticks(xs[::step], [str(v) for v in list(x)[::step]])
    return lines


@register_plot(
    "event_markers",
    tags=("trend", "annotation"),
    has_legend=False,
    example={"x": ["2023-01", "2023-02", "2023-03"], "y": [1, 3, 6], "events": {"2023-02": "Release A"}},
)
def event_markers(
    ax,
    x: list[float] | list[str],
    y: list[float],
    events: dict[str, str],
    rise: float = 0.1,
    fontsize: float = 11,
    color: str = "black",
):
    """Arrows labelling notable x positions on a curve (e.g. model releases on a timeline).

    Typically layered on a `line` panel via the panel's `layers` list. Add `*` to a label to
    lift it higher (one step per `*`) when labels collide.

    Args:
        x: Same x values as the underlying curve.
        y: Curve heights at each x (already cumulative if the curve is).
        events: Mapping from x value (as string) to label text.
        rise: Arrow length as a fraction of the y range.
        fontsize: Label font size.
        color: Arrow and label color.
    """
    ys = as_1d(y, "y")
    check_len(x, len(ys), "x")
    is_str_x = isinstance(x[0], str)
    index = {str(v): i for i, v in enumerate(x)}
    y0, y1 = ax.get_ylim()
    for key, label in events.items():
        if str(key) not in index:
            raise ValueError(f"event_markers: {key!r} not found in x")
        i = index[str(key)]
        xpos = i if is_str_x else float(x[i])
        lift = (1 + 0.8 * label.count("*")) * rise * (y1 - y0)
        ax.annotate(label.replace("*", ""), xy=(xpos, ys[i]), xytext=(xpos, ys[i] + lift), ha="center",
                    va="bottom", fontsize=fontsize, color=resolve_color(color),
                    arrowprops=dict(arrowstyle="-|>", lw=1.3, color=resolve_color(color), shrinkA=0, shrinkB=0,
                                    mutation_scale=15))
