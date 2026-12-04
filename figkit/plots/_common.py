"""Helpers shared by built-in plot types."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
from matplotlib import patheffects
from matplotlib.axes import Axes
from matplotlib.container import BarContainer


def as_1d(values: Any, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be 1D, got shape {arr.shape}")
    return arr


def as_2d(values: Any, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 1:
        arr = arr[None, :]
    if arr.ndim != 2:
        raise ValueError(f"{name} must be 2D, got shape {arr.shape}")
    return arr


def check_len(seq: Sequence[Any] | None, n: int, name: str) -> None:
    if seq is not None and len(seq) != n:
        raise ValueError(f"{name} must have length {n}, got {len(seq)}")


def tight_limits(values: np.ndarray, errors: np.ndarray | None = None, margin: float = 0.15) -> tuple[float, float]:
    """Range that emphasises differences instead of starting at zero."""
    lo = np.nanmin(values - (errors if errors is not None else 0))
    hi = np.nanmax(values + (errors if errors is not None else 0))
    span = hi - lo if hi > lo else max(abs(hi), 1.0)
    return lo - margin * span, hi + margin * span


def annotate_bars(
    ax: Axes,
    bars: BarContainer,
    fmt: str = "{:.2f}",
    fontsize: float | None = None,
    position: str = "above",
    color: str | None = None,
    padding: float = 3,
    errors: Sequence[float] | np.ndarray | None = None,
) -> None:
    """Write each bar's value on it. `position="inside"` uses the gold-on-black outline style.

    Pass the bars' `errors` so outside labels clear the error-bar caps.
    """
    horizontal = getattr(bars, "orientation", "vertical") == "horizontal"
    for k, rect in enumerate(bars):
        err = float(errors[k]) if errors is not None else 0.0
        value = rect.get_width() if horizontal else rect.get_height()
        text = fmt.format(value)
        if position == "inside":
            x = rect.get_x() + rect.get_width() / 2
            y = rect.get_y() + rect.get_height() / 2
            ax.text(
                x, y, text, ha="center", va="center", fontsize=fontsize, color=color or "#FFD700",
                path_effects=[patheffects.Stroke(linewidth=3, foreground="black"), patheffects.Normal()],
            )
        elif horizontal:
            ax.annotate(text, (rect.get_x() + rect.get_width() + err, rect.get_y() + rect.get_height() / 2),
                        xytext=(padding, 0), textcoords="offset points", ha="left", va="center",
                        fontsize=fontsize, color=color)
        else:
            ax.annotate(text, (rect.get_x() + rect.get_width() / 2, rect.get_y() + rect.get_height() + err),
                        xytext=(0, padding), textcoords="offset points", ha="center", va="bottom",
                        fontsize=fontsize, color=color)

