"""Figure/axes creation and shared axes decoration."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
from matplotlib import pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

from figkit.legend import legend_extras
from figkit.style import resolve_color


def create_subplots(nrows: int = 1, ncols: int = 1, figsize: Sequence[float] | None = None, **kwargs: Any) -> tuple[Figure, np.ndarray]:
    """Return `(fig, axes)` with `axes` always a flat 1D array."""
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, squeeze=False, **kwargs)
    return fig, axes.ravel()


def style_axes(
    ax: Axes,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    xlim: Sequence[float] | None = None,
    ylim: Sequence[float] | None = None,
    xticks: Sequence[float] | None = None,
    yticks: Sequence[float] | None = None,
    xticklabels: Sequence[str] | None = None,
    yticklabels: Sequence[str] | None = None,
    hide_xticks: bool = False,
    hide_yticks: bool = False,
    legend: bool | str | dict[str, Any] = False,
    axis_off: bool = False,
    label_fontsize: float | None = None,
    title_fontsize: float | None = None,
    title_pad: float | None = None,
    title_weight: str | None = None,
    box: bool = False,
    background: str | None = None,
    background_rounded: bool = True,
    background_edge: str | None = "black",
    aspect: str | float | None = None,
    caption: str | None = None,
    caption_fontsize: float | None = None,
    caption_pad: float = 0.04,
) -> Axes:
    """Apply the decorations every panel type shares. `legend` may be True, a loc string, or legend kwargs.

    `box` restores all four spines; `background` paints a (rounded) colored card behind the panel;
    `caption` writes text such as "(a) Human concepts" centered below the panel.
    """
    if background is not None:
        ax.patch.set_visible(False)
        ax.add_patch(FancyBboxPatch(
            (0, 0), 1, 1, transform=ax.transAxes, clip_on=False, zorder=-10,
            boxstyle="round,pad=0.0,rounding_size=0.04" if background_rounded else "square,pad=0",
            facecolor=resolve_color(background), edgecolor=resolve_color(background_edge) or "none",
            linewidth=1.2,
        ))
    if box:
        for spine in ax.spines.values():
            spine.set_visible(True)
    if aspect is not None:
        ax.set_aspect(aspect)
    if caption is not None:
        ax.text(0.5, -caption_pad, caption, transform=ax.transAxes, ha="center", va="top",
                fontsize=caption_fontsize, clip_on=False)
    if title is not None:
        ax.set_title(title, fontsize=title_fontsize, pad=title_pad, fontweight=title_weight)
    if xlabel is not None:
        ax.set_xlabel(xlabel, fontsize=label_fontsize)
    if ylabel is not None:
        ax.set_ylabel(ylabel, fontsize=label_fontsize)
    if xlim is not None:
        ax.set_xlim(xlim)
    if ylim is not None:
        ax.set_ylim(ylim)
    if xticks is not None:
        ax.set_xticks(xticks)
    if yticks is not None:
        ax.set_yticks(yticks)
    if xticklabels is not None:
        ax.set_xticklabels(xticklabels)
    if yticklabels is not None:
        ax.set_yticklabels(yticklabels)
    if hide_xticks:
        ax.set_xticks([])
    if hide_yticks:
        ax.set_yticks([])
    if legend:
        kwargs = legend if isinstance(legend, dict) else ({"loc": legend} if isinstance(legend, str) else {})
        handles, labels = collect_legend_entries([ax])
        ax.legend(handles, labels, **kwargs)
    if axis_off:
        ax.set_axis_off()
    return ax


def collect_legend_entries(axes: Sequence[Axes]) -> tuple[list[Any], list[str]]:
    """Gather unique (handle, label) pairs across axes, in first-seen order."""
    handles, labels, seen = [], [], set()
    for ax in axes:
        entries = list(zip(*ax.get_legend_handles_labels())) + legend_extras(ax)
        for handle, label in entries:
            if label in seen or label.startswith("_"):
                continue
            seen.add(label)
            handles.append(handle)
            labels.append(label)
    return handles, labels


def legend_panel(ax: Axes, source_axes: Sequence[Axes], loc: str = "center", **kwargs: Any) -> Axes:
    """Turn `ax` into a dedicated legend panel built from the entries on `source_axes`."""
    handles, labels = collect_legend_entries(source_axes)
    ax.set_axis_off()
    if handles:
        ax.legend(handles, labels, loc=loc, frameon=False, **kwargs)
    return ax
