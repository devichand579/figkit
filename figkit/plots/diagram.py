"""Architecture / pipeline / schematic diagrams: nodes, groups, edges, embedded plots and images."""

from __future__ import annotations

import matplotlib as mpl
import networkx as nx
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle
from PIL import Image

from figkit.context import resolve_asset
from figkit.fit import fit_within
from figkit.layout import style_axes
from figkit.plots.annotations import LINESTYLES, arrow_props
from figkit.registry import get_plot, register_plot
from figkit.style import is_dark, resolve_color

NODE_KEYS = {"id", "label", "sublabel", "x", "y", "w", "h", "shape", "color", "edge", "linewidth", "linestyle",
             "text_color", "fontsize", "weight", "style", "label_pos", "image", "plot", "plot_pad", "alpha", "radius", "tail"}
GROUP_KEYS = {"id", "label", "nodes", "x", "y", "w", "h", "color", "edge", "linewidth", "linestyle", "pad",
              "label_pos", "fontsize", "weight", "rounded", "alpha", "text_color", "header"}
EDGE_KEYS = {"from", "to", "label", "color", "style", "width", "head", "curve", "route", "from_side", "to_side",
             "label_pos", "label_offset", "fontsize", "label_bg", "shrink"}
SHAPES = ("round", "box", "circle", "ellipse", "text", "pill")


def _check_keys(items: list[dict], allowed: set[str], what: str) -> None:
    for i, item in enumerate(items):
        unknown = set(item) - allowed
        if unknown:
            raise ValueError(f"diagram.{what}[{i}]: unknown keys {sorted(unknown)}; allowed: {sorted(allowed)}")


def _auto_layout(nodes: list[dict], edges: list[dict], direction: str, layer_gap: float, node_gap: float,
                 default_w: float, default_h: float) -> None:
    """Place nodes lacking x/y in layers along the edge direction (left-right or top-bottom)."""
    pending = [n for n in nodes if "x" not in n or "y" not in n]
    if not pending:
        return
    graph = nx.DiGraph()
    graph.add_nodes_from(n["id"] for n in nodes)
    graph.add_edges_from((e["from"], e["to"]) for e in edges if isinstance(e["from"], str) and isinstance(e["to"], str))
    try:
        layers = [sorted(g, key=[n["id"] for n in nodes].index) for g in nx.topological_generations(graph)]
    except nx.NetworkXUnfeasible:
        layers = [[n["id"]] for n in nodes]
    by_id = {n["id"]: n for n in nodes}
    pos = 0.0
    for layer in layers:
        members = [by_id[i] for i in layer]
        along = max((m.get("w", default_w) if direction == "lr" else m.get("h", default_h)) for m in members)
        across_sizes = [(m.get("h", default_h) if direction == "lr" else m.get("w", default_w)) for m in members]
        total = sum(across_sizes) + node_gap * (len(members) - 1)
        cursor = -total / 2
        for m, size in zip(members, across_sizes):
            centre_along, centre_across = pos + along / 2, cursor + size / 2
            if "x" not in m or "y" not in m:
                m["x"], m["y"] = (centre_along, centre_across) if direction == "lr" else (centre_across, centre_along)
            cursor += size + node_gap
        pos += along + layer_gap


def _side_point(node: dict, side: str, offset: float = 0.0) -> tuple[float, float]:
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    return {
        "left": (x - w / 2, y + offset * h / 2),
        "right": (x + w / 2, y + offset * h / 2),
        "top": (x + offset * w / 2, y - h / 2),
        "bottom": (x + offset * w / 2, y + h / 2),
        "center": (x, y),
    }[side]


def _auto_sides(a: dict, b: dict) -> tuple[str, str]:
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    if abs(dx) / max(a["w"] + b["w"], 1e-9) >= abs(dy) / max(a["h"] + b["h"], 1e-9):
        return ("right", "left") if dx >= 0 else ("left", "right")
    return ("bottom", "top") if dy >= 0 else ("top", "bottom")


