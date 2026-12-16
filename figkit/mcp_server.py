"""MCP server for end-to-end paper figures: learn from papers found and read through alphaXiv (with their
real figures from arXiv HTML or PDF), then render with figkit.

Run: `figkit-mcp` (or `python -m figkit.mcp_server`). Environment:
  FIGKIT_OUTPUT_DIR  where rendered files go (default ./figkit_output)
  FIGKIT_ASSET_DIR   where relative image/font paths resolve (default: current directory)
  FIGKIT_PLUGINS     extra plot-type modules or .py files (os.pathsep-separated)
  ALPHAXIV_API_KEY   alphaXiv key for papers_search / paper_read (paper_figures works without it)
  FIGKIT_PAPERS_CACHE where live-paper pages and figures are cached (default ~/.cache/figkit/papers)
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import traceback
from pathlib import Path
from typing import Any, Literal

import matplotlib
from mcp.server.fastmcp import FastMCP
from mcp.types import ImageContent, TextContent
from PIL import Image as PILImage

from figkit import icons as icons_mod
from figkit import papers as papers_mod
from figkit.cli import example_spec
from figkit.guide import build_guide
from figkit.gif import save_gif
from figkit.registry import get_plot, list_plots
from figkit.spec import load_spec, render_spec, validate_spec

PREVIEW_MAX_PX = 1600

mcp = FastMCP(
    "figkit",
    instructions=(
        "End-to-end publication figures (papers, slides). Design first by learning from papers that make the same "
        "kind of argument: papers_search (alphaXiv) finds them, paper_figures shows their real figures and "
        "captions, and paper_read answers how a figure is built. Propose 3-5 options before drawing. "
        "Build: bar/line/scatter/"
        "heatmap/radar plots, pass/fail grids, architecture diagrams, schematics, 3D landscapes, word clouds, "
        "multi-panel layouts. Start with figure_guide, then describe_figure_type for exact params, then "
        "render_figure. Animate any figure with animation.frames and GIF settings in its spec; "
        "images_to_gif assembles existing images. Always look at the returned preview and iterate on overlaps or clipped labels. "
        "Icons for diagram nodes (`image: path`): icon_search + icon_fetch (openly licensed sets), icon_draw "
        "(you write an original SVG or pixel grid), icon_prepare (clean up and split any picture into transparent icons)."
    ),
)


def _output_dir() -> Path:
    path = Path(os.environ.get("FIGKIT_OUTPUT_DIR", "figkit_output")).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _asset_dir(base_dir: str | None) -> Path:
    return Path(base_dir or os.environ.get("FIGKIT_ASSET_DIR", ".")).expanduser().resolve()


def _safe_name(name: str | None, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name or fallback).strip("._")
    return cleaned or fallback


Content = list[TextContent | ImageContent]


def _text(payload: dict[str, Any]) -> TextContent:
    return TextContent(type="text", text=json.dumps(payload, indent=2))


def _image(path: Path, max_px: int = PREVIEW_MAX_PX) -> ImageContent:
    with PILImage.open(path) as source:
        img = source.convert("RGBA")
    if max(img.size) > max_px:
        img.thumbnail((max_px, max_px))
    buf = io.BytesIO()
    background = PILImage.new("RGBA", img.size, "white")
    background.alpha_composite(img)
    background.convert("RGB").save(buf, format="PNG", optimize=True)
    return ImageContent(type="image", data=base64.b64encode(buf.getvalue()).decode(), mimeType="image/png")


def _preview(paths: list[Path]) -> ImageContent | None:
    path = next((p for p in paths if p.suffix == ".gif"), None)
    path = path or next((p for p in paths if p.suffix == ".png"), None)
    return _image(path) if path else None


def _render(spec: dict[str, Any], name: str | None, formats: list[str] | None, preview: bool,
            base_dir: str | None) -> Content:
    spec = dict(spec)
    output = spec.get("output", {})
    if not isinstance(output, dict):
        return [_text({"ok": False, "errors": ["output must be a mapping"]})]
    output = dict(output)
    default_formats = ["gif"] if "animation" in spec else ["pdf", "png"]
    fmts = formats if formats is not None else output.get("formats", default_formats)
    if not isinstance(fmts, list) or not fmts or any(not isinstance(f, str) for f in fmts):
        return [_text({"ok": False, "errors": ["formats must be a non-empty list of format names"]})]
    fmts = list(dict.fromkeys(f.lower() for f in fmts))
    preview_only = preview and "png" not in fmts and "gif" not in fmts
    if preview_only:
        fmts.append("png")
    output["formats"] = fmts
    spec["output"] = output
    target = _output_dir() / _safe_name(name or Path(str(output.get("path", ""))).name, "figure")
    errors = validate_spec(spec, _asset_dir(base_dir))
    if errors:
        return [_text({"ok": False, "errors": errors})]
    try:
        paths = render_spec(spec, base_dir=_asset_dir(base_dir), out_path=target)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"], "trace": traceback.format_exc(limit=3)})]
    img = _preview(paths) if preview else None
    if preview_only:
        for p in [p for p in paths if p.suffix == ".png"]:
            p.unlink()
            paths.remove(p)
    result: Content = [_text({"ok": True, "files": [str(p) for p in paths]})]
    if img is not None:
        result.append(img)
    return result


@mcp.tool()
def figure_guide() -> str:
    """Spec format, every figure type grouped by family, palette/style names, and multi-panel recipes. Read first."""
    return build_guide()


@mcp.tool()
def list_figure_types(tag: str | None = None) -> str:
    """List figure types (name, summary, tags). Optional tag filter, e.g. "architecture", "comparison", "3d"."""
    plots = [p for p in list_plots() if tag is None or tag in p.tags]
    return json.dumps([{"name": p.name, "summary": p.summary, "tags": list(p.tags)} for p in plots], indent=2)


@mcp.tool()
def describe_figure_type(name: str) -> str:
    """Full parameter schema (names, types, defaults, required, help) and a working example for one figure type."""
    try:
        return json.dumps(get_plot(name).to_dict(), indent=2, default=str)
    except KeyError as exc:
        return json.dumps({"ok": False, "errors": [str(exc.args[0])]})


@mcp.tool()
def example_figure_spec(name: str) -> str:
    """A complete, renderable spec for one figure type; edit its data and pass it to render_figure."""
    try:
        return json.dumps(example_spec(name), indent=2)
    except KeyError as exc:
        return json.dumps({"ok": False, "errors": [str(exc.args[0])]})


@mcp.tool()
def validate_figure(spec: dict[str, Any], base_dir: str | None = None) -> str:
    """Check a figure spec without rendering. Returns {"ok": true} or every problem found, with accepted names."""
    errors = validate_spec(spec, _asset_dir(base_dir))
    return json.dumps({"ok": not errors, "errors": errors}, indent=2)


@mcp.tool()
def render_figure(spec: dict[str, Any], name: str | None = None, formats: list[str] | None = None,
                  preview: bool = True, base_dir: str | None = None) -> Content:
    """Render a static or animated figure spec and return paths plus a first-frame PNG preview.

    Args:
        spec: Figure spec (see figure_guide). Add animation: {frames: [spec overrides], fps: 10,
            loop: 0} for GIF; dictionaries merge with the base, lists replace. All plot types work.
        name: Output file stem (files land in FIGKIT_OUTPUT_DIR).
        formats: pdf, svg, png, eps, jpg, tif, gif. Default [pdf, png], or [gif] for animations.
            Animation formats must include gif; additional formats save the first frame.
        preview: Attach a PNG preview image to the result.
        base_dir: Folder that relative image/font/plugin paths resolve against.
    """
    return _render(spec, name, formats, preview, base_dir)


@mcp.tool()
def images_to_gif(paths: list[str], name: str = "animation", settings: dict[str, Any] | None = None,
                  preview: bool = True, base_dir: str | None = None) -> Content:
    """Combine existing images in playback order into a GIF; return its path and first-frame preview.

    Args:
        paths: Image paths (first frame of each); relative to base_dir or FIGKIT_ASSET_DIR.
        name: Output stem inside FIGKIT_OUTPUT_DIR.
        settings: Optional fps (default 10) OR duration (ms scalar/list); loop (0 forever, null once),
            size [width,height] (fit/pad), background (color or null transparent), colors (2-256),
            dither (true), optimize (false), disposal (2). Timing rounds to 10 ms.
        preview: Include a static preview of the first GIF frame.
        base_dir: Base directory for relative image paths.
    """
    try:
        sources = [_asset_dir(base_dir) / Path(p).expanduser() for p in paths]
        path = save_gif(sources, _output_dir() / (_safe_name(name, "animation") + ".gif"), **(settings or {}))
        result: Content = [_text({"ok": True, "files": [str(path)]})]
        if preview:
            result.append(_image(path))
        return result
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})]


@mcp.tool()
def quick_plot(type: str, params: dict[str, Any], axes: dict[str, Any] | None = None, size: list[float] | None = None,
               style: str | dict[str, Any] | None = None, legend: bool = False, name: str | None = None,
               formats: list[str] | None = None, preview: bool = True) -> Content:
    """Render a single figure type in one call (no spec needed). Use render_figure for multi-panel layouts.

    Args:
        type: Figure type name (see list_figure_types).
        params: That type's params (see describe_figure_type).
        axes: Panel decoration: title, xlabel, ylabel, ylim, caption, box, background, ... (see figure_guide).
        size: Figure [width, height] in inches.
        style: Style preset ("default", "large", "compact", "serif") or overrides dict.
        legend: Add a legend panel to the right.
        name: Output file stem.
        formats: Output formats (default pdf + png).
        preview: Attach a PNG preview.
    """
    panels: list[dict[str, Any]] = [{"type": type, "params": params, "axes": axes or {}}]
    if legend:
        panels.append({"type": "legend"})
    spec: dict[str, Any] = {"panels": panels, "figure": {"grid": [1, len(panels)]}}
    if size:
        spec["figure"]["size"] = size
    if style:
        spec["style"] = style
    return _render(spec, name or type, formats, preview, None)


@mcp.tool()
def render_spec_file(path: str, name: str | None = None, preview: bool = True) -> Content:
    """Render a YAML/JSON spec file from disk; relative paths inside resolve against the file's folder."""
    spec_path = Path(path).expanduser().resolve()
    try:
        spec = load_spec(spec_path)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"could not read {spec_path}: {exc}"]})]
    return _render(spec, name or spec_path.stem, None, preview, str(spec_path.parent))


