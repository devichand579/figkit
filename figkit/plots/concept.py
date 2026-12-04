"""Conceptual/schematic curves and 3D landscapes for method illustrations."""

from __future__ import annotations

import numpy as np
from matplotlib import cm, colormaps
from matplotlib.colors import LightSource, Normalize

from figkit.plots.annotations import arrow_props
from figkit.registry import register_plot
from figkit.style import resolve_color

CURVE_KINDS = ("noisy", "well", "double_well", "sigmoid", "custom")
SURFACE_PRESETS = ("well", "double_well", "bowl", "saddle", "ripple", "funnel")


def _curve(kind: str, n: int, seed: int, roughness: float, points: list[list[float]] | None):
    t = np.linspace(0, 1, n)
    if kind == "noisy":
        rng = np.random.default_rng(seed)
        steps = rng.normal(0, 1, n)
        walk = np.cumsum(steps)
        walk -= np.linspace(walk[0], walk[-1], n)  # pin both ends to the trend line
        jitter = np.convolve(rng.normal(0, 1, n), np.ones(3) / 3, mode="same")
        y = 0.5 + roughness * (0.06 * walk + 0.25 * jitter) + 0.1 * np.sin(6 * np.pi * t)
        return t, y
    if kind == "well":
        return t, 0.1 + 3.2 * (t - 0.6) ** 2
    if kind == "double_well":
        s = 2 * t - 1
        return t, 0.35 + 1.4 * (s**4 - 0.8 * s**2) + 0.12 * s
    if kind == "sigmoid":
        return t, 1 / (1 + np.exp(-12 * (t - 0.5)))
    if kind == "custom":
        if not points:
            raise ValueError('concept_curve kind="custom" needs `points`')
        p = np.asarray(points, dtype=float)
        return p[:, 0], p[:, 1]
    raise ValueError(f"concept_curve.kind must be one of {CURVE_KINDS}")


@register_plot(
    "concept_curve",
    tags=("schematic", "concept", "illustration"),
    has_legend=False,
    example={"kind": "well", "marks": [{"t": 0.05, "label": "$\\hat{y}_0$\nInitial", "side": "right"},
                                         {"t": 0.6, "label": "$y$\nTarget", "side": "below", "dot": True}],
             "fan": {"label": "Supervision", "at": [0.85, 0.12], "targets": [0.6], "arrows_from": "left"}},
)
def concept_curve(
    ax,
    kind: str = "noisy",
    color: str = "#D9636B",
    linewidth: float = 2.2,
    n: int = 300,
    seed: int = 0,
    roughness: float = 1.0,
    points: list[list[float]] | None = None,
    marks: list[dict] | None = None,
    fan: dict | None = None,
    hide_axes: bool = True,
    fontsize: float | None = None,
    headroom: float = 0.0,
    footroom: float | None = None,
):
    """Schematic curve (noisy trajectory, energy well, double well, sigmoid, or custom points) with labelled marks.

    Coordinates are normalized: x in [0, 1] along the curve, so marks and arrow targets are given as a
    fraction `t` along x and land exactly on the curve whatever its shape.

    Args:
        kind: "noisy" (jagged denoising path), "well", "double_well", "sigmoid", or "custom".
        color: Curve color.
        linewidth: Curve width.
        n: Number of samples along the curve.
        seed: Random seed for "noisy".
        roughness: Jaggedness multiplier for "noisy".
        points: [[x, y], ...] for kind="custom".
        marks: [{t, label, side: above|below|left|right, dot, color, offset}] labels attached to curve points.
        fan: {label, at: [x, y] (axes fraction), targets: [t, ...], arrows_from: top|bottom|left|right, color}
             one label with an arrow to each target point.
        hide_axes: Draw the curve without axes (typical for schematics).
        fontsize: Label font size.
        headroom: Fraction of panel height kept free above the curve (for titles/equations), e.g. 0.35.
        footroom: Fraction kept free below the curve (default leaves room for a fan label).
    """
    x, y = _curve(kind, n, seed, roughness, points)
    ax.plot(x, y, color=resolve_color(color), linewidth=linewidth, solid_capstyle="round", zorder=3)
    lo, hi = float(np.min(y)), float(np.max(y))
    span = hi - lo or 1.0
    bottom = 0.1 + (footroom if footroom is not None else (0.2 if fan else 0.05))
    top = 0.08 + headroom
    height = span / max(1 - bottom - top, 0.1)
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(lo - bottom * height, hi + top * height)

    def at(t: float) -> tuple[float, float]:
        return float(np.interp(t, x, x)), float(np.interp(t, x, y))

    offsets = {"above": (0, 14, "center", "bottom"), "below": (0, -14, "center", "top"),
               "left": (-12, 0, "right", "center"), "right": (12, 0, "left", "center")}
    for mark in marks or []:
        px, py = at(mark["t"])
        dx, dy, ha, va = offsets[mark.get("side", "above")]
        if mark.get("offset"):
            dx, dy = mark["offset"]
        if mark.get("dot"):
            ax.scatter([px], [py], s=25, color="black", zorder=4)
        ax.annotate(mark.get("label", ""), (px, py), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                    fontsize=fontsize, color=resolve_color(mark.get("color", "black")), annotation_clip=False)

    if fan:
        src = ax.text(*fan["at"], fan["label"], transform=ax.transAxes, ha="center", va="center",
                      fontsize=fontsize, color=resolve_color(fan.get("color", "black")), zorder=5)
        anchor = {"top": (0.5, 1), "bottom": (0.5, 0), "left": (0, 0.5), "right": (1, 0.5)}[fan.get("arrows_from", "top")]
        for t in fan["targets"]:
            ax.annotate("", xy=at(t), xytext=anchor, textcoords=src,
                        arrowprops=arrow_props(color=fan.get("color", "black"), width=1.1, shrink=1), zorder=4)
    if hide_axes:
        ax.set_axis_off()


