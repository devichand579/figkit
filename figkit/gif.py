"""GIF encoding for arbitrary image sequences, using the existing Pillow dependency."""

from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageColor, ImageOps

GIF_OPTIONS = {"fps", "duration", "loop", "size", "background", "colors", "dither", "optimize", "disposal"}


def gif_options(options: dict[str, Any], count: int) -> dict[str, Any]:
    """Validate options before rendering and resolve timing to GIF's 10 ms ticks."""
    unknown = set(options) - GIF_OPTIONS
    if unknown:
        raise ValueError(f"unknown GIF settings {sorted(unknown)}; allowed: {sorted(GIF_OPTIONS)}")
    if count < 1:
        raise ValueError("GIF needs at least one frame")
    opts = {"fps": None, "duration": None, "loop": 0, "size": None, "background": "white",
            "colors": 256, "dither": True, "optimize": False, "disposal": 2, **options}
    fps, duration = opts.pop("fps"), opts["duration"]
    if fps is not None and duration is not None:
        raise ValueError("choose either fps or duration, not both")

    def number(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    if duration is None:
        fps = 10 if fps is None else fps
        if not number(fps) or not 1000 / 655350 <= fps <= 100:
            raise ValueError("fps must be finite and between 1000/655350 and 100")
        duration = 1000 / fps
    durations = duration if isinstance(duration, list) else [duration] * count
    if len(durations) != count:
        raise ValueError(f"duration must have one value per frame ({count})")
    if any(not number(d) or not 10 <= d <= 655350 for d in durations):
        raise ValueError("duration values must be finite milliseconds between 10 and 655350")
    opts["duration"] = [int(d / 10 + 0.5) * 10 for d in durations]
    for key, low, high in (("loop", 0, 65535), ("colors", 2, 256), ("disposal", 0, 3)):
        value = opts[key]
        if key == "loop" and value is None:
            continue
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be an integer between {low} and {high}" +
                             (" or null (play once)" if key == "loop" else ""))
    for key in ("dither", "optimize"):
        if type(opts[key]) is not bool:
            raise ValueError(f"{key} must be a boolean")
    size = opts["size"]
    if size is not None and (not isinstance(size, (list, tuple)) or len(size) != 2 or
                             any(type(v) is not int or not 1 <= v <= 65535 for v in size)):
        raise ValueError("size must be [width, height] in pixels, each between 1 and 65535")
    background = opts["background"]
    if background is not None:
        try:
            rgba = ImageColor.getcolor(background, "RGBA")
            if rgba[3] != 255:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise ValueError("background must be an opaque Pillow color or null for transparency") from None
    return opts


def save_gif(
    frames: Iterable[Image.Image | str | Path],
    out_path: str | Path,
    *,
    fps: float | None = None,
    duration: float | list[float] | None = None,
    loop: int | None = 0,
    size: list[int] | tuple[int, int] | None = None,
    background: str | None = "white",
    colors: int = 256,
    dither: bool = True,
    optimize: bool = False,
    disposal: int = 2,
) -> Path:
    """Encode images in order; paths contribute their first frame. Inputs are never modified.

    fps defaults to 10; duration is milliseconds (one value or one per input frame).
    loop=0 loops forever, null/None plays once, positive values repeat that many times.
    size fits/pads images without stretching; otherwise all frames must have equal dimensions.
    background=None preserves binary transparency (alpha <128); GIF cannot retain partial alpha.
    A shared palette reduces flicker. Identical consecutive frames may be combined by Pillow.
    """
    sources = list(frames)
    opts = gif_options({"fps": fps, "duration": duration, "loop": loop, "size": size,
                        "background": background, "colors": colors, "dither": dither,
                        "optimize": optimize, "disposal": disposal}, len(sources))
    images = []
    target_size = tuple(size) if size is not None else None
    for index, source in enumerate(sources):
        if isinstance(source, Image.Image):
            frame = source.convert("RGBA")
        else:
            with Image.open(source) as opened:
                frame = opened.convert("RGBA")
        target_size = target_size or frame.size
        if any(v > 65535 for v in target_size):
            raise ValueError("GIF dimensions cannot exceed 65535 pixels")
        if size is not None:
            frame = ImageOps.contain(frame, target_size, Image.Resampling.LANCZOS)
        elif frame.size != target_size:
            raise ValueError(f"frame {index} has size {frame.size}; expected {target_size}; set size to fit/pad")
        canvas = Image.new("RGBA", target_size, background or (0, 0, 0, 0))
        canvas.alpha_composite(frame, ((target_size[0] - frame.width) // 2, (target_size[1] - frame.height) // 2))
        images.append(canvas)

    # Sample every frame to build one palette, bounded to roughly one million pixels.
    tile = max(1, min(64, int(math.sqrt(1048576 / len(images)))))
    sample = Image.new("RGB", (tile, tile * len(images)), "white")
    for i, frame in enumerate(images):
        sample.paste(frame.convert("RGB").resize((tile, tile)), (0, i * tile))
    transparent = background is None
    palette = sample.quantize(colors=colors - int(transparent), method=Image.Quantize.MEDIANCUT)
    # Fill unused entries with an existing color, so quantize cannot select stray black entries.
    used = max(palette.tobytes()) + 1
    palette_data = palette.getpalette()[:used * 3]
    palette.putpalette((palette_data + palette_data[:3] * (256 - used))[:768])
    encoded = []
    for frame in images:
        indexed = frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE)
        if transparent:
            indexed = indexed.point(lambda index: 0 if index == 255 else index)
            indexed.paste(255, mask=frame.getchannel("A").point(lambda a: 255 if a < 128 else 0))
            indexed.info["transparency"] = 255
        encoded.append(indexed)

    path = Path(out_path)
    if path.suffix.lower() != ".gif":
        path = path.with_suffix(".gif")
    path.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {"duration": opts["duration"], "optimize": optimize, "disposal": disposal}
    if loop is not None:
        kwargs["loop"] = loop
    if transparent:
        kwargs.update(transparency=255, background=255)
    # A failed encode must not truncate an existing output.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".gif", delete=False) as handle:
            temporary = Path(handle.name)
            encoded[0].save(handle, format="GIF", save_all=True, append_images=encoded[1:], **kwargs)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return path
