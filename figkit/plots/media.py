"""Raster-content panels: word clouds and images."""

from __future__ import annotations

import matplotlib as mpl
import numpy as np
from matplotlib import font_manager
from matplotlib.colors import to_hex
from matplotlib.patches import Rectangle
from PIL import Image
from wordcloud import WordCloud

from figkit.context import resolve_asset
from figkit.registry import register_plot
from figkit.style import resolve_color

MASK_SHAPES = ("rectangle", "circle", "ellipse")


def _mask(shape: str, width: int, height: int) -> np.ndarray | None:
    if shape == "rectangle":
        return None
    yy, xx = np.mgrid[:height, :width]
    cx, cy = width / 2, height / 2
    rx, ry = (min(cx, cy), min(cx, cy)) if shape == "circle" else (cx, cy)
    outside = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 > 1
    return np.where(outside, 255, 0).astype(np.uint8)


@register_plot(
    "wordcloud",
    tags=("text", "concepts", "qualitative"),
    has_legend=False,
    example={"words": {"people": 30, "music": 22, "knowledge": 18, "energy": 16, "power": 15, "creativity": 12,
                       "imagination": 11, "food": 10, "history": 9, "beauty": 9, "emotions": 8, "art": 8},
             "colors": ["#B64342", "#D9636B", "#8E2C2B", "#E9A6A1"]},
)
def wordcloud(
    ax,
    words: dict[str, float] | None = None,
    text: str | None = None,
    colors: list[str] | None = None,
    colormap: str | None = None,
    max_words: int = 200,
    width: int = 1600,
    height: int = 900,
    background: str = "white",
    shape: str = "rectangle",
    prefer_horizontal: float = 0.85,
    font_path: str | None = None,
    relative_scaling: float = 0.5,
    seed: int = 0,
    border: bool = True,
    border_color: str = "#999999",
):
    """Word cloud from word weights (or raw text), colored from a palette; ideal for qualitative concept summaries.

    Rendered at high resolution as an embedded image (text in word clouds is not editable even in vector tools).

    Args:
        words: Word/phrase -> weight (frequency or score). Phrases with spaces are kept whole.
        text: Raw text to count words from (used when words is not given).
        colors: Colors to draw words from (palette names allowed); deterministic per word.
        colormap: Matplotlib colormap name instead of colors.
        max_words: Maximum number of words.
        width: Render width in pixels.
        height: Render height in pixels.
        background: Background color.
        shape: "rectangle", "circle", or "ellipse".
        prefer_horizontal: Fraction of words laid out horizontally.
        font_path: Path to a .ttf/.otf font; defaults to the active style's font (serif under the "serif" preset).
        relative_scaling: 0 = size by rank only, 1 = size strictly by weight.
        seed: Layout seed for reproducibility.
        border: Draw a thin frame around the panel.
        border_color: Frame color.
    """
    if not words and not text:
        raise ValueError("wordcloud needs `words` or `text`")
    if shape not in MASK_SHAPES:
        raise ValueError(f"wordcloud.shape must be one of {MASK_SHAPES}")
    palette = [to_hex(resolve_color(c)) for c in colors] if colors else None

    def color_func(word, *args, **kwargs):
        return palette[sum(map(ord, word)) % len(palette)]

    wc = WordCloud(
        width=width, height=height, background_color=resolve_color(background), max_words=max_words,
        mask=_mask(shape, width, height), prefer_horizontal=prefer_horizontal, random_state=seed,
        font_path=str(resolve_asset(font_path)) if font_path else font_manager.findfont(
            font_manager.FontProperties(family=mpl.rcParams["font.family"])),
        relative_scaling=relative_scaling,
        colormap=colormap if not palette else None, color_func=color_func if palette else None,
        collocations=False, margin=4, scale=1,
    )
    wc = wc.generate_from_frequencies(words) if words else wc.generate(text)
    ax.imshow(wc.to_array(), interpolation="lanczos")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(border)
        spine.set_color(resolve_color(border_color))
        spine.set_linewidth(0.8)


@register_plot(
    "image",
    tags=("media", "photo", "illustration"),
    has_legend=False,
    example={},
)
def image(
    ax,
    path: str | None = None,
    crop: list[int] | None = None,
    border: bool = False,
    border_color: str = "black",
    placeholder: str = "image",
):
    """Embed a PNG/JPG (generated illustration, screenshot, photo, or a figure from another tool) as a panel.

    Args:
        path: Image file; relative paths resolve against the spec's folder.
        crop: [left, top, right, bottom] pixel box to crop to.
        border: Draw a frame around the image.
        border_color: Frame color.
        placeholder: Text shown in a gray box when path is omitted (for layout drafts).
    """
    if path:
        img = Image.open(resolve_asset(path)).convert("RGBA")
        if crop:
            img = img.crop(tuple(crop))
        ax.imshow(np.asarray(img), interpolation="lanczos")
    else:
        ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes, facecolor="#EEEEEE", edgecolor="#BBBBBB",
                               linestyle="--"))
        ax.text(0.5, 0.5, placeholder, transform=ax.transAxes, ha="center", va="center", color="#666666")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(border)
        spine.set_color(resolve_color(border_color))
