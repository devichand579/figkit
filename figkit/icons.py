"""Icons for diagrams: clean up any image into transparent icons, fetch openly licensed icons, or draw one.

Three sources, all ending as transparent PNGs that a diagram node can use via `image: path`:
  prepare   any picture or sheet of pictures (generated elsewhere, screenshots): remove the background that
            touches the border (white bellies and envelopes inside an icon stay), split a sheet into icons,
            trim, and optionally recolor.
  fetch     icons by name from openly licensed sets through the Iconify API (https://iconify.design), e.g.
            "openmoji:robot", "twemoji:fox", "ph:users-three". Each result reports its set's license.
  draw      an icon written by the caller (usually the agent using figkit) as SVG markup or as a pixel grid
            with a palette; figkit rasterizes it with a transparent background (pixel grids with hard edges).
            No model or key is involved: the agent already is one.
"""

from __future__ import annotations

import colorsys
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import fitz
import numpy as np
from PIL import Image

ICONIFY_URL = "https://api.iconify.design"
ICON_SETS = ("openmoji", "twemoji", "noto", "fluent-emoji-flat", "ph", "tabler", "material-symbols")
ICON_PX = 512


class IconError(RuntimeError):
    pass


def _http(url: str, data: bytes | None = None, headers: dict[str, str] | None = None, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "figkit-icons", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _save(img: Image.Image, out: str | Path) -> Path:
    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out.with_suffix(".png"))
    return out.with_suffix(".png")


# ---------------------------------------------------------------- prepare: any image -> clean transparent icons

def cutout(img: Image.Image, light: int = 225, tolerance: int = 25) -> Image.Image:
    """Make the near-white background connected to the image border transparent; enclosed whites stay opaque."""
    rgba = np.asarray(img.convert("RGBA")).copy()
    rgb = rgba[..., :3].astype(int)
    candidate = (rgb.min(axis=2) > light) & (rgb.max(axis=2) - rgb.min(axis=2) < tolerance) | (rgba[..., 3] == 0)
    bg = np.zeros_like(candidate)
    bg[0], bg[-1], bg[:, 0], bg[:, -1] = candidate[0], candidate[-1], candidate[:, 0], candidate[:, -1]
    while True:
        grown = bg.copy()
        grown[1:] |= bg[:-1]
        grown[:-1] |= bg[1:]
        grown[:, 1:] |= bg[:, :-1]
        grown[:, :-1] |= bg[:, 1:]
        grown &= candidate
        if (grown == bg).all():
            break
        bg = grown
    rgba[bg, 3] = 0
    return Image.fromarray(rgba, "RGBA")


def trim(img: Image.Image, pad: int = 2) -> Image.Image:
    """Crop to the opaque content plus a small transparent margin."""
    box = img.getchannel("A").getbbox()
    if box is None:
        raise IconError("image is fully transparent after background removal")
    x0, y0, x1, y1 = box
    return img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad)))


def _runs(mask: np.ndarray, gap: int) -> list[tuple[int, int]]:
    idx = np.where(mask)[0]
    if not len(idx):
        return []
    breaks = np.where(np.diff(idx) > gap)[0]
    starts, ends = np.r_[idx[0], idx[breaks + 1]], np.r_[idx[breaks], idx[-1]]
    return list(zip(starts.tolist(), (ends + 1).tolist()))


def split(img: Image.Image, gap: int = 25, min_px: int = 12) -> list[Image.Image]:
    """Split a transparent sheet into icons along empty columns, then empty rows; reading order, left to right."""
    alpha = np.asarray(img.getchannel("A")) > 0
    pieces = []
    for y0, y1 in _runs(alpha.any(axis=1), gap):
        for x0, x1 in _runs(alpha[y0:y1].any(axis=0), gap):
            piece = trim(img.crop((max(0, x0 - 2), max(0, y0 - 2), min(img.width, x1 + 2), min(img.height, y1 + 2))))
            if min(piece.size) >= min_px:
                pieces.append(piece)
    return pieces


