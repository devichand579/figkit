"""Self-describing guide for agents: spec syntax, figure families, recipes. Generated from the registry."""

from __future__ import annotations

import inspect

from figkit import spec as spec_module
from figkit.registry import list_plots
from figkit.spec import AXES_KEYS
from figkit.style import PALETTE, STYLE_PRESETS

FAMILIES = [
    ("Quantitative comparison", ("comparison", "ablation", "composition")),
    ("Trends and learning curves", ("trend", "learning_curve")),
    ("Distributions and embeddings", ("distribution", "embedding")),
    ("Matrices and grids", ("matrix", "pass_fail")),
    ("Architecture, pipelines, schematics", ("architecture", "schematic", "concept")),
    ("3D landscapes", ("3d",)),
    ("Text and media", ("text", "media")),
    ("Annotation layers", ("annotation",)),
]

RECIPES = """\
Recipes (combine types; all are panels in one spec):
- Results bar row + shared legend: N `bar` panels (one per metric) + a `legend` panel; style "large", figure size ~[7*N, 6].
- Model-failure matrix with explanations: `cell_grid` panel + `layers: [{type: annotations, params: {items: [callout...]}}]`;
  callout `target: [col, row]` in data coords points at a cell; place boxes with negative/above-1 axes coords for
  headroom and set figure.size tall enough.
- Architecture diagram: one `diagram` panel; nodes with explicit x/y (top-left origin, y down) or auto layout;
  `groups` for dashed containers (`header` adds a filled title band); nodes can embed mini plots
  (`plot: {type: line, ...}`) or images (`image: path`), and `tail: [x, y]` makes a speech bubble. Icons for nodes:
  icon_search + icon_fetch (openly licensed sets), icon_draw (you write an SVG or pixel grid), icon_prepare (any picture).
- Method schematic (e.g. diffusion vs energy): `concept_curve` panels with `axes: {background: <color>, title: ...}`
  and an `annotations` layer for equations ("$...$" mathtext) and labels.
- Energy/loss landscape: `surface3d` (presets or your own z grid) with a descent `path`; pair it with a `diagram`
  panel of step-wise predictions using width_ratios.
- Qualitative concept comparison: 2x2 `wordcloud` panels with `axes: {caption: "(a) ..."}`; style "serif".
- Embedding scatter: `scatter` panels with `filled: [true, false, ...]` for pass/fail, `axes: {box: true}`,
  corner counts via an `annotations` text item with coords "axes", and a bottom `legend` panel spanning all columns
  (`at: [1, [0, 3]]`, params {ncols: 4}).
Workflow: figure_guide -> describe_figure_type(s) -> validate_figure -> render_figure -> inspect preview -> iterate.
"""

DESIGN = """\
## Designing before drawing (learn from papers via alphaXiv)
1. Write the figure's single claim and the argument it makes (how the method works, prior vs. ours, before/after,
   headline result, problem setup, concept, system overview, or an empirical finding); for a results plot, the
   message the reader should take away (gap, ranking, trade-off, scaling trend, ablation, robustness).
2. papers_search(question, keywords) finds 5-15 ranked arXiv papers (needs ALPHAXIV_API_KEY). Search for papers that
   make the same kind of argument, not only the same topic; run one topical and one argument-level query.
3. paper_figures(id, images=False) lists every caption; paper_figures(id, figures=[1, 3]) shows the chosen figures.
4. paper_read(id, queries=[...]) answers how a figure is laid out or what data and axes it plots, with page citations.
Propose 3-5 options (paper, why it fits, panel-by-panel mapping of the user's content), recommend one with an ASCII
sketch, and wait for the user's pick. Borrow layouts, never artwork, and credit the paper. Local figure paths can go
in a figkit `image` panel as a reference while drafting.
"""


def build_guide() -> str:
    plots = list_plots()
    lines = ["# figkit figure guide", "", inspect.getdoc(spec_module) or "", ""]
    lines.append("Panel `axes` keys: " + ", ".join(AXES_KEYS))
    lines.append("Style presets: " + ", ".join(STYLE_PRESETS) + "  (serif = Times-like, matches LaTeX papers)")
    lines.append("Palette names: " + ", ".join(PALETTE))
    lines += ["", "## Figure types by family"]
    seen: set[str] = set()
    for family, tags in FAMILIES:
        members = [p for p in plots if set(p.tags) & set(tags) and p.name not in seen]
        if not members:
            continue
        lines.append(f"\n### {family}")
        for p in members:
            seen.add(p.name)
            extra = f" [projection={p.projection}]" if p.projection else ""
            lines.append(f"- {p.name}{extra}: {p.summary}")
    rest = [p for p in plots if p.name not in seen]
    if rest:
        lines.append("\n### Other / plugins")
        lines += [f"- {p.name}: {p.summary}" for p in rest]
    lines += ["", RECIPES, ANIMATION, DESIGN]
    return "\n".join(lines)


ANIMATION = """\
## GIF animation
Any figure type can animate through render_figure / render_spec_file. Add animation:
  {frames: [{}, {data: {values: [3, 4]}}], fps: 10, loop: 0}
to a base spec whose params use {$ref: values}. Each frame merges dictionaries with the BASE independently;
lists (including panels/layers) replace entirely. Complete frame specs also work without base panels.
No interpolation: supply every desired frame. Plugins, $file assets and all plot types work as usual.
animation settings: fps OR duration (milliseconds scalar/list); loop (0 forever, null once, positive repeat count);
size [width,height] pixels (fit/pad); background (Pillow color or null transparent); colors 2-256;
dither true, optimize false, disposal 2 (clear). Defaults: 10 fps, infinite loop, white background, 256 colors.
Timing rounds to 10 ms. GIF supports binary alpha only; identical frames can merge while retaining duration.
Keep figure.size and axes limits fixed; without animation.size all frames must have equal dimensions.
output defaults: formats [gif], dpi 100. Extra formats save the first frame. tight_bbox must be false.
validate_figure checks every frame and setting. MCP previews show the first frame; open the GIF for playback.
Existing images: images_to_gif(paths, name, settings, preview, base_dir), or
CLI: figkit gif frame1.png frame2.png -o movie.gif --fps 10 --loop 0.
Python: save_gif(iterable_of_Pillow_images_or_paths, out_path, **settings).
All frames are held in memory; choose reasonable dimensions and frame counts.
"""
