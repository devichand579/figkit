# API Reference (figkit)

`figkit` (repo root, `pip install -e .`) implements the house style. Everything below is importable from `figkit`. For per-plot parameters, `figkit describe <type>` is authoritative; it is generated from the code.

---

## Constants

### PALETTE

Semantic color map. Any `colors`/`color` param accepts these names as well as raw matplotlib colors.

```python
PALETTE = {
    "blue_main": "#0F4D92", "blue_secondary": "#3775BA",
    "green_1": "#DDF3DE", "green_2": "#AADCA9", "green_3": "#8BCF8B",
    "red_1": "#F6CFCB", "red_2": "#E9A6A1", "red_soft": "#D88F8A", "red_strong": "#B64342",
    "neutral": "#CFCECE", "gray_dark": "#4D4D4D", "highlight": "#FFD700",
    "teal": "#42949E", "violet": "#9A4D8E",
}
```

Use blues for the key/proposed method, greens for improvements, reds for baselines/contrasts, and neutral for background.

### DEFAULT_COLORS

Used when `colors` is omitted: `[blue_main, green_3, red_strong, teal, violet, neutral]`.

### STYLE_PRESETS

| Preset | font_size | axes_linewidth | Use for |
|---|---|---|---|
| `large` | 24 | 3 | Ultra-wide multi-metric bar panels |
| `default` | 16 | 2.5 | Single-panel subfigures |
| `compact` | 15 | 2 | Dense grids, trend plots |
| `serif` | 14 | 1.5 | Times-like text and STIX math, matching LaTeX papers |

---

## Style, layout, export

```python
FigureStyle(font_size=16, axes_linewidth=2.5, use_tex=False,
            font_family=("Arial", "Helvetica", "DejaVu Sans", "sans-serif"), extra_rcparams={})
apply_publication_style(style)          # FigureStyle | preset name | dict (optionally with "preset")
create_subplots(nrows, ncols, figsize)  # -> (fig, flat axes array)
style_axes(ax, title=, xlabel=, ylabel=, xlim=, ylim=, xticks=, yticks=, xticklabels=, yticklabels=,
           hide_xticks=, hide_yticks=, legend=, axis_off=, label_fontsize=, title_fontsize=, title_pad=,
           title_weight=, box=, background=, background_rounded=, background_edge=, aspect=,
           caption=, caption_fontsize=, caption_pad=)
legend_panel(ax, source_axes, loc="center", **legend_kwargs)   # dedicated legend panel
finalize_figure(fig, out_path, formats=None, dpi=300, pad=2, tight_bbox=False)  # -> [Path]
alpha_ramp(color, n, low=0.2, high=1.0)   # one hue at rising opacity (ablation encoding)
annotate_bars(ax, bars, fmt="{:.2f}", position="above"|"inside", errors=None)
add_legend_entry(ax, handle, label)       # proxy entry picked up by legends/legend panels
```

`finalize_figure` uses `formats` if given, else the path suffix, else png+pdf. It creates parent directories.

---

## Plot types

Call one from Python with `figkit.plot("<type>", ax, **params)`, or name it as `type:` in a spec panel.

| Type | Draws | Key params |
|---|---|---|
| `bar` | One bar per method, single metric | `values`, `labels`, `errors`, `colors`, `auto_ylim` |
| `grouped_bar` | Categories x series | `categories`, `series`, `labels`, `errors`, `annotate` |
| `hbar` | Horizontal ablation bars (opacity ramp) | `values`, `labels`, `errors`, `color` |
| `stacked_bar` | Composition per bar, hatch per component | `values`, `components`, `bar_labels`, `color_by` |
| `line` | Lines with bands, cumulative/fill/fade options | `x`, `y`, `labels`, `bands`, `baseline` |
| `event_markers` | Arrow labels on a curve (layer on `line`) | `x`, `y`, `events` |
| `heatmap` | Annotated matrix, optional totals | `matrix`, `x_labels`, `y_labels`, `cmap` |
| `scatter` | Grouped point clouds, optional y=x | `x`, `y`, `labels`, `diagonal` |
| `radar` | Polar chart, per-spoke ranges | `axes`, `values`, `labels`, `ranges` |
| `diagram` | Architecture / pipeline diagrams | `nodes`, `edges`, `groups`, `layout`, `bounds` |
| `cell_grid` | Square-cell outcome matrix | `matrix`, `row_labels`, `col_labels`, `colors`, `highlight` |
| `annotations` | Text, arrows, callouts, rects, fans (usually a layer) | `items` |
| `concept_curve` | Schematic 1D curves with marks and fan arrows | `kind`, `marks`, `fan`, `headroom` |
| `surface3d` | 3D landscape with optional descent path | `kind` or `z`, `path`, `cmap`, `colorbar_labels` |
| `wordcloud` | Word cloud from frequencies or text | `words` or `text`, `colors`, `mask` |
| `image` | Embedded image or placeholder | `path`, `crop`, `placeholder` |

Run `figkit describe <type>` for the full schema; node, edge, group, and annotation item keys are listed in each type's help text.

Spec-only panel types: `legend` (gathers entries from `from:` panels, or from all data panels) and `empty`.

---

## Registry

```python
@register_plot(name, projection=None, tags=(), example=None, has_legend=True, overwrite=False)
get_plot(name) -> PlotType      # .params, .validate(params), .to_dict(), callable(ax, **params)
list_plots() -> [PlotType]
load_plugin("path/to/file.py" | "package.module")
```

Plugins are discovered from built-ins, from `figkit.plots` entry points, and from `$FIGKIT_PLUGINS` (an os.pathsep-separated list).

## Specs

