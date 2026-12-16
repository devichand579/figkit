"""Animate any registered figure type with independent per-frame spec overrides."""

from __future__ import annotations

import copy
import io
import math
from pathlib import Path
from typing import Any, Mapping

from matplotlib import pyplot as plt
from PIL import Image

from figkit.export import SUPPORTED_FORMATS, finalize_figure, prepare_figure
from figkit.gif import gif_options, save_gif


def _merge(base: Any, override: Any) -> Any:
    if isinstance(base, Mapping) and isinstance(override, Mapping):
        result = copy.deepcopy(dict(base))
        for key, value in override.items():
            result[key] = _merge(result.get(key), value)
        return result
    return copy.deepcopy(override)


def animation_frames(spec: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Merge each frame independently with the base; lists (including panels) replace whole lists."""
    animation = spec.get("animation")
    if not isinstance(animation, Mapping):
        raise ValueError("animation must be a mapping")
    frames = animation.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("animation.frames must be a non-empty list of spec overrides")
    gif_options({k: v for k, v in animation.items() if k != "frames"}, len(frames))
    base = {k: v for k, v in spec.items() if k not in ("animation", "output")}
    result = []
    for i, frame in enumerate(frames):
        if not isinstance(frame, Mapping):
            raise ValueError(f"animation.frames[{i}] must be a mapping")
        if set(frame) & {"animation", "output"}:
            raise ValueError(f"animation.frames[{i}]: animation and output belong at the top level")
        result.append(_merge(base, frame))
    return result


def _output_options(spec: Mapping[str, Any]) -> dict[str, Any]:
    output = spec.get("output", {})
    allowed = {"path", "formats", "dpi", "pad", "tight_layout", "tight_bbox"}
    if not isinstance(output, Mapping):
        raise ValueError("output must be a mapping")
    if set(output) - allowed:
        raise ValueError(f"unknown animation output settings {sorted(set(output) - allowed)}; allowed: {sorted(allowed)}")
    output = dict(output)
    formats = output.get("formats", ["gif"])
    if not isinstance(formats, list) or not formats or any(not isinstance(f, str) or f.lower() not in SUPPORTED_FORMATS for f in formats):
        raise ValueError(f"output.formats must be a non-empty list chosen from {SUPPORTED_FORMATS}")
    output["formats"] = list(dict.fromkeys(f.lower() for f in formats))
    if "gif" not in output["formats"]:
        raise ValueError("animation output.formats must include gif; other formats export the first frame")
    for key, default in (("dpi", 100), ("pad", 2)):
        value = output.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (key == "dpi" and value == 0):
            raise ValueError(f"output.{key} must be a finite {'positive' if key == 'dpi' else 'non-negative'} number")
        output[key] = value
    for key in ("tight_layout", "tight_bbox"):
        if key in output and type(output[key]) is not bool:
            raise ValueError(f"output.{key} must be a boolean")
    if output.get("tight_bbox"):
        raise ValueError("animation requires output.tight_bbox=false to keep a fixed canvas")
    return output


def validate_animation(spec: Mapping[str, Any], base_dir: str | Path = ".") -> list[str]:
    from figkit.spec import validate_spec

    try:
        frames = animation_frames(spec)
        output = _output_options(spec)
    except ValueError as exc:
        return [str(exc)]
    errors = []
    canvas = None
    for i, frame in enumerate(frames):
        try:
            errors.extend(f"animation.frames[{i}]: {error}" for error in validate_spec(frame, base_dir))
            figure = frame.get("figure", {})
            grid = figure.get("grid", [1, len(frame.get("panels", []))])
            size = figure.get("size", [6 * grid[1], 5 * grid[0]])
            if not isinstance(size, (list, tuple)) or len(size) != 2 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in size
            ):
                raise ValueError("figure.size must contain two finite positive dimensions in inches")
            pixels = tuple(int(v * output["dpi"]) for v in size)
            if any(not 1 <= v <= 65535 for v in pixels):
                raise ValueError("figure.size times output.dpi must be between 1 and 65535 pixels")
            canvas = canvas or pixels
            if pixels != canvas and spec["animation"].get("size") is None:
                raise ValueError("frame dimensions differ; keep figure.size fixed or set animation.size to fit/pad")
        except (TypeError, ValueError, KeyError, AttributeError, IndexError) as exc:
            errors.append(f"animation.frames[{i}]: {exc}")
    return errors


def render_animation(spec: Mapping[str, Any], base_dir: str | Path = ".",
                     out_path: str | Path | None = None) -> list[Path]:
    """Render animation.frames to GIF. Extra output formats save the first frame.

    Every frame supports all normal figure features, including plugins, layers and $file/$ref.
    Dictionaries merge recursively; lists replace. Frames do not accumulate changes.
    GIF options live under animation; output controls path, formats, dpi, pad and tight_layout.
    """
    from figkit.spec import build_figure

    errors = validate_animation(spec, base_dir)
    if errors:
        raise ValueError("Invalid animation spec:\n  - " + "\n  - ".join(errors))
    output = _output_options(spec)
    options = {k: v for k, v in spec["animation"].items() if k != "frames"}
    target = Path(out_path) if out_path else Path(base_dir) / output.get("path", "figures/animation")
    if target.suffix.lower().lstrip(".") in SUPPORTED_FORMATS:
        target = target.with_suffix("")
    images = []
    first_figure = None
    before = set(plt.get_fignums())
    try:
        for i, frame_spec in enumerate(animation_frames(spec)):
            fig = build_figure(frame_spec, base_dir)
            if i == 0:
                first_figure = fig
            tight = output.get("tight_layout", not any(k in frame_spec.get("figure", {}) for k in ("wspace", "hspace")))
            prepare_figure(fig, output["pad"], tight)
            with io.BytesIO() as buffer:
                fig.savefig(buffer, format="png", dpi=output["dpi"], transparent=True)
                buffer.seek(0)
                with Image.open(buffer) as image:
                    images.append(image.convert("RGBA"))
            if i != 0:
                plt.close(fig)
        gif = save_gif(images, target.with_suffix(".gif"), **options)
        saved = {"gif": gif}
        static = [f for f in output["formats"] if f != "gif"]
        if static:
            paths = finalize_figure(first_figure, target, formats=static, dpi=output["dpi"], tight=False)
            saved.update(zip(static, paths))
        return [saved[f] for f in output["formats"]]
    finally:
        for number in set(plt.get_fignums()) - before:
            plt.close(number)
