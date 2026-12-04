"""Saving figures to disk in one or more formats."""

from __future__ import annotations

import logging
import warnings
from pathlib import Path
from typing import Any, Sequence

from matplotlib import pyplot as plt
from matplotlib.figure import Figure

from figkit.fit import fit_texts

SUPPORTED_FORMATS = ("pdf", "svg", "eps", "png", "jpg", "jpeg", "tif", "tiff")

# macOS system fonts (e.g. Helvetica.ttc) make fontTools warn on every PDF subset; the output is fine.
logging.getLogger("fontTools").setLevel(logging.ERROR)


def finalize_figure(
    fig: Figure,
    out_path: str | Path,
    formats: Sequence[str] | None = None,
    dpi: int = 300,
    close: bool = True,
    pad: float = 2,
    tight_bbox: bool = False,
    tight: bool = True,
    **savefig_kwargs: Any,
) -> list[Path]:
    """Lay out and save `fig`. Formats come from `formats`, else from the path's suffix, else png+pdf.

    `tight=False` keeps manual spacing (e.g. GridSpec wspace/hspace) instead of tight_layout.
    """
    out_path = Path(out_path)
    suffix = out_path.suffix.lstrip(".").lower()
    if formats is None:
        formats = [suffix] if suffix in SUPPORTED_FORMATS else ["png", "pdf"]
    stem = out_path.with_suffix("") if suffix in SUPPORTED_FORMATS else out_path

    bad = [f for f in formats if f.lower() not in SUPPORTED_FORMATS]
    if bad:
        raise ValueError(f"Unsupported formats {bad}; choose from {SUPPORTED_FORMATS}")

    if tight:
        with warnings.catch_warnings():
            # 3D axes and inset axes are not tight_layout-compatible; matplotlib warns but still lays out the rest.
            warnings.simplefilter("ignore", UserWarning)
            fig.tight_layout(pad=pad)
    fit_texts(fig)
    if tight_bbox:
        savefig_kwargs.setdefault("bbox_inches", "tight")
    stem.parent.mkdir(parents=True, exist_ok=True)

    saved = []
    for fmt in formats:
        path = stem.with_suffix(f".{fmt.lower()}")
        fig.savefig(path, dpi=dpi, **savefig_kwargs)
        saved.append(path)
    if close:
        plt.close(fig)
    return saved
