"""Bar-family plot types."""

from __future__ import annotations

import numpy as np
from matplotlib.patches import Patch

from figkit.legend import add_legend_entry
from figkit.plots._common import annotate_bars, as_1d, as_2d, check_len, tight_limits
from figkit.registry import register_plot
from figkit.style import alpha_ramp, resolve_colors


@register_plot(
    "bar",
    tags=("comparison",),
    example={"values": [0.71, 0.78, 0.84], "labels": ["Baseline A", "Baseline B", "Ours"],
             "errors": [0.02, 0.01, 0.01], "colors": ["red_2", "green_3", "blue_main"], "auto_ylim": True},
)
def bar(
    ax,
    values: list[float],
    labels: list[str] | None = None,
    errors: list[float] | None = None,
    colors: list[str] | None = None,
    hatches: list[str] | None = None,
    show_xticklabels: bool = False,
    edgecolor: str | None = None,
    linewidth: float = 1.5,
    capsize: float = 5,
    annotate: bool = False,
    fmt: str = "{:.2f}",
    auto_ylim: bool = False,
):
    """One bar per method for a single metric (the ImmunoStruct comparison panel).

    Labels go to the legend by default, so several metric panels can share one legend panel.

    Args:
        values: One value per bar.
        labels: Name per bar; used for the legend (and x tick labels if show_xticklabels).
        errors: Symmetric error bar per bar (e.g. std).
        colors: Color per bar; palette names like "blue_main" or any matplotlib color.
        hatches: Hatch pattern per bar for print-safe separation, e.g. "/", "\\\\", "x".
        show_xticklabels: Put labels under bars instead of relying on the legend.
        edgecolor: Bar edge color; "black" gives the strong-edge look.
        linewidth: Bar edge width when edgecolor is set.
        capsize: Error-bar cap size.
        annotate: Print values above bars.
        fmt: Format string for annotations.
        auto_ylim: Tighten y-limits around the data to emphasise differences.
    """
    vals = as_1d(values, "values")
    n = len(vals)
    for seq, name in ((labels, "labels"), (errors, "errors"), (hatches, "hatches")):
        check_len(seq, n, name)
    errs = as_1d(errors, "errors") if errors is not None else None
    x = np.arange(n)
    bars = ax.bar(
        x, vals, yerr=errs, capsize=capsize, color=resolve_colors(colors, n),
        edgecolor=edgecolor, linewidth=linewidth if edgecolor else 0,
        label=list(labels) if labels is not None and not show_xticklabels else None,
    )
    if hatches:
        for rect, h in zip(bars, hatches):
            rect.set_hatch(h)
    if show_xticklabels and labels is not None:
        ax.set_xticks(x, labels)
    else:
        ax.set_xticks([])
    if annotate:
        annotate_bars(ax, bars, fmt=fmt, errors=errs)
    if auto_ylim:
        ax.set_ylim(tight_limits(vals, errs))
    return bars


