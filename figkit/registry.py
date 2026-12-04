"""Plot-type registry: the plug-in point for new figure kinds.

A plot type is a function `fn(ax, **params)` that draws onto one Axes, decorated with
`@register_plot`. Its parameter schema (names, types, defaults, required-ness, help) is
derived from the signature and the Google-style `Args:` section of its docstring, so the
same function serves Python callers, YAML/JSON specs, and agents introspecting the CLI.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import os
import re
import sys
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, Callable

PLUGIN_ENTRY_POINT_GROUP = "figkit.plots"
PLUGIN_ENV_VAR = "FIGKIT_PLUGINS"


@dataclass(frozen=True)
class ParamInfo:
    name: str
    type: str
    required: bool
    default: Any
    help: str

    def to_dict(self) -> dict[str, Any]:
        out = {"name": self.name, "type": self.type, "required": self.required, "help": self.help}
        if not self.required:
            out["default"] = self.default
        return out


@dataclass(frozen=True)
class PlotType:
    name: str
    fn: Callable[..., Any]
    summary: str
    description: str
    params: tuple[ParamInfo, ...]
    projection: str | None = None
    tags: tuple[str, ...] = ()
    example: dict[str, Any] = field(default_factory=dict)
    has_legend: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "summary": self.summary,
            "description": self.description,
            "projection": self.projection,
            "has_legend": self.has_legend,
            "tags": list(self.tags),
            "params": [p.to_dict() for p in self.params],
            "example": self.example,
        }

    def validate(self, params: dict[str, Any]) -> None:
        known = {p.name for p in self.params}
        unknown = sorted(set(params) - known)
        missing = sorted(p.name for p in self.params if p.required and p.name not in params)
        errors = []
        if unknown:
            errors.append(f"unknown params {unknown}")
        if missing:
            errors.append(f"missing required params {missing}")
        if errors:
            raise ValueError(f"{self.name}: " + "; ".join(errors) + f". Accepted: {sorted(known)}")

    def __call__(self, ax: Any, **params: Any) -> Any:
        self.validate(params)
        return self.fn(ax, **params)


_REGISTRY: dict[str, PlotType] = {}


def _parse_docstring(doc: str) -> tuple[str, str, dict[str, str]]:
    doc = inspect.cleandoc(doc or "")
    head, _, args_block = doc.partition("\nArgs:\n")
    summary, _, body = head.partition("\n")
    param_help: dict[str, str] = {}
    current = None
    for line in args_block.splitlines():
        if line and not line[0].isspace():
            break
        match = re.match(r"\s{2,4}(\w+)(?:\s*\([^)]*\))?:\s*(.*)", line)
        if match:
            current = match.group(1)
            param_help[current] = match.group(2).strip()
        elif current and line.strip():
            param_help[current] += " " + line.strip()
    return summary.strip(), body.strip(), param_help


def _build_params(fn: Callable[..., Any], param_help: dict[str, str]) -> tuple[ParamInfo, ...]:
    sig = inspect.signature(fn)
    out = []
    for i, (name, p) in enumerate(sig.parameters.items()):
        if i == 0 or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        annotation = p.annotation if p.annotation is not inspect.Parameter.empty else "Any"
        out.append(
            ParamInfo(
                name=name,
                type=annotation if isinstance(annotation, str) else getattr(annotation, "__name__", str(annotation)),
                required=p.default is inspect.Parameter.empty,
                default=None if p.default is inspect.Parameter.empty else p.default,
                help=param_help.get(name, ""),
            )
        )
    return tuple(out)


def register_plot(
    name: str,
    *,
    projection: str | None = None,
    tags: tuple[str, ...] = (),
    example: dict[str, Any] | None = None,
    has_legend: bool = True,
    overwrite: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register `fn(ax, **params)` as plot type `name`.

    `projection` (e.g. "polar") is applied when axes are created; `example` holds params that
    render on their own (used by `figkit example` and tests); `has_legend` says whether the
    plot emits legend entries.
    """

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        if name in _REGISTRY and not overwrite and _REGISTRY[name].fn is not fn:
            raise ValueError(f"Plot type {name!r} is already registered; pass overwrite=True to replace it")
        summary, description, param_help = _parse_docstring(fn.__doc__ or "")
        _REGISTRY[name] = PlotType(
            name=name,
            fn=fn,
            summary=summary,
            description=description,
            params=_build_params(fn, param_help),
            projection=projection,
            tags=tuple(tags),
            example=example or {},
            has_legend=has_legend,
        )
        return fn

    return decorator


def get_plot(name: str) -> PlotType:
    load_plugins()
    if name not in _REGISTRY:
        raise KeyError(f"Unknown plot type {name!r}. Available: {sorted(_REGISTRY)}")
    return _REGISTRY[name]


def list_plots() -> list[PlotType]:
    load_plugins()
    return [_REGISTRY[k] for k in sorted(_REGISTRY)]


def load_plugin(target: str | Path) -> None:
    """Import a plugin by module name (`pkg.mod`) or by path to a `.py` file."""
    target = str(target)
    if target.endswith(".py") or os.sep in target:
        path = Path(target).resolve()
        module_name = f"figkit_plugin_{path.stem}_{abs(hash(path))}"
        if module_name in sys.modules:
            return
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load plugin file {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    else:
        importlib.import_module(target)


_plugins_loaded = False


def load_plugins() -> None:
    """Load built-ins, installed `figkit.plots` entry points, and paths/modules in $FIGKIT_PLUGINS."""
    global _plugins_loaded
    if _plugins_loaded:
        return
    _plugins_loaded = True
    importlib.import_module("figkit.plots")
    for ep in entry_points(group=PLUGIN_ENTRY_POINT_GROUP):
        ep.load()
    for target in filter(None, os.environ.get(PLUGIN_ENV_VAR, "").split(os.pathsep)):
        load_plugin(target)
