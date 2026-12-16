"""figkit: end-to-end paper figures, from design to vector PDF, in the figures4papers house style.

Design: `figkit.papers` finds and reads arXiv papers through alphaXiv and fetches their real figures
(arXiv HTML, or crops of the PDF), so a figure can be modelled on papers that make the same kind of argument.
Build: a plot-type registry rendered from declarative specs, used below; `figkit.icons` supplies icons for diagram
nodes (cleaned-up pictures, openly licensed icon sets, or icons drawn as SVG or pixel grids). `figkit.mcp_server` exposes it all.

Python use:

    import figkit
    figkit.apply_publication_style("large")
    fig, axes = figkit.create_subplots(1, 2, figsize=(12, 5))
    figkit.plot("bar", axes[0], values=[0.7, 0.8], labels=["A", "Ours"])
    figkit.legend_panel(axes[1], axes[:1])
    figkit.finalize_figure(fig, "figures/demo", formats=["png", "pdf"])

Spec use: `figkit.render_spec("spec.yaml")` or `figkit render spec.yaml` (see figkit.spec).
New plot types: decorate `fn(ax, **params)` with `@figkit.register_plot("name")`.
"""

from typing import Any

from figkit.export import finalize_figure
from figkit.animation import render_animation
from figkit.gif import save_gif
from figkit.layout import collect_legend_entries, create_subplots, legend_panel, style_axes
from figkit.legend import add_legend_entry
from figkit.plots._common import annotate_bars
from figkit.registry import get_plot, list_plots, load_plugin, register_plot
from figkit.spec import build_figure, load_spec, render_spec, validate_spec
from figkit.style import DEFAULT_COLORS, PALETTE, STYLE_PRESETS, FigureStyle, alpha_ramp, apply_publication_style

__version__ = "0.2.0"


def plot(plot_type: str, ax: Any, **params: Any) -> Any:
    """Draw registered plot type `plot_type` onto `ax` (params are validated first)."""
    return get_plot(plot_type)(ax, **params)


__all__ = [
    "DEFAULT_COLORS", "PALETTE", "STYLE_PRESETS", "FigureStyle", "add_legend_entry", "alpha_ramp",
    "annotate_bars", "apply_publication_style", "build_figure", "collect_legend_entries", "create_subplots",
    "finalize_figure", "get_plot", "legend_panel", "list_plots", "load_plugin", "load_spec", "plot",
    "register_plot", "render_spec", "render_animation", "save_gif", "style_axes", "validate_spec",
]