@register_plot(
    "grouped_bar",
    tags=("comparison",),
    example={"categories": ["Acc", "F1", "AUROC"], "series": [[0.81, 0.62, 0.88], [0.86, 0.70, 0.91]],
             "labels": ["Baseline", "Ours"], "colors": ["red_2", "blue_main"], "annotate": True},
)
def grouped_bar(
    ax,
    categories: list[str],
    series: list[list[float]],
    labels: list[str],
    errors: list[list[float]] | None = None,
    colors: list[str] | None = None,
    hatches: list[str] | None = None,
    group_width: float = 0.8,
    edgecolor: str | None = "black",
    linewidth: float = 1.5,
    capsize: float = 4,
    annotate: bool = False,
    fmt: str = "{:.2f}",
    annotate_fontsize: float | None = None,
    auto_ylim: bool = False,
):
    """Groups of bars: one group per category, one bar per series within each group.

    Args:
        categories: X-axis group labels.
        series: One list per series, each with one value per category.
        labels: Legend label per series.
        errors: Same shape as series; symmetric error bars.
        colors: Color per series.
        hatches: Hatch per series.
        group_width: Fraction of each category slot filled by its bars.
        edgecolor: Bar edge color (None for no edges).
        linewidth: Bar edge width.
        capsize: Error-bar cap size.
        annotate: Print values above bars.
        fmt: Format string for annotations.
        annotate_fontsize: Font size for annotations.
        auto_ylim: Tighten y-limits around the data.
    """
    data = as_2d(series, "series")
    n_series, n_cat = data.shape
    check_len(categories, n_cat, "categories (must match series columns)")
    check_len(labels, n_series, "labels")
    check_len(hatches, n_series, "hatches")
    errs = as_2d(errors, "errors") if errors is not None else None
    if errs is not None and errs.shape != data.shape:
        raise ValueError(f"errors shape {errs.shape} must match series shape {data.shape}")

    width = group_width / n_series
    x = np.arange(n_cat)
    cols = resolve_colors(colors, n_series)
    containers = []
    for i in range(n_series):
        offset = (i - (n_series - 1) / 2) * width
        bars = ax.bar(
            x + offset, data[i], width, yerr=None if errs is None else errs[i], capsize=capsize,
            color=cols[i], hatch=hatches[i] if hatches else None, label=labels[i],
            edgecolor=edgecolor, linewidth=linewidth if edgecolor else 0,
        )
        if annotate:
            annotate_bars(ax, bars, fmt=fmt, fontsize=annotate_fontsize, errors=None if errs is None else errs[i])
        containers.append(bars)
    ax.set_xticks(x, categories)
    if auto_ylim:
        ax.set_ylim(tight_limits(data, errs))
    return containers


@register_plot(
    "hbar",
    tags=("ablation",),
    has_legend=False,
    example={"values": [0.78, 0.81, 0.83, 0.86], "labels": ["Base", "+ A", "+ A + B", "+ A + B + C"],
             "errors": [0.01, 0.01, 0.01, 0.01], "xlim_auto": True},
)
def hbar(
    ax,
    values: list[float],
    labels: list[str],
    errors: list[float] | None = None,
    color: str = "blue_secondary",
    colors: list[str] | None = None,
    alpha_low: float = 0.2,
    edgecolor: str | None = None,
    capsize: float = 5,
    annotate: bool = False,
    fmt: str = "{:.3f}",
    show_yticklabels: bool = True,
    xlim_auto: bool = False,
):
    """Horizontal bars; by default one hue at rising opacity to encode ablation completeness.

    Bars are drawn bottom-to-top in the given order, so list the fullest model last.

    Args:
        values: One value per row.
        labels: Row label per bar (y tick labels).
        errors: Symmetric error per bar.
        color: Base hue for the opacity ramp (ignored when colors is given).
        colors: Explicit color per bar instead of the opacity ramp.
        alpha_low: Opacity of the first bar in the ramp (last bar is fully opaque).
        edgecolor: Bar edge color.
        capsize: Error-bar cap size.
        annotate: Print values at bar ends.
        fmt: Format string for annotations.
        show_yticklabels: Hide labels on panels that share rows with a labelled panel.
        xlim_auto: Tighten x-limits around the data.
    """
    vals = as_1d(values, "values")
    n = len(vals)
    check_len(labels, n, "labels")
    check_len(errors, n, "errors")
    errs = as_1d(errors, "errors") if errors is not None else None
    cols = resolve_colors(colors, n) if colors is not None else alpha_ramp(color, n, low=alpha_low)
    y = np.arange(n)
    bars = ax.barh(y, vals, xerr=errs, color=cols, ecolor="k", capsize=capsize, edgecolor=edgecolor)
    if show_yticklabels:
        ax.set_yticks(y, labels)
    else:
        ax.set_yticks([])
    if annotate:
        annotate_bars(ax, bars, fmt=fmt, errors=errs)
    if xlim_auto:
        ax.set_xlim(tight_limits(vals, errs))
    return bars