def _draw_node(ax, node: dict, fontsize: float | None) -> None:
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    shape = node.get("shape", "round")
    if shape not in SHAPES:
        raise ValueError(f"diagram node {node['id']!r}: shape must be one of {SHAPES}")
    face = resolve_color(node.get("color", "#DDEBF7" if shape != "text" else "none"))
    edge = resolve_color(node.get("edge", "black" if shape != "text" else "none"))
    common = dict(facecolor=face, edgecolor=edge or "none", linewidth=node.get("linewidth", 1.2),
                  linestyle=LINESTYLES.get(node.get("linestyle", "solid"), "-"), alpha=node.get("alpha", 1.0), zorder=2)
    if shape in ("round", "box", "pill"):
        radius = node.get("radius", min(w, h) * (0.5 if shape == "pill" else 0.18))
        style = f"round,pad=0,rounding_size={radius}" if shape != "box" else "square,pad=0"
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=style, **common))
    elif shape in ("circle", "ellipse"):
        ax.add_patch(Ellipse((x, y), w, h, **common))
    if node.get("tail") and shape != "text":
        _draw_tail(ax, node, common)

    if node.get("image"):
        img = np.asarray(Image.open(resolve_asset(node["image"])).convert("RGBA"))
        ih, iw = img.shape[:2]
        pad = node.get("plot_pad", 0.06) * min(w, h)
        bw, bh = w - 2 * pad, h - 2 * pad
        scale = min(bw / iw, bh / ih)
        dw, dh = iw * scale, ih * scale
        ax.imshow(img, extent=(x - dw / 2, x + dw / 2, y + dh / 2, y - dh / 2), zorder=3, aspect="auto",
                  interpolation="lanczos")

    if node.get("plot"):
        spec = dict(node["plot"])
        pad = node.get("plot_pad", 0.08) * min(w, h)
        label_room = 0.3 * h if node.get("label") and node.get("label_pos", "center") in ("top", "bottom") else 0
        top = y - h / 2 + pad + (label_room if node.get("label_pos") == "top" else 0)
        bottom = y + h / 2 - pad - (label_room if node.get("label_pos") == "bottom" else 0)
        (xa, xb), (ya, yb) = ax.get_xlim(), ax.get_ylim()  # y is inverted: ya is the bottom edge
        inset = ax.inset_axes([(x - w / 2 + pad - xa) / (xb - xa), (ya - bottom) / (ya - yb),
                               (w - 2 * pad) / (xb - xa), (bottom - top) / (ya - yb)], zorder=3)
        inset.patch.set_alpha(0)
        get_plot(spec["type"])(inset, **spec.get("params", {}))
        axes_kw = {"hide_xticks": True, "hide_yticks": True, **spec.get("axes", {})}
        style_axes(inset, **axes_kw)
        if spec.get("spines", "bottom") == "none":
            for s in inset.spines.values():
                s.set_visible(False)
        elif spec.get("spines", "bottom") == "bottom":
            inset.spines["left"].set_visible(False)
            inset.spines["bottom"].set_linewidth(1)

    label = node.get("label")
    if label:
        pos = node.get("label_pos", "center")
        ly = {"center": y, "top": y - h / 2 + 0.08 * h, "bottom": y + h / 2 - 0.08 * h,
              "above": y - h / 2 - 0.08, "below": y + h / 2 + 0.08}[pos]
        va = {"center": "center", "top": "top", "bottom": "bottom", "above": "bottom", "below": "top"}[pos]
        text_color = node.get("text_color") or ("white" if face not in (None, "none") and is_dark(face) else "black")
        has_sub = bool(node.get("sublabel")) and pos == "center"
        t = ax.text(x, ly - (0.14 * h if has_sub else 0), label, ha="center", va=va,
                    fontsize=node.get("fontsize", fontsize), color=resolve_color(text_color),
                    fontweight=node.get("weight"), fontstyle=node.get("style"), zorder=4, linespacing=1.15)
        busy = node.get("plot") or node.get("image")
        room_h = None if pos in ("above", "below") else (0.28 * h if busy or has_sub else 0.84 * h)
        fit_within(t, (w * 1.6 if pos in ("above", "below") else w * 0.9), room_h)
        if has_sub:
            s = ax.text(x, y + 0.24 * h, node["sublabel"], ha="center", va="center", color=resolve_color(text_color),
                        fontsize=(node.get("fontsize", fontsize) or mpl.rcParams["font.size"]) * 0.72, zorder=4)
            fit_within(s, w * 0.9, 0.3 * h)


