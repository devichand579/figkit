# Tutorials: End-to-End Publication Figures

The fastest path is usually a spec: `figkit example grouped_bar -o fig.yaml`, edit the data, then `figkit render fig.yaml`. The walkthroughs below use the Python API instead (see [api.md](api.md)). Each plot type draws its data only; set labels and limits with `figkit.style_axes`.

If venue, approximate dimensions, or export formats are missing and they would change layout or DPI, ask before locking choices. For unattended scripts, set a non-interactive backend (`matplotlib.use("Agg")`) before importing `pyplot`.

---

## Tutorial 1: Grouped bar chart

**Goal:** several series compared on the same categorical x-axis, with value annotations.

```python
import figkit

figkit.apply_publication_style("large")
fig, (ax,) = figkit.create_subplots(1, 1, figsize=(16, 5))
figkit.plot(
    "grouped_bar", ax,
    categories=["Metric A", "Metric B", "Metric C", "Metric D"],
    series=[[0.92, 0.88, 0.85, 0.90], [0.85, 0.82, 0.88, 0.84], [0.78, 0.80, 0.82, 0.79]],
    labels=["Ours", "Baseline X", "Baseline Y"],
    colors=["blue_main", "green_3", "red_strong"],
    annotate=True,
)
figkit.style_axes(ax, ylabel="Score", ylim=[0.7, 1.0], legend=True)
figkit.finalize_figure(fig, "output/method_comparison", formats=["png", "pdf"])
```

Widen `figsize` when there are many categories, and tighten `ylim` when values sit in a narrow band (or pass `auto_ylim=True`).

---

## Tutorial 2: Multi-panel trend with a shared legend panel

**Goal:** two trend panels and a third panel used only for the legend.

```python
import numpy as np
import figkit

figkit.apply_publication_style("compact")
fig, axes = figkit.create_subplots(1, 3, figsize=(14, 4))
x = np.linspace(0, 10, 50)
y1, y2 = 0.5 + 0.4 * (1 - np.exp(-x / 3)), 0.45 + 0.35 * (1 - np.exp(-x / 4))
for ax, scale, title in ((axes[0], 1.0, "Training"), (axes[1], 1.08, "Validation")):
    figkit.plot("line", ax, x=x.tolist(), y=[(y1 * scale).tolist(), (y2 * scale).tolist()],
                labels=["Model A", "Model B"], linewidth=2, markersize=0)
    figkit.style_axes(ax, title=title, xlabel="Step", ylabel="Loss")
figkit.legend_panel(axes[2], axes[:2])
figkit.finalize_figure(fig, "output/trends", formats=["png", "pdf"])
```

---

## Tutorial 3: Heatmap with labels and colorbar

```python
import numpy as np
import figkit

figkit.apply_publication_style({"preset": "default", "font_size": 12})
fig, (ax,) = figkit.create_subplots(1, 1, figsize=(8, 6))
m = np.random.default_rng(42).random((5, 5))
labels = [f"F{i + 1}" for i in range(5)]
figkit.plot("heatmap", ax, matrix=((m + m.T) / 2).tolist(), x_labels=labels, y_labels=labels,
            cmap="magma", fmt="{:.2f}", cbar_label="Correlation")
figkit.finalize_figure(fig, "output/heatmap", formats=["png", "pdf"])
```

---

## Chart types beyond these walkthroughs

For other figures, start from `figkit example <type>` and check params with `figkit describe <type>`. Layout ideas (ultra-wide panels, legend-only axes, print-safe bars) are in [common-patterns.md](common-patterns.md).

## Related files

- [SKILL.md](../SKILL.md) — When to load this skill
- [api.md](api.md) — API these tutorials use
- [common-patterns.md](common-patterns.md) — Layout and print-safe details
- [design-theory.md](design-theory.md) — Why the style choices exist