def _error(exc: Exception) -> str:
    return json.dumps({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})


@mcp.tool()
def papers_search(question: str, keywords: list[str] | None = None, difficulty: int = 4,
                  prioritize: Literal["default", "recency", "historical", "popular"] = "default",
                  published_after: str | None = None, published_before: str | None = None) -> str:
    """Find papers on any topic across arXiv via alphaXiv (needs ALPHAXIV_API_KEY). Use it to find papers close
    to the user's work whose figures are worth copying.

    Args:
        question: What you want, in plain words, e.g. "one-step diffusion distillation for image generation".
        keywords: Exact terms or acronyms as written (["GRPO", "DAPO"]); no guessed expansions.
        difficulty: 1-10 retrieval effort; higher runs follow-up searches and takes longer.
        prioritize: default (about the past year), recency, historical (seminal), or popular (most voted).
        published_after / published_before: YYYY-MM-DD hard date bounds.
    Returns 5-15 ranked papers with [ID=...] handles to pass to paper_read and paper_figures.
    """
    try:
        return papers_mod.discover(question, keywords or [], difficulty, prioritize, published_after,
                                   published_before)
    except Exception as exc:
        return _error(exc)


@mcp.tool()
def paper_read(paper: str, queries: list[str] | None = None, full_text: bool = False) -> str:
    """Read one paper via alphaXiv (needs ALPHAXIV_API_KEY): the PDF pages answering your queries, or the whole
    paper when queries is empty.

    Args:
        paper: arXiv id ("2406.11717"), arXiv/alphaXiv URL, PDF URL, or exact title.
        queries: One short question per string, batched in one call, e.g. ["What does Figure 1 show and how is
            it laid out?", "How are the main results plotted?", "Which baselines are compared?"].
        full_text: Without queries: raw extracted text instead of alphaXiv's structured report.
    """
    try:
        return papers_mod.read(paper, queries, full_text)
    except Exception as exc:
        return _error(exc)