```python
validate_spec(spec, base_dir=".") -> [str]      # empty list means valid
build_figure(spec, base_dir=".") -> Figure
render_spec(spec_or_path, base_dir=None, out_path=None) -> [Path]
load_spec(path)                                   # .yaml/.yml or .json
```

Data values: `{$ref: key}` points into the spec's `data:` block; `{$file: path, key: a.b}` loads JSON/YAML, `{$file: x.csv, column: c}` (or `columns: [...]`) loads CSV, and `{$file: x.npy}` loads arrays.

## GIF animation

Add `animation: {frames: [{}, {data: {values: [3, 4]}}], fps: 10, loop: 0}` to any figure spec.
Each frame independently overrides the base: dictionaries merge, lists replace. Use `$ref` data to avoid
repeating panels. All figure types/plugins work. Full figure specs can also be supplied as frames.
`validate_spec` checks every frame; `render_spec` renders the GIF. `build_figure` is for static specs only.

```python
render_animation(spec, base_dir=".", out_path=None) -> [Path]
save_gif(images_or_paths, out_path, *, fps=None, duration=None, loop=0, size=None,
         background="white", colors=256, dither=True, optimize=False, disposal=2) -> Path
```

GIF settings belong under `animation` in specs. Choose `fps` (default 10) OR `duration` in milliseconds
(scalar or one per frame). `loop=0` repeats forever; `None`/`null` plays once. `size=[width,height]`
fits/pads without stretching; otherwise all frames must match dimensions. `background=None` preserves
binary transparency. Timing rounds to 10 ms; GIF supports 2–256 palette colors. Identical frames may merge.
Keep axis limits fixed to avoid jitter. `output.dpi` defaults to 100; `output.formats` defaults to `[gif]`
and must include `gif`. Additional formats save the first frame. Tight bounding-box cropping is unsupported.
All frames are explicit (no interpolation) and held in memory. Image paths contribute their first frame.

CLI: `figkit render animation.yaml` or `figkit gif frame1.png frame2.png -o movie.gif --fps 10`.
MCP: `render_figure` / `render_spec_file` accept animation specs; `images_to_gif(paths, name, settings, preview, base_dir)`
assembles images. Previews are first-frame PNGs. See `examples/animated_bar.yaml` and README for all settings.

## MCP server

`figkit-mcp` / `python -m figkit.mcp_server` design tools: `papers_search(question, keywords, difficulty, prioritize, published_after, published_before)` and `paper_read(paper, queries, full_text)` (both call alphaXiv and need `$ALPHAXIV_API_KEY`), `paper_figures(paper, figures, images, max_images)` (arXiv HTML, else crops of the PDF; no key). Build tools: `figure_guide`, `list_figure_types(tag)`, `describe_figure_type(name)`, `example_figure_spec(name)`, `validate_figure(spec)`, `render_figure(spec, name, formats, preview)`, `quick_plot(type, params, axes, size, style, legend, name, formats, preview)`, `render_spec_file(path)`. Icon tools: `icon_search(query, sets, limit)`, `icon_fetch(name, color, file_name)`, `icon_draw(file_name, svg | pixels + palette)`, `icon_prepare(path, names, colors, gap)`; icons land in `$FIGKIT_OUTPUT_DIR/icons`. Output goes to `$FIGKIT_OUTPUT_DIR` (default `./figkit_output`); relative assets resolve against `$FIGKIT_ASSET_DIR`; paper pages and figures are cached in `$FIGKIT_PAPERS_CACHE` (default `~/.cache/figkit/papers`).

## Papers (Python)

```python
from figkit import papers
papers.discover("one-step diffusion distillation", ["distillation"], difficulty=4, prioritize="recency")  # text
papers.read("2412.06769", ["How is Figure 1 laid out?"])   # PDF pages answering the queries (XML)
papers.read("2412.06769")                                  # alphaXiv report; full_text=True for raw text
page, figs = papers.list_figures("2412.06769")             # [Figure(number, anchor, caption, graphics)]
papers.figure_images("2412.06769", figs[0])                # -> [Path] PNG/JPG; SVGs rasterized
```

## Icons (Python)

```python
from figkit import icons
icons.prepare("sheet.png", "icons/", names=["otter", "fox"])            # -> [Path]; transparent, trimmed
icons.prepare("icons/otter.png", "icons/", ["o_teal"], colors=["#42949E"])  # recolor one icon
icons.search("robot", sets=["openmoji", "ph"])                           # {"icons": [...], "licenses": {...}}
icons.fetch("ph:robot", "icons/robot", color="#0F4D92")                  # -> (Path, license)
icons.draw("icons/rack", svg="<svg ...>...</svg>")                     # -> Path; also saves rack.svg
icons.draw("icons/dot", pixels=[".KK.", "KBBK"], palette={"K": "#1a1a2e", "B": "#4c8bf5"})  # pixel art
icons.cutout(img); icons.split(img); icons.trim(img); icons.recolor(img, "#9A4D8E")  # PIL building blocks
```

## Validation rules

- Unknown or missing plot params, unknown panel/axes/top-level keys, and bad `$ref`s are reported together, each listing the accepted names.
- Layout: explicit `at` cells are placed first and the rest fill row-major. Overlaps, out-of-grid spans, and running out of cells are errors.
- Array shapes are checked per plot (for example `grouped_bar` categories must match the series columns, and `line` series must match `x`).
- Supported export formats: pdf, svg, eps, png, jpg, jpeg, tif, tiff.

## Related files

- [SKILL.md](../SKILL.md) — Agent workflow and spec overview
- [common-patterns.md](common-patterns.md) — Layout, legend panel, print-safe encoding
- [design-theory.md](design-theory.md) — Rationale and rcParams-style presets
- [tutorials.md](tutorials.md) — End-to-end examples
