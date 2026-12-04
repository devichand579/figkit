---
name: scientific-figure-making
description: >-
  End-to-end figure making for ML/science papers. Designs figures by finding papers
  that make the same kind of argument through alphaXiv (search and page-level reading
  of any arXiv paper) and looking at their real figures (from arXiv HTML or the PDF), then builds
  any publication figure (bars, trends, scatter, heatmaps, radar, architecture
  diagrams, outcome grids with callouts, concept schematics, 3D energy landscapes, word
  clouds, multi-panel layouts) as vector PDFs with figkit (declarative specs, an MCP
  server, the figures4papers house style), with icons for diagrams (cleaned-up pictures,
  openly licensed icon sets, or icons you draw). Use when the user asks to design, sketch,
  find templates for, create, or finalize paper figures, or to decide how to plot a
  result. Do not use for interactive dashboards or web viz (Plotly, Altair, Bokeh),
  animations, exploratory-only plots without a publication target, or geographic mapping.
---

# Scientific figure making

Two stages, one toolset (the `figkit` MCP server or the `figkit` CLI):

1. **Design**: find how papers that make the *same kind of argument* drew it, propose options, let the user pick.
2. **Build**: write a figkit spec, render it to PDF/PNG, look at it, iterate.

| Tool (MCP / CLI) | Does | Needs key |
|---|---|---|
| `papers_search` / `figkit papers search` | alphaXiv search over arXiv: 5-15 ranked papers with `[ID=...]` handles | yes |
| `paper_figures` / `figkit papers figures` | every figure caption of a paper, and the figures themselves inline (arXiv HTML, else cropped from the PDF) | no |
| `paper_read` / `figkit papers read` | the PDF pages that answer your questions, with page numbers to cite | yes |
| `icon_search`, `icon_fetch` / `figkit icons search`, `fetch` | openly licensed icons by name, with their license (Build) | no |
| `icon_draw` / `figkit icons draw` | an original icon you write as SVG or a pixel grid, saved as a transparent PNG (Build) | no |
| `icon_prepare` / `figkit icons prepare` | any picture or sheet into transparent, trimmed, optionally recolored icons (Build) | no |

The paper key is `ALPHAXIV_API_KEY` (alphaXiv Settings > MCP/API). For a results plot whose form is already clear (a bar chart of scores, a training curve), skip to Build. Open `references/` only as needed.

## Stage 1: Design

1. **Decide what the figure must argue.** Read the user's draft and write the single claim, and the kind of argument the figure makes:

   | argument | the figure says… | figkit |
   |---|---|---|
   | pipeline / overview | here is how our method (or system) works | `diagram` (nodes, `groups`, edges; plots or images inside nodes) |
   | prior vs. ours | existing approaches do X; we do Y | two panels (`diagram`, `cell_grid`, or `concept_curve`) + `annotations` with check/cross callouts |
   | before / after | input or baseline output vs. our output | `image` panels in a grid, or `cell_grid` rows |
   | headline result | look at this result | `scatter` / `bar` / `grouped_bar` with ours highlighted, `annotations` for the number |
   | problem setup | here is the task or failure mode we address | `diagram` or `image` + `annotations` on the failure case |
   | concept | here is the intuition | `concept_curve`, `surface3d`, or a minimal `diagram` |
   | finding | we found this phenomenon | `line` / `heatmap` / `scatter`, `annotations` on the surprise |

   For a results plot, name the **message** first; the chart follows: a gap between few methods (`bar`, `grouped_bar`), a ranking of many (`hbar`), a trade-off (`scatter` with the frontier), a scaling trend (`line` on log axes), an ablation (`hbar` with an opacity ramp, `stacked_bar`), robustness or sensitivity (`line` with bands, `heatmap`), many benchmarks at once (`radar`).
2. **Find papers that argue the same way.** Run two `papers_search` calls: one topical (`"one-step diffusion distillation"`, keywords `["distillation"]`) and one at the level of the argument from any field (`"replace iterative sampling with a single step"`). Pass exact terms as keywords, never guessed expansions; set `prioritize="popular"` for well-known templates or `"recency"` for the newest work.
3. **Skim, then look.** `paper_figures(id, images=False)` lists every caption, so you can pick the right figure from several papers cheaply; then `paper_figures(id, figures=[1])` shows it. When arXiv's HTML lacks figures, they are cropped from the PDF, numbered as in the paper.
4. **Ask how it is built** when the image alone is not enough: `paper_read(id, queries=["How is Figure 1 laid out?", "What data and axes does Figure 3 plot?", "Which baselines are compared?"])`. Batch every question for one paper into one call.
5. **Return 3-5 templates**, each with title, link, why it makes the user's argument, and a panel-by-panel mapping of the user's content. End with one recommended pick and an ASCII sketch of it filled with the user's content. **Stop and let the user choose.**
6. **Build the pick** (Stage 2). Borrow the layout and argument, never the artwork, and tell the user which paper to credit.

## Stage 2: Build with figkit

