"""House style: palette, style presets, and rcParams configuration."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any, Mapping

import matplotlib as mpl
import numpy as np
from matplotlib.colors import to_rgba

PALETTE: dict[str, str] = {
    "blue_main": "#0F4D92",
    "blue_secondary": "#3775BA",
    "green_1": "#DDF3DE",
    "green_2": "#AADCA9",
    "green_3": "#8BCF8B",
    "red_1": "#F6CFCB",
    "red_2": "#E9A6A1",
    "red_soft": "#D88F8A",
    "red_strong": "#B64342",
    "neutral": "#CFCECE",
    "gray_dark": "#4D4D4D",
    "highlight": "#FFD700",
    "teal": "#42949E",
    "violet": "#9A4D8E",
}

DEFAULT_COLORS: list[str] = [
    PALETTE["blue_main"],
    PALETTE["green_3"],
    PALETTE["red_strong"],
    PALETTE["teal"],
    PALETTE["violet"],
    PALETTE["neutral"],
]


@dataclass(frozen=True)
class FigureStyle:
    font_size: float = 16
    axes_linewidth: float = 2.5
    use_tex: bool = False
    # Arial first: macOS ships Helvetica as a .ttc whose bold face matplotlib cannot select.
    font_family: tuple[str, ...] = ("Arial", "Helvetica", "DejaVu Sans", "sans-serif")
    extra_rcparams: dict[str, Any] = field(default_factory=dict)


STYLE_PRESETS: dict[str, FigureStyle] = {
    # Ultra-wide multi-metric bar panels (ImmunoStruct, Brainteaser).
    "large": FigureStyle(font_size=24, axes_linewidth=3),
    # Single-panel paper subfigures and line plots.
    "default": FigureStyle(),
    # Dense multi-panel grids and trend plots.
    "compact": FigureStyle(font_size=15, axes_linewidth=2),
    # Times-like text matching LaTeX paper bodies; good for diagrams and schematics.
    "serif": FigureStyle(
        font_size=14,
        axes_linewidth=1.5,
        font_family=("Times New Roman", "Times", "STIXGeneral", "DejaVu Serif", "serif"),
        extra_rcparams={"mathtext.fontset": "stix"},
    ),
}


def resolve_style(style: FigureStyle | str | Mapping[str, Any] | None) -> FigureStyle:
    """Accept a FigureStyle, a preset name, or a dict of overrides (optionally with `preset`)."""
    if style is None:
        return STYLE_PRESETS["default"]
    if isinstance(style, FigureStyle):
        return style
    if isinstance(style, str):
        if style not in STYLE_PRESETS:
            raise ValueError(f"Unknown style preset {style!r}; choose from {sorted(STYLE_PRESETS)}")
        return STYLE_PRESETS[style]
    overrides = dict(style)
    base = resolve_style(overrides.pop("preset", None))
    if "font_family" in overrides:
        overrides["font_family"] = tuple(overrides["font_family"])
    unknown = set(overrides) - set(asdict(base))
    if unknown:
        raise ValueError(f"Unknown style fields: {sorted(unknown)}")
    return replace(base, **overrides)


def apply_publication_style(style: FigureStyle | str | Mapping[str, Any] | None = None) -> FigureStyle:
    resolved = resolve_style(style)
    mpl.rcParams.update(
        {
            "font.family": list(resolved.font_family),
            "font.size": resolved.font_size,
            "axes.linewidth": resolved.axes_linewidth,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "legend.frameon": False,
            "text.usetex": resolved.use_tex,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "mathtext.fontset": "dejavusans",
            **resolved.extra_rcparams,
        }
    )
    return resolved


def resolve_color(color: str | None) -> str | None:
    """Map palette names (e.g. `blue_main`) to hex; pass other matplotlib colors (and None) through."""
    return PALETTE.get(color, color) if isinstance(color, str) else color


def is_dark(color: str) -> bool:
    r, g, b, _ = to_rgba(resolve_color(color))
    return 0.299 * r + 0.587 * g + 0.114 * b < 0.5


def resolve_colors(colors: list[str] | None, n: int) -> list[str]:
    if colors is None:
        return [DEFAULT_COLORS[i % len(DEFAULT_COLORS)] for i in range(n)]
    if len(colors) < n:
        raise ValueError(f"Need {n} colors, got {len(colors)}")
    return [resolve_color(c) for c in colors[:n]]


def alpha_ramp(color: str, n: int, low: float = 0.2, high: float = 1.0) -> list[tuple[float, float, float, float]]:
    """One hue at increasing opacity: the repo's encoding for ablation completeness."""
    r, g, b, _ = to_rgba(resolve_color(color))
    if n == 1:
        return [(r, g, b, high)]
    return [(r, g, b, float(a)) for a in np.clip(np.linspace(low, high, n), 0.0, 1.0)]