@mcp.tool()
def paper_figures(paper: str, figures: list[int] | None = None, images: bool = True,
                  max_images: int = 8) -> Content:
    """Real figures and captions of any arXiv paper, from its arXiv HTML page or PDF (no key needed); images inline.

    Args:
        paper: arXiv id or arXiv/alphaXiv URL (e.g. an [ID=...] from papers_search).
        figures: Figure numbers to show, e.g. [1, 3]. Default: from Figure 1 on, up to max_images.
        images: False lists every figure's caption without downloading images (cheap overview first).
        max_images: Cap on images returned (subfigures count separately).
    """
    try:
        page, figs = papers_mod.list_figures(paper)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})]
    chosen = [f for f in figs if figures is None or f.number in figures]
    result: Content = []
    files: dict[str, Any] = {}
    budget = max_images if images else 0
    for fig in chosen:
        if budget <= 0:
            break
        try:
            paths = papers_mod.figure_images(paper, fig)[:budget]
        except Exception as exc:
            files[f"figure {fig.number}"] = f"{type(exc).__name__}: {exc}"
            continue
        budget -= len(paths)
        files[f"figure {fig.number}"] = [str(p) for p in paths]
        for i, path in enumerate(paths):
            label = f"Figure {fig.number}" + (f" ({i + 1}/{len(fig.graphics)})" if len(fig.graphics) > 1 else "")
            result.append(TextContent(type="text", text=f"{label}: {fig.caption[:300]}"))
            result.append(_image(path, 1200))
    listing = [f.summary() for f in (chosen if figures else figs)]
    return [_text({"page": page, "figures": listing, "files": files}), *result]