With the MCP server, call `figure_guide` first, then `list_figure_types` / `describe_figure_type` (exact params) and `example_figure_spec` (a working starter), `validate_figure`, and `render_figure` (or `quick_plot` for a single panel; `render_spec_file` re-renders a spec saved on disk). Renders return a PNG preview; look at it before reporting done.

Otherwise use the CLI:

1. **Install once** from the repo root: `pip install -e .` (gives the `figkit` command; `python -m figkit.cli` works without installing).
2. **Discover** plot types and their params; never guess param names:
   - `figkit list --json`
   - `figkit describe <type> --json` (params, types, defaults, help, a working example)
   - `figkit info --json` (palette names, style presets, panel `axes` keys)
3. **Scaffold** a starter: `figkit example <type> -o figures/PROJECT/figure.yaml`.
4. **Fill in data**, then `figkit validate <spec> --json`. Fix every reported error; messages list accepted keys.
5. **Render**: `figkit render <spec> --json`, which returns `{"ok": true, "files": [...]}`. Open the PNG and check it visually (overlaps, clipped labels, legend placement) before reporting done.

On failure every command returns `{"ok": false, "errors": [...]}` with exit code 1.

## Spec in brief

```yaml
style: large                       # large | default | compact | serif, or {preset: large, font_size: 20}
data: {methods: [A, B, Ours]}      # reuse values anywhere with {$ref: methods}
figure: {size: [28, 6], grid: [1, 4]}
panels:
  - type: bar                      # any registered type
    id: auroc
    at: [0, 0]                     # optional; [row, col] or [[r0, r1], [c0, c1]] spans (end-exclusive)
    params: {values: [0.7, 0.8, 0.9], labels: {$ref: methods}, colors: [red_2, green_3, blue_main]}
    axes: {ylabel: AUROC, ylim: [0.5, 1.0]}
    layers: [{type: event_markers, params: {...}}]   # draw more types on the same axes
  - type: legend                   # dedicated legend panel; `from: [auroc]` to pick sources
output: {path: figures/comparison, formats: [png, pdf], dpi: 300}
```

Relative paths (output, plugins, images, `$file` data) resolve against the spec file's folder. Colors accept palette names (`blue_main`, `red_2`, …) or any matplotlib color. Load data from files with `{$file: results.json, key: a.b}`, `{$file: scores.csv, column: auroc}`, or `{$file: emb.npy}`. Use `style: serif` for Times-like figures that match LaTeX papers.

## Choosing a type

- Architecture, pipelines, flowcharts: `diagram`. Nodes take `x, y, w, h` in data units (top-left origin, y down) or are auto-laid out from edges; `groups` draw labeled boxes around nodes (`header` adds a filled title band); a node can hold `image` or `plot: {type, params}` (mini-plots inside boxes), and `tail: [x, y]` turns a box into a speech bubble.
- Icons for diagram nodes: `icon_search` + `icon_fetch` for openly licensed icons (credit the set's license), `icon_draw` for an original icon you write yourself (SVG for flat or line styles, a pixel grid plus palette for pixel art; reuse the figure's palette, check the preview, redraw if needed), and `icon_prepare` to cut any picture or sheet into transparent icons or recolor one icon into a set.
- Per-item pass/fail matrices: `cell_grid`, then an `annotations` layer with `callout` items pointing at cells.
- Concept schematics (loss/energy curves, denoising paths): `concept_curve` with `marks` and `fan`; panel `axes: {background: color, caption: "(a) ..."}` for card-style panels.
- Energy landscapes: `surface3d` with a `path` for the optimization trajectory.
- Word clouds and pasted images or screenshots: `wordcloud`, `image`.
- Labels, arrows, and boxes on top of any panel: `annotations` as a layer (coords: `data`, `axes`, or `figure`).

## Adding a plot type (plug-in)

Write `fn(ax, **params)` with type hints and a Google-style `Args:` docstring, decorate it with `@figkit.register_plot("name", example={...})`, and load it with one of:

- `plugins: [./my_plots.py]` in the spec
- `figkit --plugin my_plots.py ...` or `FIGKIT_PLUGINS=my_plots.py`
- a `figkit.plots` entry point in an installed package

The schema shown by `describe` is derived from the signature and docstring. Add built-ins under `figkit/plots/`; `tests/test_figkit.py` renders every registered example automatically.

## When not to load

- **Plotly, Altair, Bokeh**, or other interactive / web-first plotting.
- **EDA-only** plots where seaborn or pandas is enough until there is a publication target.
- **Animations / video** (use Manim) or **GIS** mapping.
- Detailed **illustrations** (painted scenes, photo-real art); make them elsewhere and embed them as `image` nodes (`icon_prepare` cleans them up).

## Related files

| File | Open when |
|------|-----------|
| [references/api.md](references/api.md) | Python API, built-in plot types, palette, validation rules |
| [references/common-patterns.md](references/common-patterns.md) | Layout patterns, legend panel, print-safe bars |
| [references/design-theory.md](references/design-theory.md) | Typography, export policy, palette rationale |
| [references/tutorials.md](references/tutorials.md) | End-to-end walkthroughs (bar, trends, heatmap) |
Ask the user before finalizing when comparisons, panel count, color roles, venue dimensions, or export formats are underspecified in a way that changes the figure.