def recolor(img: Image.Image, color: str) -> Image.Image:
    """Shift the icon's dominant hue to `color`, keeping outlines, whites, and differently colored accents."""
    img = img.convert("RGBA")
    hsv = np.asarray(img.convert("RGB").convert("HSV")).astype(float) / 255
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    vivid = (np.asarray(img.getchannel("A")) > 0) & (s > 0.25) & (v > 0.2)
    if not vivid.any():
        raise IconError("icon has no colored area to recolor")
    dominant = (np.histogram(h[vivid], bins=36, range=(0, 1))[0].argmax() + 0.5) / 36
    near = vivid & (np.minimum(abs(h - dominant), 1 - abs(h - dominant)) < 0.09)
    th, ts, _ = colorsys.rgb_to_hsv(*[int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    h[near] = (h[near] - dominant + th) % 1
    s[near] = np.clip(s[near] * ts / max(float(np.median(s[near])), 1e-3), 0, 1)
    rgb = Image.fromarray((hsv * 255).round().astype(np.uint8), "HSV").convert("RGB")
    rgb.putalpha(img.getchannel("A"))
    return rgb


def prepare(source: str | Path, out_dir: str | Path, names: list[str] | None = None,
            colors: list[str] | None = None, gap: int = 25) -> list[Path]:
    """Background removal + splitting + trimming for one picture or a sheet; returns the saved PNG paths.

    names: one per icon in reading order (required when the sheet holds several). colors: recolor copies of
    a single icon, one output per color (names then name each copy).
    """
    img = cutout(Image.open(Path(source).expanduser()))
    pieces = split(img, gap)
    if not pieces:
        raise IconError(f"{source}: nothing left after background removal")
    if colors:
        if len(pieces) != 1:
            raise IconError(f"colors recolor a single icon, but {source} holds {len(pieces)}")
        pieces = [recolor(pieces[0], c) for c in colors]
    stem = Path(source).stem
    names = names or ([stem] if len(pieces) == 1 else [f"{stem}_{i + 1}" for i in range(len(pieces))])
    if len(names) != len(pieces):
        raise IconError(f"{source}: found {len(pieces)} icons but got {len(names)} names; "
                        f"try a different gap (now {gap}px) or fix the names")
    return [_save(p, Path(out_dir) / n) for p, n in zip(pieces, names)]


# ---------------------------------------------------------------- fetch: openly licensed icon sets via Iconify

def search(query: str, sets: list[str] | None = None, limit: int = 24) -> dict[str, Any]:
    """{"icons": ["set:name", ...], "licenses": {set: "License (author)"}} for a plain-words query."""
    params = urllib.parse.urlencode({"query": query, "limit": max(32, limit),
                                     "prefixes": ",".join(sets or ICON_SETS)})
    data = json.loads(_http(f"{ICONIFY_URL}/search?{params}"))
    licenses = {k: f"{v.get('license', {}).get('title', '?')} ({v.get('author', {}).get('name', '?')})"
                for k, v in data.get("collections", {}).items()}
    return {"icons": data.get("icons", [])[:limit], "licenses": licenses}


def _rasterize_svg(svg: bytes, px: int = ICON_PX) -> Image.Image:
    doc = fitz.open(stream=svg, filetype="svg")
    rect = doc[0].rect
    zoom = px / max(rect.width, rect.height, 1)
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=True)
    return Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)


def fetch(name: str, out: str | Path, color: str | None = None, px: int = ICON_PX) -> tuple[Path, str]:
    """Download one icon ("set:name") as a transparent PNG; returns (path, its set's license). `color` tints
    single-color sets such as ph or tabler."""
    if ":" not in name:
        raise IconError(f"icon names look like 'openmoji:robot'; got {name!r} (use search first)")
    prefix, icon = name.split(":", 1)
    query = urllib.parse.urlencode({"height": px, **({"color": color} if color else {})})
    try:
        svg = _http(f"{ICONIFY_URL}/{prefix}/{icon}.svg?{query}")
    except urllib.error.HTTPError as exc:
        raise IconError(f"no icon {name!r} (HTTP {exc.code}); search for the exact name first") from exc
    if not svg.lstrip().startswith(b"<svg"):
        raise IconError(f"no icon {name!r}; search for the exact name first")
    info = json.loads(_http(f"{ICONIFY_URL}/collections?prefixes={prefix}")).get(prefix, {})
    license_ = f"{info.get('license', {}).get('title', 'unknown license')} ({info.get('author', {}).get('name', '?')})"
    return _save(trim(_rasterize_svg(svg, px), 0), out), license_


# ---------------------------------------------------------------- draw: SVG or a pixel grid -> PNG

def _pixel_image(pixels: list[str], palette: dict[str, str], px: int) -> Image.Image:
    if not pixels or not all(isinstance(r, str) for r in pixels):
        raise IconError("pixels must be a non-empty list of strings, one per row")
    unknown = sorted({ch for row in pixels for ch in row} - set(palette) - {".", " "})
    if unknown:
        raise IconError(f"pixels use characters missing from the palette: {unknown}")
    width = max(len(r) for r in pixels)
    grid = np.zeros((len(pixels), width, 4), np.uint8)
    for y, row in enumerate(pixels):
        for x, ch in enumerate(row):
            if ch in palette:
                hexc = palette[ch].lstrip("#")
                if not re.fullmatch(r"[0-9a-fA-F]{6}", hexc):
                    raise IconError(f"palette[{ch!r}] must be '#rrggbb', got {palette[ch]!r}")
                grid[y, x] = [int(hexc[i:i + 2], 16) for i in (0, 2, 4)] + [255]
    scale = max(1, px // max(width, len(pixels)))
    return Image.fromarray(grid, "RGBA").resize((width * scale, len(pixels) * scale), Image.NEAREST)


def draw(out: str | Path, svg: str | None = None, pixels: list[str] | None = None,
         palette: dict[str, str] | None = None, px: int = ICON_PX) -> Path:
    """Save a caller-drawn icon as a trimmed transparent PNG (and the SVG next to it).

    svg: standalone SVG markup (no background rectangle). pixels: rows of equal-length strings, one character
    per pixel, '.' or ' ' transparent, with palette mapping each other character to '#rrggbb'.
    """
    if (svg is None) == (pixels is None):
        raise IconError("give exactly one of svg or pixels")
    if pixels is not None:
        img = _pixel_image(pixels, palette or {}, px)
    else:
        match = re.search(r"<svg\b.*?</svg>", svg, re.S)
        if not match:
            raise IconError("svg must contain <svg ...>...</svg>")
        try:
            img = _rasterize_svg(match.group(0).encode(), px)
        except Exception as exc:
            raise IconError(f"the SVG could not be drawn: {exc}") from exc
        dest = Path(out).expanduser().with_suffix(".svg")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(match.group(0))
    return _save(trim(img, 0), out)