def _draw_tail(ax, node: dict, common: dict) -> None:
    """Speech-bubble tail from the node's nearest side to the `tail` point."""
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    tx, ty = node["tail"]
    side = _auto_sides(node, {"x": tx, "y": ty, "w": 0, "h": 0})[0]
    half = min(w, h) * 0.3
    bx, by = _side_point(node, side)
    if side in ("top", "bottom"):
        bx = min(max(tx, x - w / 2 + 2 * half), x + w / 2 - 2 * half)
        base, inset = [(bx - half, by), (bx + half, by)], (0, 0.02 if side == "bottom" else -0.02)
    else:
        by = min(max(ty, y - h / 2 + 2 * half), y + h / 2 - 2 * half)
        base, inset = [(bx, by - half), (bx, by + half)], (0.02 if side == "left" else -0.02, 0)
    ax.add_patch(Polygon([base[0], (tx, ty), base[1]], closed=True, **{**common, "zorder": 1.9}))
    cover = [(px - inset[0], py - inset[1]) for px, py in base]
    ax.add_patch(Polygon([cover[0], (tx, ty), cover[1]], closed=True, facecolor=common["facecolor"],
                         edgecolor="none", alpha=common["alpha"], zorder=2.1))


def _group_bounds(group: dict, by_id: dict[str, dict]) -> tuple[float, float, float, float]:
    if "nodes" in group:
        members = [by_id[i] for i in group["nodes"]]
        pad = group.get("pad", 0.3)
        x0 = min(m["x"] - m["w"] / 2 for m in members) - pad
        x1 = max(m["x"] + m["w"] / 2 for m in members) + pad
        y0 = min(m["y"] - m["h"] / 2 for m in members) - pad
        y1 = max(m["y"] + m["h"] / 2 for m in members) + pad
        extra = group.get("fontsize", 12) / 28 if group.get("label") and group.get("label_pos", "top-left") in ("top-left", "top") else 0
        return x0, y0 - extra, x1 - x0, y1 - y0 + extra
    return group["x"], group["y"], group["w"], group["h"]


def _draw_group(ax, group: dict, by_id: dict[str, dict], fontsize: float | None) -> None:
    x, y, w, h = _group_bounds(group, by_id)
    face = resolve_color(group.get("color", "#EEF3FA"))
    rounded = group.get("rounded", True)
    box = ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={min(w, h) * 0.06}" if rounded else "square,pad=0",
        facecolor=face, edgecolor=resolve_color(group.get("edge", "black")) or "none", alpha=group.get("alpha", 1.0),
        linewidth=group.get("linewidth", 1.2), linestyle=LINESTYLES.get(group.get("linestyle", "solid"), "-"), zorder=1,
    ))
    header = group.get("header")
    if header:
        header = {"color": header} if isinstance(header, str) else header
        band_h = header.get("height", 0.8)
        band = ax.add_patch(Rectangle((x, y), w, band_h, facecolor=resolve_color(header.get("color", "#DDDDDD")),
                                      edgecolor="none", zorder=1.05))
        band.set_clip_path(box)
        ax.add_line(Line2D([x, x + w], [y + band_h, y + band_h], color=box.get_edgecolor(),
                           linewidth=group.get("linewidth", 1.2) * 0.6, zorder=1.06))
    if group.get("label"):
        pos = group.get("label_pos", "top-left")
        fs = group.get("fontsize", fontsize)
        if header and pos in ("top-left", "top"):
            ty = y + header.get("height", 0.8) / 2
            t = ax.text(x + w / 2 if pos == "top" else x + 0.25, ty, group["label"], ha="center" if pos == "top" else "left",
                        va="center", fontsize=fs, fontweight=group.get("weight", "bold"),
                        color=resolve_color(group.get("text_color", "black")), zorder=4)
            fit_within(t, w * 0.95, header.get("height", 0.8) * 0.9)
            return
        tx, ty, ha, va = {
            "top-left": (x + 0.15, y + 0.08, "left", "top"),
            "top": (x + w / 2, y + 0.08, "center", "top"),
            "above": (x + w / 2, y - 0.05, "center", "bottom"),
            "bottom": (x + w / 2, y + h - 0.08, "center", "bottom"),
            "below": (x + w / 2, y + h + 0.05, "center", "top"),
        }[pos]
        t = ax.text(tx, ty, group["label"], ha=ha, va=va, fontsize=fs, fontweight=group.get("weight", "bold"),
                    color=resolve_color(group.get("text_color", "black")), zorder=4)
        fit_within(t, w * 0.95, None)