@register_plot(
    "stacked_bar",
    tags=("composition",),
    example={"values": [[0.3, 0.1, 0.6], [0.2, 0.1, 0.7]], "bar_labels": ["Model A", "Model B"],
             "components": ["Type 1", "Type 2", "Other"], "hatches": ["/", "\\\\", ""], "color_by": "component"},
)
def stacked_bar(
    ax,
    values: list[list[float]],
    components: list[str],
    bar_labels: list[str] | None = None,
    colors: list[str] | None = None,
    hatches: list[str] | None = None,
    color_by: str = "component",
    edgecolor: str = "black",
    linewidth: float = 1.5,
    show_xticklabels: bool = False,
    horizontal: bool = False,
    annotate_first: bool = False,
    fmt: str = "{:.3f}",
    annotate_fontsize: float | None = None,
):
    """Stacked bars showing how each bar's total splits into components (the Brainteaser breakdown).

    With color_by="bar", bars are colored per method and components are told apart by hatch;
    legend entries are added for both, ready for a legend panel.

    Args:
        values: Shape (n_bars, n_components); each row stacks bottom-to-top (left-to-right when horizontal).
        components: Name per component (stack layer).
        bar_labels: Name per bar.
        colors: Per component (color_by="component") or per bar (color_by="bar").
        hatches: Hatch per component.
        color_by: "component" or "bar".
        edgecolor: Segment edge color.
        linewidth: Segment edge width.
        show_xticklabels: Put bar_labels on the category axis instead of in the legend.
        horizontal: Draw bars as rows, the first bar on top.
        annotate_first: Print the bottom segment's value inside it (gold outlined text).
        fmt: Format string for annotations.
        annotate_fontsize: Font size for annotations.
    """
    data = as_2d(values, "values")
    n_bars, n_comp = data.shape
    check_len(components, n_comp, "components")
    check_len(bar_labels, n_bars, "bar_labels")
    check_len(hatches, n_comp, "hatches")
    if color_by not in ("component", "bar"):
        raise ValueError('color_by must be "component" or "bar"')
    if horizontal and annotate_first:
        raise ValueError("annotate_first works with vertical bars only")

    x = np.arange(n_bars)[::-1] if horizontal else np.arange(n_bars)
    draw = ax.barh if horizontal else ax.bar
    bottoms = np.zeros(n_bars)
    containers = []
    bar_colors = resolve_colors(colors, n_bars) if color_by == "bar" else None
    comp_colors = resolve_colors(colors, n_comp) if color_by == "component" else None
    for j in range(n_comp):
        bars = draw(
            x, data[:, j], **{"left" if horizontal else "bottom": bottoms}, color=comp_colors[j] if comp_colors else bar_colors,
            hatch=hatches[j] if hatches else None, edgecolor=edgecolor, linewidth=linewidth,
            label=components[j] if color_by == "component" else None,
        )
        containers.append(bars)
        bottoms = bottoms + data[:, j]

    if color_by == "bar" and bar_labels is not None and not show_xticklabels:
        for c, lbl in zip(bar_colors, bar_labels):
            add_legend_entry(ax, Patch(facecolor=c, edgecolor=edgecolor, linewidth=linewidth), lbl)
    if color_by == "bar":
        for j, comp in enumerate(components):
            add_legend_entry(ax, Patch(facecolor="white", edgecolor=edgecolor,
                                       hatch=hatches[j] if hatches else None), comp)

    if annotate_first:
        annotate_bars(ax, containers[0], fmt=fmt, position="inside", fontsize=annotate_fontsize)
    set_ticks = ax.set_yticks if horizontal else ax.set_xticks
    if show_xticklabels and bar_labels is not None:
        set_ticks(x, bar_labels)
    else:
        set_ticks([])
    return containers
