"""`figkit` command line: learn from arXiv papers via alphaXiv, get icons, discover plot types, scaffold, validate,
and render specs.

Every subcommand accepts `--json` so agents can parse results; errors then come back as
`{"ok": false, "errors": [...]}` with a non-zero exit code.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
import yaml

from figkit import icons, papers
from figkit.gif import save_gif
from figkit.registry import get_plot, list_plots, load_plugin
from figkit.spec import AXES_KEYS, load_spec, render_spec, validate_spec
from figkit.style import PALETTE, STYLE_PRESETS


def _emit(payload: Any, as_json: bool, text: str) -> None:
    print(json.dumps(payload, indent=2, default=str) if as_json else text)


def _fail(errors: list[str], as_json: bool) -> int:
    if as_json:
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
    else:
        print("error:\n  - " + "\n  - ".join(errors), file=sys.stderr)
    return 1


def example_spec(plot_type: str) -> dict[str, Any]:
    plot = get_plot(plot_type)
    axes: dict[str, Any] = {"title": plot.name.replace("_", " ").title()}
    if plot.projection == "polar":
        axes["title_pad"] = 40
    panels: list[dict[str, Any]] = [{"type": plot.name, "params": plot.example, "axes": axes}]
    if plot.has_legend:
        panels.append({"type": "legend"})
    return {
        "style": "default",
        "figure": {"size": [6 * len(panels), 5], "grid": [1, len(panels)]},
        "panels": panels,
        "output": {"path": f"figures/{plot.name}_example", "formats": ["png", "pdf"], "dpi": 300},
    }


def cmd_list(args: argparse.Namespace) -> int:
    plots = list_plots()
    if args.json:
        _emit([{"name": p.name, "summary": p.summary, "tags": list(p.tags)} for p in plots], True, "")
    else:
        width = max(len(p.name) for p in plots)
        print("\n".join(f"{p.name:<{width}}  {p.summary}" for p in plots))
    return 0


def cmd_describe(args: argparse.Namespace) -> int:
    try:
        plot = get_plot(args.plot_type)
    except KeyError as exc:
        return _fail([str(exc.args[0])], args.json)
    info = plot.to_dict()
    lines = [f"{plot.name}: {plot.summary}", ""]
    if plot.description:
        lines += [plot.description, ""]
    lines.append("params:")
    for p in plot.params:
        req = "required" if p.required else f"default={p.default!r}"
        lines.append(f"  {p.name} ({p.type}; {req}): {p.help}")
    lines += ["", "example params:", json.dumps(plot.example, indent=2)]
    _emit(info, args.json, "\n".join(lines))
    return 0


def cmd_example(args: argparse.Namespace) -> int:
    try:
        spec = example_spec(args.plot_type)
    except KeyError as exc:
        return _fail([str(exc.args[0])], args.json)
    text = json.dumps(spec, indent=2) if args.json else yaml.safe_dump(spec, sort_keys=False)
    if args.output:
        Path(args.output).write_text(text)
        print(f"wrote {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        spec = load_spec(args.spec)
    except Exception as exc:
        return _fail([f"could not read {args.spec}: {exc}"], args.json)
    errors = validate_spec(spec, Path(args.spec).parent)
    if errors:
        return _fail(errors, args.json)
    _emit({"ok": True}, args.json, "ok")
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    try:
        saved = render_spec(args.spec, out_path=args.output)
    except Exception as exc:
        return _fail([f"{type(exc).__name__}: {exc}"], args.json)
    _emit({"ok": True, "files": [str(p) for p in saved]}, args.json, "\n".join(str(p) for p in saved))
    return 0


def cmd_gif(args: argparse.Namespace) -> int:
    try:
        duration = None
        if args.duration:
            values = [float(v) for v in args.duration.split(",")]
            duration = values[0] if len(values) == 1 else values
        path = save_gif(args.frames, args.output, fps=args.fps, duration=duration,
                        loop=None if args.once else args.loop, size=args.size,
                        background=None if args.transparent else args.background, colors=args.colors,
                        dither=not args.no_dither, optimize=args.optimize, disposal=args.disposal)
    except Exception as exc:
        return _fail([f"{type(exc).__name__}: {exc}"], args.json)
    _emit({"ok": True, "files": [str(path)]}, args.json, str(path))
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    info = {
        "palette": PALETTE,
        "style_presets": {k: vars(v) for k, v in STYLE_PRESETS.items()},
        "panel_axes_keys": list(AXES_KEYS),
        "special_panels": ["legend", "empty"],
    }
    text = "\n".join([
        "palette:", *[f"  {k}: {v}" for k, v in PALETTE.items()],
        "style presets: " + ", ".join(STYLE_PRESETS),
        "panel `axes` keys: " + ", ".join(AXES_KEYS),
        "special panel types: legend, empty",
    ])
    _emit(info, args.json, text)
    return 0


def cmd_papers(args: argparse.Namespace) -> int:
    text = " ".join(args.terms)
    try:
        if args.action == "search":
            keywords = [k.strip() for k in args.keywords.split(",")] if args.keywords else []
            out = papers.discover(text, keywords, args.difficulty, args.prioritize, args.after, args.before)
            _emit({"ok": True, "results": out}, args.json, out)
        elif args.action == "read":
            out = papers.read(text, args.query, args.full_text)
            _emit({"ok": True, "content": out}, args.json, out)
        else:
            page, figs = papers.list_figures(text)
            chosen = [f for f in figs if not args.fig or f.number in args.fig]
            info = []
            for fig in chosen:
                entry = fig.summary()
                if not args.list:
                    entry["files"] = [str(p) for p in papers.figure_images(text, fig)]
                info.append(entry)
            lines = [page] + [f"Figure {e['figure']}: {e['caption'][:160]}" +
                              "".join(f"\n    {p}" for p in e.get("files", [])) for e in info]
            _emit({"ok": True, "page": page, "figures": info}, args.json, "\n".join(lines))
    except Exception as exc:
        return _fail([f"{type(exc).__name__}: {exc}"], args.json)
    return 0


def _csv(value: str | None) -> list[str] | None:
    return [x.strip() for x in value.split(",")] if value else None


def cmd_icons(args: argparse.Namespace) -> int:
    text = " ".join(args.terms)
    try:
        if args.action == "search":
            found = icons.search(text, _csv(args.sets), args.limit)
            lines = found["icons"] + [""] + [f"{k}: {v}" for k, v in found["licenses"].items()]
            _emit({"ok": True, **found}, args.json, "\n".join(lines))
        elif args.action == "fetch":
            path, license_ = icons.fetch(text, args.output or text.replace(":", "_"), args.color)
            _emit({"ok": True, "file": str(path), "license": license_}, args.json, f"{path}  ({license_})")
        elif args.action == "draw":
            src = Path(text).expanduser()
            out = args.output or str(src.with_suffix(""))
            if src.suffix.lower() == ".svg":
                path = icons.draw(out, svg=src.read_text())
            else:
                grid = json.loads(src.read_text())
                path = icons.draw(out, pixels=grid.get("pixels"), palette=grid.get("palette"))
            _emit({"ok": True, "file": str(path)}, args.json, str(path))
        else:
            paths = icons.prepare(text, args.output or ".", _csv(args.names), _csv(args.colors), args.gap)
            _emit({"ok": True, "files": [str(p) for p in paths]}, args.json, "\n".join(map(str, paths)))
    except Exception as exc:
        return _fail([f"{type(exc).__name__}: {exc}"], args.json)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="figkit", description="Publication figures from declarative specs.")
    parser.add_argument("--plugin", action="append", default=[], help="Extra plot-type module or .py file (repeatable)")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, fn, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--json", action="store_true", help="Machine-readable output")
        p.set_defaults(func=fn)
        return p

    add("list", cmd_list, "List available plot types")
    add("describe", cmd_describe, "Show params and an example for a plot type").add_argument("plot_type")
    p = add("example", cmd_example, "Print a runnable starter spec for a plot type")
    p.add_argument("plot_type")
    p.add_argument("-o", "--output", help="Write the spec to this file instead of stdout")
    add("validate", cmd_validate, "Check a spec without rendering").add_argument("spec")
    p = add("render", cmd_render, "Render a spec to image files")
    p.add_argument("spec")
    p.add_argument("-o", "--output", help="Override output path (suffix optional)")
    p = add("gif", cmd_gif, "Combine images into a GIF in the supplied order")
    p.add_argument("frames", nargs="+", help="Image paths, in playback order (first frame of each image)")
    p.add_argument("-o", "--output", required=True, help="Output GIF path")
    timing = p.add_mutually_exclusive_group()
    timing.add_argument("--fps", type=float, help="Frames per second (default 10)")
    timing.add_argument("--duration", help="Milliseconds per frame, or comma-separated per-frame durations")
    looping = p.add_mutually_exclusive_group()
    looping.add_argument("--loop", type=int, default=0, help="Repeat count; 0 loops forever (default)")
    looping.add_argument("--once", action="store_true", help="Play once")
    p.add_argument("--size", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), help="Fit/pad frames to these pixels")
    background = p.add_mutually_exclusive_group()
    background.add_argument("--background", default="white", help="Background color (default white)")
    background.add_argument("--transparent", action="store_true", help="Preserve binary transparency")
    p.add_argument("--colors", type=int, default=256, help="Palette size, 2-256 (default 256)")
    p.add_argument("--no-dither", action="store_true", help="Disable palette dithering")
    p.add_argument("--optimize", action="store_true", help="Enable Pillow GIF optimization")
    p.add_argument("--disposal", type=int, default=2, choices=range(4), help="GIF disposal method (default 2: clear)")
    add("info", cmd_info, "Show palette, style presets, and panel keys")
    p = add("papers", cmd_papers, "Any arXiv paper: search | read (alphaXiv, needs ALPHAXIV_API_KEY) | figures")
    p.add_argument("action", choices=["search", "read", "figures"])
    p.add_argument("terms", nargs="+", help="search: the question; read/figures: arXiv id, URL, or exact title")
    p.add_argument("--keywords", help="search: exact terms, comma-separated (e.g. GRPO,DAPO)")
    p.add_argument("--difficulty", type=int, default=4, help="search: retrieval effort 1-10")
    p.add_argument("--prioritize", default="default", choices=list(papers.PRIORITIES))
    p.add_argument("--after", help="search: published on/after YYYY-MM-DD")
    p.add_argument("--before", help="search: published on/before YYYY-MM-DD")
    p.add_argument("--query", action="append", default=[], help="read: a question for the paper (repeatable)")
    p.add_argument("--full-text", action="store_true", help="read without --query: raw text, not the report")
    p.add_argument("--fig", type=int, action="append", default=[], help="figures: figure number (repeatable)")
    p.add_argument("--list", action="store_true", help="figures: captions only, no downloads")
    p = add("icons", cmd_icons, "Icons for diagrams: search | fetch (open icon sets) | draw (SVG or pixel grid) | prepare")
    p.add_argument("action", choices=["search", "fetch", "draw", "prepare"])
    p.add_argument("terms", nargs="+", help="search: words; fetch: set:name; draw: .svg or pixel-grid .json; "
                                            "prepare: image path")
    p.add_argument("-o", "--output", help="fetch/draw: output file; prepare: output folder")
    p.add_argument("--sets", help="search: icon sets, comma-separated (default: " + ",".join(icons.ICON_SETS) + ")")
    p.add_argument("--limit", type=int, default=24, help="search: max results")
    p.add_argument("--color", help="fetch: hex tint for single-color sets (ph, tabler, material-symbols)")
    p.add_argument("--colors", help="prepare: recolor one icon into these, comma-separated")
    p.add_argument("--names", help="prepare: one name per icon on the sheet, comma-separated")
    p.add_argument("--gap", type=int, default=25, help="prepare: min empty pixels between icons")
    return parser


def main(argv: list[str] | None = None) -> int:
    matplotlib.use("Agg")
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)
    if extra and args.command in ("papers", "icons") and not any(e.startswith("-") for e in extra):
        args.terms += extra
    elif extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")
    for plugin in args.plugin:
        load_plugin(plugin)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