def _draw_edge(ax, edge: dict, by_id: dict[str, dict], fontsize: float | None) -> None:
    src, dst = edge["from"], edge["to"]
    a = by_id.get(src) if isinstance(src, str) else None
    b = by_id.get(dst) if isinstance(dst, str) else None
    if isinstance(src, str) and a is None:
        raise ValueError(f"diagram edge from unknown node {src!r}")
    if isinstance(dst, str) and b is None:
        raise ValueError(f"diagram edge to unknown node {dst!r}")
    pa = {"x": src[0], "y": src[1], "w": 0, "h": 0} if a is None else a
    pb = {"x": dst[0], "y": dst[1], "w": 0, "h": 0} if b is None else b
    auto_a, auto_b = _auto_sides(pa, pb)
    p1 = _side_point(pa, edge.get("from_side", auto_a)) if a is not None else (src[0], src[1])
    p2 = _side_point(pb, edge.get("to_side", auto_b)) if b is not None else (dst[0], dst[1])
    color = resolve_color(edge.get("color", "black"))
    style = edge.get("style", "solid")
    width = edge.get("width", 1.4)
    route = edge.get("route", "straight")
    head = edge.get("head", "-|>")

    if route == "elbow":
        h_from = edge.get("from_side", auto_a) in ("left", "right") if a is not None else True
        h_to = edge.get("to_side", auto_b) in ("left", "right") if b is not None else True
        if h_from and h_to:
            mx = (p1[0] + p2[0]) / 2
            pts = [p1, (mx, p1[1]), (mx, p2[1]), p2]
        elif not h_from and not h_to:
            my = (p1[1] + p2[1]) / 2
            pts = [p1, (p1[0], my), (p2[0], my), p2]
        elif h_from:
            pts = [p1, (p2[0], p1[1]), p2]
        else:
            pts = [p1, (p1[0], p2[1]), p2]
        xs, ys = zip(*pts[:-1])
        ax.add_line(Line2D(xs, ys, color=color, linewidth=width, linestyle=LINESTYLES.get(style, style), zorder=2.5))
        ax.annotate("", xy=pts[-1], xytext=pts[-2], arrowprops=arrow_props(color=color, width=width, style=style,
                    head=head, shrink=edge.get("shrink", 0)), annotation_clip=False, zorder=2.5)
        mid = pts[1] if len(pts) == 3 else ((pts[1][0] + pts[2][0]) / 2, (pts[1][1] + pts[2][1]) / 2)
    else:
        ax.annotate("", xy=p2, xytext=p1, arrowprops=arrow_props(color=color, width=width, style=style, head=head,
                    curve=edge.get("curve", 0.0), shrink=edge.get("shrink", 1.0)), annotation_clip=False, zorder=2.5)
        t = edge.get("label_pos", 0.5)
        mid = (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))

    if edge.get("label"):
        dx, dy = edge.get("label_offset", [0, -0.18])
        bbox = dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none") if edge.get("label_bg", False) else None
        ax.text(mid[0] + dx, mid[1] + dy, edge["label"], ha="center", va="center", fontsize=edge.get("fontsize", fontsize),
                color=color, bbox=bbox, zorder=4)


