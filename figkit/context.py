"""Render-time context shared with plot types (e.g. where relative asset paths resolve)."""

from __future__ import annotations

import contextlib
from contextvars import ContextVar
from pathlib import Path
from typing import Iterator

_asset_dir: ContextVar[Path] = ContextVar("figkit_asset_dir", default=Path("."))


@contextlib.contextmanager
def asset_dir(path: str | Path) -> Iterator[None]:
    token = _asset_dir.set(Path(path))
    try:
        yield
    finally:
        _asset_dir.reset(token)


def resolve_asset(path: str | Path) -> Path:
    """Resolve a user-supplied file path (image, font) against the active spec's folder."""
    p = Path(path).expanduser()
    return p if p.is_absolute() else _asset_dir.get() / p
