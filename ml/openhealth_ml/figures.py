"""Charts for the model reports. Two colours throughout: orange for people with the condition, blue for those without."""

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from app.domain.schemas import FeatureField

from openhealth_ml.datasets import TARGET

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

WITH, WITHOUT, INK, MUTED, GRID = "#f47230", "#257de0", "#191919", "#666666", "#e4e4e4"
DIVERGING = LinearSegmentedColormap.from_list("openhealth", [WITHOUT, "#efefef", WITH])

plt.rcParams.update(
    {
        "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
        "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 120, "savefig.bbox": "tight",
    }
)  # fmt: skip


def _save(fig: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})  # no version stamp, so the same data gives the same file
    plt.close(fig)


def distributions(df: pd.DataFrame, fields: list[FeatureField], labels: dict[str, str], path: Path) -> None:
    """Every input, split by condition. Heights are shares of each group, so a rare condition is still visible."""
    columns = 4
    rows = -(-len(fields) // columns)
    fig, axes = plt.subplots(rows, columns, figsize=(11, 2.1 * rows + 0.4), squeeze=False, layout="constrained")
    groups = [(df[df[TARGET] == 0], WITHOUT, "Without"), (df[df[TARGET] == 1], WITH, "With")]
    for ax, field in zip(axes.flat, fields, strict=False):
        if field.options:
            at = np.arange(len(field.options))
            for shift, (part, colour, label) in zip((-0.2, 0.2), groups, strict=True):
                values = part[field.name].dropna()
                ax.bar(at + shift, [(values == o.value).mean() for o in field.options], width=0.36, color=colour, label=label)
            ax.set_xticks(at, [o.label if len(o.label) < 12 else f"{o.label[:10]}…" for o in field.options], fontsize=7)
        else:
            low, high = df[field.name].quantile([0.01, 0.99])
            bins = np.linspace(low, high if high > low else low + 1, 22)
            for part, colour, label in groups:
                values = part[field.name].dropna().clip(bins[0], bins[-1])
                share = np.full(len(values), 1 / max(len(values), 1))
                ax.hist(values, bins, weights=share, histtype="stepfilled", alpha=0.25, color=colour)
                ax.hist(values, bins, weights=share, histtype="step", lw=1.6, color=colour, label=label)
        name = labels[field.name] if len(labels[field.name]) < 32 else f"{labels[field.name][:30]}…"
        ax.set_title(name, fontsize=8.5)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
    for ax in list(axes.flat)[len(fields) :]:
        ax.set_visible(False)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper right", ncols=2)
    _save(fig, path)


def correlation(rho: pd.DataFrame, labels: list[str], path: Path) -> None:
    n = len(labels)
    fig, ax = plt.subplots(figsize=(3.2 + 0.36 * n, 2.4 + 0.33 * n), layout="constrained")
    image = ax.imshow(rho, cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(n), labels, rotation=45, ha="right", fontsize=7.5)
    ax.set_yticks(range(n), labels, fontsize=7.5)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    if n <= 12:
        for i in range(n):
            for j in range(n):
                ax.text(j, i, f"{rho.iloc[i, j]:.1f}".replace("-0.0", "0.0"), ha="center", va="center", fontsize=7)
    fig.colorbar(image, ax=ax, shrink=0.7, label="Rank correlation").outline.set_visible(False)
    _save(fig, path)


def performance(evaluation: dict[str, Any], path: Path) -> None:
    fig, (roc, cal) = plt.subplots(1, 2, figsize=(9, 3.9), layout="constrained")
    for ax in (roc, cal):
        ax.plot([0, 1], [0, 1], color=MUTED, lw=1, ls=(0, (4, 4)))
        ax.grid(color=GRID, lw=0.7)
        ax.set_axisbelow(True)
        ax.set(xlim=(-0.02, 1.02), ylim=(-0.02, 1.02), aspect="equal")
    x, y = zip(*evaluation["roc"], strict=True)
    roc.plot(x, y, color=WITHOUT, lw=2)
    fpr = 1 - evaluation["specificity"]
    roc.scatter([fpr], [evaluation["sensitivity"]], s=50, color=WITH, edgecolor="white", linewidth=1.5, zorder=3)
    roc.annotate("Cut-off used", (fpr, evaluation["sensitivity"]), xytext=(9, -12), textcoords="offset points", color=INK)
    roc.set(title=f"Telling people apart (ROC AUC {evaluation['roc_auc']:.2f})", xlabel="Healthy flagged", ylabel="Cases caught")
    points = evaluation["calibration"]
    cal.plot([c["predicted"] for c in points], [c["observed"] for c in points], color=WITHOUT, lw=2, marker="o", ms=7, mec="white")
    cal.set(title="Is a 70% really 70%?", xlabel="Predicted probability", ylabel="Share who had it")
    _save(fig, path)


def importance(falls: dict[str, float], labels: dict[str, str], path: Path) -> None:
    top = list(falls.items())[:12][::-1]
    fig, ax = plt.subplots(figsize=(7.5, 0.8 + 0.3 * len(top)), layout="constrained")
    bars = ax.barh([labels[n] for n, _ in top], [v for _, v in top], height=0.62, color=WITHOUT)
    ax.bar_label(bars, [f"{v:.3f}" for _, v in top], padding=4, color=INK, fontsize=8)
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.margins(x=0.12)
    ax.set_xticks([])
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("Loss in ROC AUC when an input is shuffled")
    _save(fig, path)


def gains(rows: list[dict[str, Any]], names: dict[str, str], path: Path) -> None:
    """One panel per option: how much ROC AUC changed on each dataset. The bar is the 95% interval."""
    options = list(dict.fromkeys(r["option"] for r in rows))
    models = list(dict.fromkeys(r["model"] for r in rows))
    datasets = [d for d in names if any(r["dataset"] == d for r in rows)]
    columns = min(len(options), 4 if len(options) in (4, 7, 8) else 3)
    lines = -(-len(options) // columns)
    size = (3 + 2.3 * columns, lines * (0.9 + 0.42 * len(datasets)) + 0.5)
    fig, axes = plt.subplots(lines, columns, figsize=size, sharex=True, sharey=True, squeeze=False, layout="constrained")
    for ax, option in zip(axes.flat, options, strict=False):
        ax.axvline(0, color=MUTED, lw=1)
        for m, (name, colour) in enumerate(zip(models, (WITHOUT, WITH), strict=False)):
            shift = (m - (len(models) - 1) / 2) * 0.3
            for r in (r for r in rows if r["option"] == option and r["model"] == name):
                at = datasets.index(r["dataset"]) + shift
                ax.plot([r["low"], r["high"]], [at, at], color=colour, lw=2, solid_capstyle="round")
                ax.plot(r["gain"], at, "o", color=colour, ms=6, mec="white")
        ax.set_title(option, fontsize=9)
        ax.set_yticks(range(len(datasets)), [names[d] for d in datasets])
        ax.tick_params(length=0)
        ax.grid(axis="x", color=GRID, lw=0.7)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.locator_params(axis="x", nbins=3)
    axes[0, 0].set_ylim(len(datasets) - 0.5, -0.5)
    for ax in list(axes.flat)[len(options) :]:
        ax.set_visible(False)
    fig.get_layout_engine().set(wspace=0.06)
    fig.supxlabel("Change in ROC AUC (right of the line is better)", fontsize=8.5, color=MUTED)
    if len(models) > 1:
        handles = [plt.Line2D([], [], color=c, lw=2, marker="o", mec="white") for c in (WITHOUT, WITH)]
        fig.legend(handles, [m.replace("_", " ").capitalize() for m in models], loc="outside upper right", ncols=2)
    _save(fig, path)


def learning_curves(rows: list[dict[str, Any]], names: dict[str, str], path: Path) -> None:
    models = list(dict.fromkeys(r["model"] for r in rows))
    fig, axes = plt.subplots(1, len(names), figsize=(3.1 * len(names) + 0.4, 3.4), squeeze=False, layout="constrained")
    for ax, (dataset, title) in zip(axes.flat, names.items(), strict=True):
        for name, colour in zip(models, (WITHOUT, WITH, "#00b894"), strict=True):
            mine = [r for r in rows if r["dataset"] == dataset and r["model"] == name]
            ax.plot([r["size"] for r in mine], [r["roc_auc"] for r in mine], color=colour, lw=2, marker="o", ms=6, mec="white",
                    label=name.replace("_", " ").capitalize())  # fmt: skip
        ax.set_xscale("log")
        ticks = sorted({r["size"] for r in rows if r["dataset"] == dataset})
        ax.set_xticks(ticks[:: 2 if len(ticks) > 5 else 1], [str(t) for t in ticks[:: 2 if len(ticks) > 5 else 1]])
        ax.minorticks_off()
        ax.set(title=title, xlabel="People learned from")
        ax.grid(color=GRID, lw=0.7)
        ax.set_axisbelow(True)
    axes[0, 0].set_ylabel("ROC AUC on unseen people")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside upper center", ncols=3)
    _save(fig, path)