@register_plot(
    "diagram",
    tags=("architecture", "schematic", "flowchart", "pipeline"),
    has_legend=False,
    example={
        "nodes": [
            {"id": "ctx", "label": "Context", "sublabel": "\"The dog caught the\"", "color": "#F2C9A9",
             "x": 1.5, "y": 1.0, "w": 2.6, "h": 1.1},
            {"id": "model", "label": "Energy-Based\nTransformer", "color": "#A8D5A2", "x": 5.0, "y": 1.0, "w": 2.4, "h": 1.1},
            {"id": "energy", "label": "Energy", "color": "#E8E59A", "x": 8.0, "y": 1.0, "w": 1.6, "h": 0.8},
            {"id": "pred", "label": "Prediction", "color": "#B9D3EE", "x": 5.0, "y": 3.0, "w": 2.4, "h": 1.4,
             "label_pos": "top",
             "plot": {"type": "line", "params": {"x": [0, 1, 2, 3, 4, 5, 6], "y": [[0.1, 0.2, 0.9, 0.3, 0.2, 0.1, 0.1]],
                                                  "colors": ["blue_main"], "linewidth": 1.5}}},
        ],
        "edges": [{"from": "ctx", "to": "model"}, {"from": "model", "to": "energy"},
                  {"from": "pred", "to": "model", "label": "gradient step", "label_offset": [0.9, 0]},
                  {"from": "energy", "to": "pred", "route": "elbow", "from_side": "bottom", "to_side": "right",
                   "style": "dashed"}],
        "groups": [{"label": "Thinking loop", "nodes": ["model", "pred", "energy"], "linestyle": "dashed",
                    "color": "none", "label_pos": "below"}],
    },
)
def diagram(
    ax,
    nodes: list[dict],
    edges: list[dict] | None = None,
    groups: list[dict] | None = None,
    layout: str = "lr",
    layer_gap: float = 1.0,
    node_gap: float = 0.6,
    node_size: list[float] | None = None,
    margin: float = 0.3,
    fontsize: float | None = None,
    bounds: list[float] | None = None,
):
    """Box-and-arrow diagram for model architectures, pipelines, and schematics; nodes can embed plots or images.

    Coordinates are free units with the origin at top-left and y growing downward (like slides);
    the canvas fits its contents and keeps a 1:1 aspect. Nodes without x/y are auto-placed in
    layers following the edges. Overlay extra text/arrows with an `annotations` layer in data coords.

    Node: {id, label, sublabel, x, y (center), w, h, shape: round|box|pill|circle|ellipse|text, color, edge,
           linestyle, linewidth, text_color, fontsize, weight, style, label_pos: center|top|bottom|above|below,
           image: path, plot: {type, params, axes, spines: bottom|none|all}, plot_pad, alpha, radius,
           tail: [x, y] (speech-bubble tail pointing at that point)}
    Group: {label, nodes: [ids] (or x, y, w, h as top-left + size), color, edge, linestyle, pad,
            label_pos: top-left|top|above|bottom|below, fontsize, weight, rounded, alpha, text_color,
            header: color or {color, height} (filled title band; the label sits in it)}
    Edge: {from, to (node id or [x, y]), label, color, style: solid|dashed|dotted, width,
           head: "-|>"|"->"|"-"|"<|-|>", curve (arc bend), route: straight|elbow,
           from_side/to_side: left|right|top|bottom|center, label_pos (0-1), label_offset [dx, dy], label_bg}

    Args:
        nodes: Boxes/shapes to draw (see Node above). Each needs a unique id.
        edges: Arrows between nodes or points (see Edge above).
        groups: Background containers drawn behind nodes (see Group above).
        layout: Auto-placement direction for nodes without x/y: "lr" (left to right) or "tb" (top to bottom).
        layer_gap: Gap between auto-placed layers.
        node_gap: Gap between auto-placed nodes in the same layer.
        node_size: Default [w, h] for nodes that don't set them.
        margin: Empty border around the content.
        fontsize: Default label font size.
        bounds: Explicit canvas [x0, y0, x1, y1] instead of fitting the content.
    """
    edges = edges or []
    groups = groups or []
    _check_keys(nodes, NODE_KEYS, "nodes")
    _check_keys(edges, EDGE_KEYS, "edges")
    _check_keys(groups, GROUP_KEYS, "groups")
    if layout not in ("lr", "tb"):
        raise ValueError('diagram.layout must be "lr" or "tb"')
    default_w, default_h = node_size or (2.2, 0.9)
    nodes = [dict(n) for n in nodes]
    ids = [n.get("id") for n in nodes]
    if None in ids or len(set(ids)) != len(ids):
        raise ValueError("diagram: every node needs a unique `id`")
    for n in nodes:
        n.setdefault("w", default_w)
        n.setdefault("h", default_h)
    _auto_layout(nodes, edges, layout, layer_gap, node_gap, default_w, default_h)
    by_id = {n["id"]: n for n in nodes}

    if bounds is not None:
        x0, y0, x1, y1 = bounds
    else:
        boxes = [(n["x"] - n["w"] / 2, n["y"] - n["h"] / 2, n["x"] + n["w"] / 2, n["y"] + n["h"] / 2) for n in nodes]
        for g in groups:
            gx, gy, gw, gh = _group_bounds(g, by_id)
            boxes.append((gx, gy - (0.4 if g.get("label_pos") == "above" else 0), gx + gw,
                          gy + gh + (0.4 if g.get("label_pos") == "below" else 0)))
        for e in edges:
            for end in (e["from"], e["to"]):
                if not isinstance(end, str):
                    boxes.append((end[0], end[1], end[0], end[1]))
        arr = np.array(boxes)
        x0, y0 = arr[:, 0].min() - margin, arr[:, 1].min() - margin
        x1, y1 = arr[:, 2].max() + margin, arr[:, 3].max() + margin
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.set_axis_off()

    for g in groups:
        _draw_group(ax, g, by_id, fontsize)
    for e in edges:
        _draw_edge(ax, e, by_id, fontsize)
    for n in nodes:
        _draw_node(ax, n, fontsize)
