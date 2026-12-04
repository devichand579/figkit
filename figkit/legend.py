"""Proxy legend entries that plot types can attach to an Axes without drawing them."""

from __future__ import annotations

from typing import Any

from matplotlib.axes import Axes

LEGEND_EXTRAS_ATTR = "_figkit_legend_extras"


def add_legend_entry(ax: Axes, handle: Any, label: str) -> None:
    """Attach a proxy legend entry that isn't drawn on the axes (e.g. hatch-only swatches)."""
    extras = getattr(ax, LEGEND_EXTRAS_ATTR, [])
    extras.append((handle, label))
    setattr(ax, LEGEND_EXTRAS_ATTR, extras)


def legend_extras(ax: Axes) -> list[tuple[Any, str]]:
    return getattr(ax, LEGEND_EXTRAS_ATTR, [])
