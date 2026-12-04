"""Free-form annotation layer: text, arrows, callout boxes, rectangles, fan arrows."""

from __future__ import annotations

import textwrap
from typing import Any

from matplotlib.offsetbox import AnnotationBbox, HPacker, TextArea, VPacker
from matplotlib.patches import FancyBboxPatch

from figkit.registry import register_plot
from figkit.style import is_dark, resolve_color

MARKS = {"check": ("\u2713", "#2E8B57"), "cross": ("\u2717", "#B64342")}
LINESTYLES = {"solid": "-", "dashed": "--", "dotted": ":", "dashdot": "-."}
ITEM_KINDS = ("text", "arrow", "callout", "rect", "fan")


def _transform(ax, coords: str):
    if coords == "data":
        return ax.transData
    if coords == "axes":
        return ax.transAxes
    if coords == "figure":
        return ax.figure.transFigure
    raise ValueError(f'coords must be "data", "axes", or "figure", got {coords!r}')


def arrow_props(*, color: str = "black", width: float = 1.3, style: str = "solid", head: str = "-|>",
                curve: float = 0.0, shrink: float = 2.0) -> dict[str, Any]:
    return dict(arrowstyle=head, color=resolve_color(color), linewidth=width, mutation_scale=14,
                linestyle=LINESTYLES.get(style, style), connectionstyle=f"arc3,rad={curve}",
                shrinkA=shrink, shrinkB=shrink)


def _text(ax, item: dict[str, Any]) -> None:
    tr = _transform(ax, item.get("coords", "data"))
    bbox = None
    if item.get("box"):
        face = resolve_color(item.get("box_color", "white"))
        bbox = dict(boxstyle=f"round,pad={item.get('box_pad', 0.3)}", facecolor=face,
                    edgecolor=resolve_color(item.get("box_edge", "none")), linewidth=1)
    text = item["text"]
    if item.get("wrap"):
        text = "\n".join(textwrap.wrap(text, int(item["wrap"])))
    ax.text(item["x"], item["y"], text, transform=tr, ha=item.get("ha", "center"), va=item.get("va", "center"),
            fontsize=item.get("fontsize"), color=resolve_color(item.get("color", "black")),
            fontweight=item.get("weight"), fontstyle=item.get("style"), rotation=item.get("rotation", 0),
            bbox=bbox, zorder=item.get("zorder", 6), clip_on=False)


def _callout(ax, item: dict[str, Any]) -> None:
    """Titled box placed in axes coords with an arrow to a target (data coords by default)."""
    tr = _transform(ax, item.get("coords", "axes"))
    face = resolve_color(item.get("color", "#FBE3E1"))
    edge = resolve_color(item.get("edge", "black"))
    fontsize = item.get("fontsize", 10)
    txt_color = "white" if is_dark(face) else "black"
    rows = []
    title_row = []
    if item.get("title"):
        title_row.append(TextArea(item["title"], textprops=dict(fontsize=fontsize * 1.1, fontweight="bold", color=txt_color)))
    if item.get("mark"):
        glyph, mark_color = MARKS.get(item["mark"], (item["mark"], "black"))
        # DejaVu Sans ships with matplotlib and has the check/cross glyphs most paper fonts lack.
        title_row.append(TextArea(glyph, textprops=dict(fontsize=fontsize * 1.6, color=mark_color,
                                                        fontfamily="DejaVu Sans")))
    if title_row:
        rows.append(HPacker(children=title_row, sep=12, align="center", pad=0))
    if item.get("text"):
        body = "\n".join(textwrap.wrap(item["text"], int(item.get("wrap", 32))))
        rows.append(TextArea(body, textprops=dict(fontsize=fontsize, color=txt_color, linespacing=1.3)))
    box = VPacker(children=rows, sep=4, align="left", pad=0)

    targets = item.get("target")
    if targets and not isinstance(targets[0], (list, tuple)):
        targets = [targets]
    target_tr = _transform(ax, item.get("target_coords", "data"))
    ab = AnnotationBbox(
        box, xy=targets[0] if targets else (item["x"], item["y"]), xycoords=target_tr if targets else tr,
        xybox=(item["x"], item["y"]), boxcoords=tr, box_alignment=(0, 1), frameon=True, pad=0.5,
        bboxprops=dict(facecolor=face, edgecolor=edge, linewidth=1.2,
                       boxstyle="round,pad=0.4" if item.get("rounded", False) else "square,pad=0.4"),
        arrowprops=dict(arrowstyle=item.get("head", "-"), color=edge, linewidth=1.2, shrinkA=0, shrinkB=2,
                        relpos=(0.5, 0)) if targets else None,
        annotation_clip=False, zorder=7,
    )
    ax.add_artist(ab)
    for target in (targets or [])[1:]:
        ax.annotate("", xy=target, xycoords=target_tr, xytext=(0.5, 0), textcoords=ab,
                    arrowprops=dict(arrowstyle=item.get("head", "-"), color=edge, linewidth=1.2, shrinkA=0, shrinkB=2),
                    annotation_clip=False, zorder=6)