def _icons_dir() -> Path:
    return _output_dir() / "icons"


def _icon_preview(paths: list[Path]) -> ImageContent:
    tiles = [PILImage.open(p).convert("RGBA") for p in paths]
    for t in tiles:
        t.thumbnail((200, 200))
    sheet = PILImage.new("RGBA", (210 * len(tiles), 210), (238, 243, 250, 255))
    for i, t in enumerate(tiles):
        sheet.alpha_composite(t, (210 * i + (210 - t.width) // 2, (210 - t.height) // 2))
    buf = io.BytesIO()
    sheet.convert("RGB").save(buf, format="PNG")
    return ImageContent(type="image", data=base64.b64encode(buf.getvalue()).decode(), mimeType="image/png")


@mcp.tool()
def icon_search(query: str, sets: list[str] | None = None, limit: int = 24) -> str:
    """Find openly licensed icons by plain words (Iconify; no key), e.g. "robot", "inbox", "users".

    Args:
        query: What the icon shows.
        sets: Icon sets to search; default openmoji, twemoji, noto, fluent-emoji-flat (colored) and ph, tabler,
            material-symbols (single-color, tintable).
        limit: Max names returned.
    Returns "set:name" ids for icon_fetch, plus each set's license.
    """
    try:
        return json.dumps(icons_mod.search(query, sets, limit), indent=2)
    except Exception as exc:
        return _error(exc)


@mcp.tool()
def icon_fetch(name: str, color: str | None = None, file_name: str | None = None) -> Content:
    """Download one icon ("set:name" from icon_search) as a transparent PNG for a diagram node's `image`.

    Args:
        name: e.g. "openmoji:robot", "ph:users-three".
        color: Hex tint for single-color sets (ph, tabler, material-symbols), e.g. "#0F4D92".
        file_name: Output stem in FIGKIT_OUTPUT_DIR/icons (default from the name).
    """
    try:
        path, license_ = icons_mod.fetch(name, _icons_dir() / _safe_name(file_name, name.replace(":", "_")), color)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})]
    return [_text({"ok": True, "file": str(path), "license": license_}), _icon_preview([path])]


@mcp.tool()
def icon_draw(file_name: str, svg: str | None = None, pixels: list[str] | None = None,
              palette: dict[str, str] | None = None) -> Content:
    """Save an icon you draw yourself as a transparent PNG for a diagram node's `image` (no key). Look at the
    preview and redraw if needed.

    Draw an original design (never a character, logo, or artwork from a franchise, brand, or paper), centered and
    filling most of the canvas, no text, no background. Match the figure: reuse its palette hexes.

    Args:
        file_name: Output stem in FIGKIT_OUTPUT_DIR/icons, e.g. "coordinator".
        svg: Standalone SVG, e.g. <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">...</svg>; suits
            flat (solid fills, bold dark outline) and line (uniform strokes) styles. A copy is saved as .svg.
        pixels: Pixel art instead of svg: rows of equal-length strings (about 32x32), one character per pixel,
            '.' transparent. A one-pixel dark outline and two-tone shading read well at small sizes.
        palette: For pixels, character -> '#rrggbb', e.g. {"k": "#1a1a2e", "b": "#4c8bf5"}.
    """
    try:
        path = icons_mod.draw(_icons_dir() / _safe_name(file_name, "icon"), svg, pixels, palette)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})]
    return [_text({"ok": True, "file": str(path)}), _icon_preview([path])]


@mcp.tool()
def icon_prepare(path: str, names: list[str] | None = None, colors: list[str] | None = None,
                 gap: int = 25) -> Content:
    """Turn any picture or sheet of pictures into clean transparent icons (no key): removes the background that
    touches the border, splits a sheet along empty space, trims, and optionally recolors.

    Args:
        path: Image file, e.g. a generated sheet of four characters on white.
        names: One name per icon, in reading order.
        colors: Recolor a single icon into one copy per hex color (names then name the copies).
        gap: Minimum empty pixels between icons on a sheet.
    """
    try:
        paths = icons_mod.prepare(path, _icons_dir(), names, colors, gap)
    except Exception as exc:
        return [_text({"ok": False, "errors": [f"{type(exc).__name__}: {exc}"]})]
    return [_text({"ok": True, "files": [str(p) for p in paths]}), _icon_preview(paths)]


def main() -> None:
    matplotlib.use("Agg")
    mcp.run()


if __name__ == "__main__":
    main()