def _surface_z(preset: str, X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    r2 = X**2 + Y**2
    if preset == "well":
        return 1 - 1.6 * np.exp(-r2 / 0.18) + 0.08 * np.sin(3 * X) * np.cos(2 * Y)
    if preset == "double_well":
        return 1 - np.exp(-((X - 0.5) ** 2 + Y**2) / 0.12) - 0.7 * np.exp(-((X + 0.5) ** 2 + (Y - 0.2) ** 2) / 0.1)
    if preset == "bowl":
        return r2
    if preset == "saddle":
        return X**2 - Y**2
    if preset == "ripple":
        return np.sin(3 * np.sqrt(r2 + 1e-9)) * np.exp(-0.5 * r2)
    if preset == "funnel":
        return 1 - 2.2 * np.exp(-r2 / 0.05) - 0.3 * np.exp(-r2 / 0.6)
    raise ValueError(f"surface3d.preset must be one of {SURFACE_PRESETS}")


@register_plot(
    "surface3d",
    projection="3d",
    tags=("3d", "landscape", "energy", "loss_surface"),
    has_legend=False,
    example={"preset": "funnel", "path": {"start": [-0.85, 0.7], "steps": 5}, "cmap": "RdBu_r",
             "colorbar_labels": ["Low energy", "High energy"]},
)
def surface3d(
    ax,
    preset: str = "well",
    z: list[list[float]] | None = None,
    x_range: list[float] | None = None,
    y_range: list[float] | None = None,
    resolution: int = 120,
    cmap: str = "RdBu_r",
    path: dict | None = None,
    path_color: str = "white",
    elev: float = 32,
    azim: float = -60,
    shade: bool = True,
    colorbar: bool = True,
    colorbar_labels: list[str] | None = None,
    hide_axes: bool = True,
    zlabel: str | None = None,
    zoom: float = 1.3,
):
    """3D surface (energy/loss landscape) with an optional optimization path drawn on it.

    Args:
        preset: Built-in landscape: "well", "double_well", "bowl", "saddle", "ripple", "funnel".
        z: Your own height grid (rows along y, columns along x); overrides preset.
        x_range: [min, max] of x (default [-1, 1]).
        y_range: [min, max] of y (default [-1, 1]).
        resolution: Grid points per side for presets.
        cmap: Colormap; "RdBu_r" gives red = high, blue = low.
        path: Either {points: [[x, y], ...]} or {start: [x, y], steps, lr} for gradient descent on the surface.
              Add `dashed_last: true` (default) to dash the final step.
        path_color: Color of path arrows.
        elev: Camera elevation in degrees.
        azim: Camera azimuth in degrees.
        shade: Apply hill-shading for depth.
        colorbar: Draw a colorbar.
        colorbar_labels: [low_label, high_label] at the colorbar ends.
        hide_axes: Hide the 3D box, ticks, and panes.
        zlabel: Z-axis label when axes are shown.
        zoom: Scale the 3D scene inside its panel (3D axes leave wide margins by default).
    """
    xr, yr = x_range or [-1, 1], y_range or [-1, 1]
    if z is not None:
        Z = np.asarray(z, dtype=float)
        X, Y = np.meshgrid(np.linspace(*xr, Z.shape[1]), np.linspace(*yr, Z.shape[0]))
    else:
        X, Y = np.meshgrid(np.linspace(*xr, resolution), np.linspace(*yr, resolution))
        Z = _surface_z(preset, X, Y)
    norm = Normalize(Z.min(), Z.max())
    colormap = colormaps[cmap]
    if shade:
        facecolors = LightSource(azdeg=315, altdeg=45).shade(Z, cmap=colormap, norm=norm, blend_mode="soft", vert_exag=0.3)
    else:
        facecolors = colormap(norm(Z))
    ax.plot_surface(X, Y, Z, facecolors=facecolors, rstride=1, cstride=1, linewidth=0, antialiased=False, shade=False)

    if path:
        pts = _surface_path(path, X, Y, Z, xr, yr)
        zs = [_interp_z(p, X, Y, Z) + 0.03 * (Z.max() - Z.min()) for p in pts]
        dashed_last = path.get("dashed_last", True)
        for i in range(len(pts) - 1):
            style = "--" if dashed_last and i == len(pts) - 2 else "-"
            ax.plot([pts[i][0], pts[i + 1][0]], [pts[i][1], pts[i + 1][1]], [zs[i], zs[i + 1]],
                    color=resolve_color(path_color), linewidth=2.2, linestyle=style, zorder=10)
        ax.scatter([p[0] for p in pts], [p[1] for p in pts], zs, color=resolve_color(path_color), s=18,
                   depthshade=False, zorder=11)
        ax.quiver(pts[-2][0], pts[-2][1], zs[-2], pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1], zs[-1] - zs[-2],
                  color=resolve_color(path_color), arrow_length_ratio=0.25, linewidth=2)

    ax.view_init(elev=elev, azim=azim)
    ax.set_box_aspect(None, zoom=zoom)
    if hide_axes:
        ax.set_axis_off()
    elif zlabel:
        ax.set_zlabel(zlabel)
    if colorbar:
        mappable = cm.ScalarMappable(norm=norm, cmap=colormap)
        cbar = ax.figure.colorbar(mappable, ax=ax, shrink=0.6, pad=0.02)
        cbar.outline.set_visible(False)
        if colorbar_labels:
            cbar.set_ticks([Z.min(), Z.max()], labels=colorbar_labels)
        else:
            cbar.set_ticks([])