def _rect(ax, item: dict[str, Any]) -> None:
    tr = _transform(ax, item.get("coords", "data"))
    rounded = item.get("rounded", True)
    ax.add_patch(FancyBboxPatch(
        (item["x"], item["y"]), item["w"], item["h"], transform=tr, clip_on=False,
        boxstyle=f"round,pad=0,rounding_size={item.get('radius', 0.15)}" if rounded else "square,pad=0",
        facecolor=resolve_color(item.get("color", "none")), alpha=item.get("alpha", 1.0),
        edgecolor=resolve_color(item.get("edge", "black")), linewidth=item.get("linewidth", 1.2),
        linestyle=LINESTYLES.get(item.get("linestyle", "solid"), "-"), zorder=item.get("zorder", 0),
    ))


@register_plot(
    "annotations",
    tags=("annotation", "layer"),
    has_legend=False,
    example={"items": [
        {"kind": "rect", "x": 0.05, "y": 0.1, "w": 0.4, "h": 0.8, "coords": "axes", "color": "#DDEBF7"},
        {"kind": "text", "x": 0.25, "y": 0.5, "text": "Encoder", "coords": "axes", "weight": "bold"},
        {"kind": "arrow", "from": [0.45, 0.5], "to": [0.6, 0.5], "coords": "axes"},
        {"kind": "callout", "x": 0.62, "y": 0.8, "title": "Note", "text": "Callouts wrap text and point at a target.",
         "target": [0.25, 0.3], "target_coords": "axes", "mark": "check", "color": "#DFF3E4"},
        {"kind": "fan", "text": "Supervision", "x": 0.25, "y": 0.05, "coords": "axes",
         "targets": [[0.1, 0.3], [0.25, 0.3], [0.4, 0.3]]},
    ]},
)
def annotations(ax, items: list[dict], hide_axes: bool = False):
    """Free-form annotation layer: put it in a panel's `layers` to mark up any plot, or use it alone.

    Item kinds (all accept `coords`: "data" | "axes" | "figure"; colors accept palette names):
      text:    {x, y, text, fontsize, color, weight, style, ha, va, rotation, wrap, box, box_color, box_edge}
      arrow:   {from: [x, y], to: [x, y], color, width, style: solid|dashed|dotted, head: "-|>"|"->"|"-"|"<|-|>",
                curve (arc bend, e.g. 0.3), text (label at the start point)}
      callout: {x, y (top-left, axes coords by default), title, text, wrap, color, edge, mark: check|cross,
                target: [x, y] or list of points, target_coords, head}
      rect:    {x, y, w, h, color, alpha, edge, linewidth, linestyle, rounded, radius, zorder}
      fan:     {text, x, y, targets: [[x, y], ...], target_coords, color, fontsize, arrows_from: top|bottom}
               one label, many arrows (e.g. "Supervision" pointing at every denoising step)

    Args:
        items: List of annotation items, each a mapping with a `kind` (see above).
        hide_axes: Turn the axes off (for pure annotation/diagram panels).
    """
    for i, item in enumerate(items):
        kind = item.get("kind")
        if kind not in ITEM_KINDS:
            raise ValueError(f"annotations.items[{i}]: kind must be one of {ITEM_KINDS}, got {kind!r}")
        if kind == "text":
            _text(ax, item)
        elif kind == "callout":
            _callout(ax, item)
        elif kind == "rect":
            _rect(ax, item)
        elif kind == "arrow":
            tr = _transform(ax, item.get("coords", "data"))
            ax.annotate("", xy=item["to"], xycoords=tr, xytext=item["from"], textcoords=tr, annotation_clip=False,
                        zorder=5, arrowprops=arrow_props(color=item.get("color", "black"), width=item.get("width", 1.3),
                                                         style=item.get("style", "solid"), head=item.get("head", "-|>"),
                                                         curve=item.get("curve", 0.0)))
            if item.get("text"):
                _text(ax, {"x": item["from"][0], "y": item["from"][1], "text": item["text"],
                           "coords": item.get("coords", "data"), "ha": item.get("ha", "right"),
                           "fontsize": item.get("fontsize"), "color": item.get("color", "black")})
        elif kind == "fan":
            tr = _transform(ax, item.get("coords", "data"))
            target_tr = _transform(ax, item.get("target_coords", item.get("coords", "data")))
            label = ax.text(item["x"], item["y"], item["text"], transform=tr, ha="center", va="center",
                            fontsize=item.get("fontsize"), color=resolve_color(item.get("color", "black")),
                            zorder=6, clip_on=False)
            anchor = (0.5, 1) if item.get("arrows_from", "top") == "top" else (0.5, 0)
            for target in item["targets"]:
                ax.annotate("", xy=target, xycoords=target_tr, xytext=anchor, textcoords=label,
                            arrowprops=arrow_props(color=item.get("color", "black"), width=item.get("width", 1.2),
                                                   head=item.get("head", "-|>"), shrink=1),
                            annotation_clip=False, zorder=5)
    if hide_axes:
        ax.set_axis_off()
