<div align="center">

<h1><code>figkit</code>: figures for papers, end to end</h1>

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![MCP](https://img.shields.io/badge/MCP-server-8A2BE2)

</div>

figkit takes a paper figure from idea to vector PDF. It first helps you **design** the figure by showing how published papers that make the same kind of argument drew theirs, then **builds** it from a declarative spec in a clean publication house style. It ships as a Python package, a CLI with `--json` output, an MCP server for AI agents, and an agent skill.

- **Design from real papers.** Search all of arXiv through [alphaXiv](https://www.alphaxiv.org/), read the pages that explain a figure, and look at the paper's actual figures and captions.
- **Build any figure type.** Bars, trends, scatter, heatmaps, radar, architecture diagrams, outcome grids with callouts, concept schematics, 3D energy landscapes, word clouds and multi-panel layouts, all rendered by matplotlib as true vector output.
- **Icons for diagrams.** Clean up any picture into transparent icons, fetch openly licensed icons by name, or draw an original one as SVG or pixel art (the agent writes it; no extra model or key).
- **Made for agents.** Every figure type describes its own parameters, specs are validated with precise errors, and renders return a PNG preview so an agent can check its own output.
- **Animated GIFs.** Animate any figure type or assemble existing images, with frame timing, looping, sizing, transparency and palette controls. No FFmpeg or extra dependency is needed.

## Install

From a clone of this repository:

```bash
pip install -e ".[mcp]"          # installs the `figkit` CLI and the `figkit-mcp` server
pip install -e ".[dev]" && pytest   # optional: run the test suite (offline)
```

Python 3.10+. The MCP server needs the `mcp` extra; everything else installs by default. There is nothing else to run: no Docker, no database, no background service. Rendering works offline; only paper search/reading/figures (alphaXiv, arXiv) and icon search/fetch (Iconify) use the network. Files go to the output folder and a paper cache (see [Environment](#environment)).

The only key is `ALPHAXIV_API_KEY` (from [alphaXiv](https://www.alphaxiv.org/) Settings > MCP/API), and only `papers search` and `papers read` need it; every other command and tool works without one.

## Workflow

1. **Design.** Decide what the figure must argue, search for papers that argue the same thing, look at their figures, and propose 3-5 options mapped onto your content.
2. **Build.** Write a figkit spec for the chosen option, render it to PDF/PNG, inspect the preview, and iterate.

```bash
# Design
figkit papers search "one-step diffusion distillation" --keywords distillation
figkit papers figures 2412.06769 --list               # every caption
figkit papers figures 2412.06769 --fig 1             # download Figure 1

# Build
figkit describe diagram                          # params, types, defaults, a working example
figkit example grouped_bar -o figure.yaml        # runnable starter spec
figkit validate figure.yaml && figkit render figure.yaml
```

## Design: learn from papers (alphaXiv + arXiv)

figkit searches and reads arXiv through the [alphaXiv MCP server](https://www.alphaxiv.org/docs/mcp), and pulls each paper's real figures and captions from arXiv: from its HTML page, or, when the HTML is missing or lost some graphics, cropped from the PDF above each "Figure N." caption (PyMuPDF), so numbers match the paper.

| Command / MCP tool | Does | Needs `ALPHAXIV_API_KEY` |
|---|---|---|
| `figkit papers search` / `papers_search` | 5-15 ranked arXiv papers for a question, with `[ID=...]` handles | yes |
| `figkit papers figures` / `paper_figures` | every figure caption, and the figures themselves | no |
| `figkit papers read` / `paper_read` | the PDF pages that answer your questions, or the whole paper | yes |

```bash
export ALPHAXIV_API_KEY=...                              # alphaXiv Settings > MCP/API
figkit papers search "continuous latent reasoning" --keywords Coconut --prioritize recency
figkit papers figures 2412.06769 --list                  # every caption, no downloads
figkit papers read 2412.06769 --query "How is Figure 1 laid out?" --query "What does Figure 3 plot?"
```

Search for papers that make the same kind of argument (a pipeline, prior vs. ours, a trade-off, a scaling trend), not only the same topic. Figures whose caption sits above them are not found in PDF mode; ask `papers read` about them. Borrow a layout, never the artwork, and credit the source paper.

## Build: figure types

| Family | Types |
|--------|-------|
| Quantitative | `bar`, `grouped_bar`, `hbar`, `stacked_bar`, `line`, `scatter`, `heatmap`, `radar` |
| Architecture / pipelines | `diagram` (nodes, groups, edges, auto-layout, plots and images inside nodes) |
| Matrices / tables of outcomes | `cell_grid` (square cells, categorical colors, highlights) |
| Concept schematics | `concept_curve`, `surface3d` (energy landscapes with descent paths) |
| Text and media | `wordcloud`, `image` |
| Overlays (use as `layers`) | `annotations` (text, arrows, callout boxes, rectangles, fan arrows), `event_markers` |

A spec describes the whole multi-panel figure:

```yaml
style: large                     # large | default | compact | serif, or {preset: large, font_size: 20}
data: {methods: [Baseline, Prior work, Ours]}
figure: {size: [18, 5], grid: [1, 3]}
panels:
  - type: bar
    params: {values: [0.71, 0.78, 0.86], errors: [0.02, 0.01, 0.01], labels: {$ref: methods},
             colors: [red_2, green_3, blue_main]}
    axes: {ylabel: AUROC, ylim: [0.6, 0.9]}
  - type: line
    params: {x: [0, 1, 2, 3], y: [[0.5, 0.6, 0.65, 0.7], [0.5, 0.7, 0.8, 0.86]], labels: [Baseline, Ours]}
    axes: {xlabel: Epoch}
  - type: legend
output: {path: figures/overview, formats: [png, pdf]}
```

Data can live outside the spec: `{$file: results.json, key: runs.acc}`, `{$file: scores.csv, column: auroc}`, or `{$file: emb.npy}`. Labels in diagram nodes shrink automatically to fit their boxes. The same plot types work from Python: `figkit.plot("grouped_bar", ax, ...)`.

**Adding a figure type** takes one decorated function; its parameter schema comes from the signature and docstring:

```python
from figkit import register_plot

@register_plot("violin", example={"samples": [[1, 2, 3]], "labels": ["A"]})
def violin(ax, samples: list[list[float]], labels: list[str]):
    """Per-group distributions.

    Args:
        samples: One list of observations per group.
        labels: Group name per violin.
    """
    ax.violinplot(samples)
```

Load it with `plugins: [./violin.py]` in a spec, `figkit --plugin violin.py`, `FIGKIT_PLUGINS=violin.py`, or a `figkit.plots` entry point.

## Animated GIFs

Use `figkit render animation.yaml` (or `figkit.render_spec(...)` in Python, `render_figure` / `render_spec_file` over MCP).
Add `animation.frames` to any figure spec. Each frame is an independent override of the base spec:
dictionaries merge recursively, while lists such as `panels` replace the whole list. `{}` renders the base.
Use `$ref` values to vary data without repeating panels. You can also supply complete figure specs as frames
without base panels. All existing plot types, plugins, layers, layouts, icons and `$file` assets work in frames.

```yaml
data: {scores: [1, 2]}
figure: {size: [6, 4]}
panels:
  - type: bar
    params: {values: {$ref: scores}, labels: [Baseline, Ours], show_xticklabels: true}
    axes: {ylim: [0, 10]}
animation:
  fps: 5
  loop: 0
  frames:
    - {}
    - data: {scores: [3, 5]}
    - data: {scores: [5, 9]}
output: {path: figures/progress, formats: [gif], dpi: 100}
```

For a runnable example with a longer pause at the end:

```bash
figkit validate examples/animated_bar.yaml
figkit render examples/animated_bar.yaml --json
```

Settings below go under `animation` for figure specs, are keyword arguments to `figkit.save_gif`,
or belong in `settings` for the MCP tool `images_to_gif`:

| Setting | Meaning | Default |
|---|---|---|
| `fps` | Frames per second; use this **or** `duration` | 10 |
| `duration` | Milliseconds per frame, or a list with one value per frame; 10–655350 ms | derived from fps |
| `loop` | `0` repeats forever, `null` plays once, positive integer repeats that many times (up to 65535) | 0 |
| `size` | `[width, height]` in pixels; fits and centers each frame with padding, without stretching | original dimensions; all frames must match |
| `background` | Pillow color name/hex for background and padding; `null` preserves transparency | white |
| `colors` | Shared palette size, 2–256 colors, including a transparency slot when needed | 256 |
| `dither` | Dither when mapping colors to the shared palette | true |
| `optimize` | Enable Pillow GIF optimization | false |
| `disposal` | GIF disposal: 0 unspecified, 1 retain, 2 clear, 3 restore previous | 2 |

`output.dpi` defaults to 100 for animations; `figure.size` is still in inches. `output.pad` and
`output.tight_layout` control layout. Keep axis limits and figure size fixed for stable framing.
`tight_bbox: true` is rejected because cropping can change the canvas between frames.
Animation output defaults to `[gif]`; extra formats (e.g. `[gif, png, pdf]`) save the **first frame**.
Static figures also accept `gif` as an output format. Frame-level `output` and nested `animation` are not supported.
MCP previews are static first-frame PNGs; open the returned `.gif` to see playback.

To assemble existing images in the order supplied:

```bash
figkit gif frame1.png frame2.png frame3.png -o movie.gif --fps 12 --loop 0
figkit gif frame1.png frame2.png -o movie.gif --duration 100,800 --once --size 640 480 --transparent
```

The CLI also offers `--background`, `--colors`, `--no-dither`, `--optimize`, `--disposal`, and `--json`.
For MCP, call `images_to_gif(paths=[...], name="movie", settings={"fps": 12, "loop": 0})`.
Relative paths resolve against `base_dir` / `FIGKIT_ASSET_DIR` in MCP, and against the spec's folder for spec assets.

```python
from figkit import save_gif

save_gif(["frame1.png", "frame2.png"], "movie.gif", duration=[100, 800], loop=None)
# Also accepts an iterable of Pillow images, including frames generated by custom Python code.
```

GIF has a 256-color limit and binary transparency (alpha below 128 becomes transparent); partial alpha is
composited onto the background when one is supplied. Timing rounds to the nearest 10 ms, and viewers may
clamp very short delays. Consecutive identical frames may be combined while retaining their total duration.
Image files contribute their first frame; existing animations are not automatically expanded.
Frames are rendered and encoded in memory, so use moderate dimensions/frame counts for large animations.
Supply every desired frame explicitly; this feature does not interpolate motion or generate video from text.

## Icons for diagrams

Diagram nodes draw any transparent PNG via `image: path`, and groups take a `header` band and nodes a speech-bubble `tail`. figkit gets the icons three ways:

| Command / MCP tool | Does | Needs a key |
|---|---|---|
| `figkit icons prepare` / `icon_prepare` | cleans up any picture or sheet of pictures: removes the background touching the border (enclosed whites stay), splits a sheet along empty space, trims, and can recolor one icon into several | no |
| `figkit icons search` + `fetch` / `icon_search`, `icon_fetch` | openly licensed icon sets through [Iconify](https://iconify.design) (OpenMoji, Twemoji, Noto, Fluent, Phosphor, Tabler, Material Symbols); each result reports its license | no |
| `figkit icons draw` / `icon_draw` | saves an icon written as SVG (flat or line styles; the `.svg` is kept too) or as a pixel grid plus palette (pixel art, hard edges) as a transparent PNG. Over MCP the calling model draws it, so it works with any model and needs no key | no |

```bash
figkit icons prepare sheet.png --names otter,hedgehog,bunny,fox -o icons/
figkit icons prepare icons/otter.png --colors "#F4A261,#9A4D8E" --names otter_orange,otter_violet -o icons/
figkit icons search robot --sets openmoji,ph
figkit icons fetch ph:users-three --color "#0F4D92" -o icons/users
figkit icons draw otter.svg -o icons/otter                # or a .json file: {"pixels": [...], "palette": {...}}
```

Drawn icons should be original designs, not characters or logos from existing work. Credit fetched icons under their set's license (OpenMoji is CC BY-SA 4.0, Twemoji CC BY 4.0).

## MCP server

`figkit-mcp` (or `python -m figkit.mcp_server`) exposes both stages to any MCP client:

| Stage | Tools |
|---|---|
| Design | `papers_search`, `paper_read` (alphaXiv), `paper_figures` (real figures and captions inline) |
| Build | `figure_guide`, `list_figure_types`, `describe_figure_type`, `example_figure_spec`, `validate_figure`, `render_figure`, `quick_plot`, `render_spec_file` |
| Animation | `render_figure` / `render_spec_file` with `animation.frames`; `images_to_gif` for existing images |
| Icons | `icon_search`, `icon_fetch` (open icon sets), `icon_draw` (SVG or pixel art you write), `icon_prepare` (clean up and split any picture) |

The client starts the server itself over stdio; nothing needs to be running beforehand. Use absolute paths: desktop apps do not load your shell profile, so a bare `figkit-mcp` may not be found (with pyenv or conda, use the real path from `python -c "import sys; print(sys.prefix)"` + `/bin/figkit-mcp`), and a relative output folder may not be writable.

| Client | Setup |
|---|---|
| Cursor | add the JSON below to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (this project); `"ALPHAXIV_API_KEY": "${env:ALPHAXIV_API_KEY}"` reads the key from your environment |
| Claude Code | `claude mcp add figkit --scope user -e FIGKIT_OUTPUT_DIR=/abs/figures -e ALPHAXIV_API_KEY=<key> -- /abs/path/to/figkit-mcp` |
| Codex | `codex mcp add figkit --env FIGKIT_OUTPUT_DIR=/abs/figures --env ALPHAXIV_API_KEY=<key> -- /abs/path/to/figkit-mcp` (stored in `~/.codex/config.toml`) |
| Claude Desktop, others | add the JSON below to the client's config (Claude Desktop: `~/Library/Application Support/Claude/claude_desktop_config.json`), then restart it |

```json
{"mcpServers": {"figkit": {"command": "/abs/path/to/figkit-mcp",
  "env": {"FIGKIT_OUTPUT_DIR": "/abs/figures", "ALPHAXIV_API_KEY": "<your key>"}}}}
```

Keep real keys in these per-user configs, never in a file you commit. Check the connection with `claude mcp list`, `codex mcp list`, or the client's MCP panel; ask the agent to call `figure_guide` as a first test.

### Environment

| Variable | Purpose | Default |
|---|---|---|
| `FIGKIT_OUTPUT_DIR` | where MCP renders are written | `./figkit_output` |
| `FIGKIT_ASSET_DIR` | base for relative image and `$file` paths | current directory |
| `FIGKIT_PLUGINS` | extra plot-type modules or `.py` files | none |
| `ALPHAXIV_API_KEY` | alphaXiv search and read | unset (those tools report how to get one) |
| `ALPHAXIV_MCP_URL` | alphaXiv endpoint override | `https://api.alphaxiv.org/mcp/v1` |
| `FIGKIT_PAPERS_CACHE` | downloaded paper pages and figures | `~/.cache/figkit/papers` |

## Agent skill

`scientific-figure-making/` is an agent skill that walks an AI coding agent through the design and build stages with these tools.

```
scientific-figure-making/
├── SKILL.md                     # the workflow: design from papers (alphaXiv), then build
└── references/
    ├── api.md                   # Python API, plot types, palette, validation rules
    ├── common-patterns.md       # layout patterns, legend panels, print-safe bars
    ├── design-theory.md         # typography, export policy, palette rationale
    └── tutorials.md             # Python walkthroughs (grouped bars, trends, heatmap)
```

Use it by path (ask the agent to follow `scientific-figure-making/SKILL.md`), or link it into your agent's skill folder:

| Agent | Command (from the repo root) |
|---|---|
| Cursor | `mkdir -p ~/.cursor/skills && ln -s "$(pwd)/scientific-figure-making" ~/.cursor/skills/scientific-figure-making` |
| Claude Code | `mkdir -p ~/.claude/skills && ln -s "$(pwd)/scientific-figure-making" ~/.claude/skills/scientific-figure-making` |
| Codex | `mkdir -p ~/.codex/skills && ln -s "$(pwd)/scientific-figure-making" ~/.codex/skills/scientific-figure-making` |

## Project layout

```
figkit/
├── papers.py      # alphaXiv search/read, paper figures from arXiv HTML or PDF
├── icons.py       # icons: prepare any picture, fetch open icon sets, draw SVG or pixel art
├── style.py       # PALETTE, FigureStyle, presets, apply_publication_style
├── layout.py      # create_subplots, style_axes, legend_panel
├── legend.py      # proxy legend entries for plot types
├── fit.py         # shrink-to-fit text inside boxes
├── context.py     # where relative asset paths resolve during a render
├── export.py      # finalize_figure
├── animation.py   # animate arbitrary figure specs with per-frame overrides
├── gif.py         # configurable GIF encoding of image sequences (Pillow)
├── registry.py    # register_plot, plugin discovery, schema from signatures
├── spec.py        # validate / build / render declarative specs, $ref / $file data
├── guide.py       # agent-facing guide (also served by the MCP server)
├── cli.py         # figkit list | describe | example | validate | render | info | papers | icons
├── mcp_server.py  # MCP tools with inline previews and figures
└── plots/         # built-in types: bars, lines, matrix, radar, diagram, grid, concept, media, annotations
tests/             # pytest suite (offline; network calls are faked)
```

## Acknowledgements

- **[figures4papers](https://github.com/ChenLiu-1996/figures4papers) by [Chen Liu](https://chenliu-1996.github.io/)** is the starting point of this repository. figkit's house style (palette, typography, layout conventions), the design theory and common patterns in the skill, and the first version of the skill come from his figures for ImmunoStruct (Nature Machine Intelligence 2026), LM-Dispersion (ICML 2026), VIGIL (ECCV 2026), RNAGenScape (NeurIPS 2026) and Brainteaser (NeurIPS 2025). If the style helps your work, please cite those papers; BibTeX entries are in his repository.
- **[Fig1 Atlas](https://github.com/pengzhangzhi/Fig1-Atlas) by [pengzhangzhi](https://github.com/pengzhangzhi)** inspired the design stage: classifying a figure by the argument it makes and searching for papers that argue the same way.
- Paper search and reading use [alphaXiv](https://www.alphaxiv.org/); paper figures come from [arXiv](https://arxiv.org/); icon sets are served by [Iconify](https://iconify.design/).

## License

figkit is released under the [MIT License](LICENSE). Two reference documents carried over from figures4papers (`design-theory.md`, `common-patterns.md`) remain under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). alphaXiv content, arXiv figures, and icons from icon sets are fetched at run time and stay under their own terms (figures remain the copyright of their authors; each icon set reports its license). See [LICENSE](LICENSE) for details.
