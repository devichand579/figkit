"""Shrink-to-fit text: labels whose box is sized in data units but whose font is sized in points."""

from __future__ import annotations

from matplotlib.figure import Figure
from matplotlib.text import Text

FIT_ATTR = "_figkit_fit"


def fit_within(text: Text, width: float, height: float | None, min_size: float = 5.0) -> Text:
    """Mark `text` to be shrunk (never grown) so it fits a width x height box in its axes' data units."""
    setattr(text, FIT_ATTR, (width, height, text.get_fontsize(), min_size))
    return text


def fit_texts(fig: Figure) -> None:
    """Apply pending fits; call after the final layout (finalize_figure does this automatically)."""
    renderer = fig.canvas.get_renderer()
    for ax in fig.axes:
        pending = [t for t in ax.texts if getattr(t, FIT_ATTR, None)]
        if not pending:
            continue
        ax.apply_aspect()
        for text in pending:
            width, height, base_size, min_size = getattr(text, FIT_ATTR)
            text.set_fontsize(base_size)
            (x0, y0), (x1, y1) = ax.transData.transform([(0, 0), (width, height or 0)])
            box_w, box_h = abs(x1 - x0), abs(y1 - y0)
            extent = text.get_window_extent(renderer)
            scale = box_w / extent.width if extent.width else 1.0
            if height:
                scale = min(scale, box_h / extent.height if extent.height else 1.0)
            if scale < 1:
                text.set_fontsize(max(base_size * scale, min_size))