def _interp_z(p, X, Y, Z) -> float:
    xs, ys = X[0], Y[:, 0]
    i = int(np.clip(np.searchsorted(ys, p[1]), 1, len(ys) - 1))
    j = int(np.clip(np.searchsorted(xs, p[0]), 1, len(xs) - 1))
    return float(Z[i, j])


def _surface_path(path: dict, X, Y, Z, xr, yr) -> list[tuple[float, float]]:
    if "points" in path:
        return [tuple(p) for p in path["points"]]
    gy, gx = np.gradient(Z, Y[:, 0], X[0])
    p = np.array(path["start"], dtype=float)
    steps, lr = int(path.get("steps", 5)), float(path.get("lr", 0.0))
    out = [tuple(p)]
    target = np.unravel_index(np.argmin(Z), Z.shape)
    target_xy = np.array([X[target], Y[target]])
    for k in range(steps):
        i = int(np.clip(np.searchsorted(Y[:, 0], p[1]), 0, Z.shape[0] - 1))
        j = int(np.clip(np.searchsorted(X[0], p[0]), 0, Z.shape[1] - 1))
        g = np.array([gx[i, j], gy[i, j]])
        if lr > 0:
            p = p - lr * g
        else:
            # Schematic mode: reach the global minimum in exactly `steps`, bent slightly along -gradient.
            to_min = (target_xy - p) / (steps - k)
            bend = -g / (np.linalg.norm(g) + 1e-9) * np.linalg.norm(to_min) * 0.3
            p = p + to_min + (bend if k < steps - 1 else 0)
        p = np.clip(p, [xr[0], yr[0]], [xr[1], yr[1]])
        out.append(tuple(p))
    return out
