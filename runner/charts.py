"""Chart generation for the BOTCHA benchmark.

Generates:
1. Heatmap — pass rate per contestant x category
2. Grouped bar chart — pass rate by tier, grouped by category
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import numpy as np


CATEGORIES = ["reasoning", "web_grounded", "multi_step", "adversarial"]
CATEGORY_LABELS = ["Reasoning", "Web-Grounded", "Multi-Step", "Adversarial"]
DIFFICULTIES = ["easy", "medium", "hard"]


def generate_charts(
    summary: dict,
    attempts: list[dict],
    output_dir: str | Path,
    run_id: str,
) -> None:
    """Generate all benchmark charts and save to output_dir."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    contestants = summary.get("summary", {})
    if not contestants:
        print("  [charts] No data to chart")
        return

    _generate_heatmap(contestants, output_dir, run_id)
    _generate_bar_chart(contestants, output_dir, run_id)
    _generate_difficulty_curve(contestants, output_dir, run_id)


def _generate_heatmap(
    contestants: dict, output_dir: Path, run_id: str
) -> None:
    """Heatmap: pass rate per contestant x category."""
    names = list(contestants.keys())
    data = []
    for name in names:
        row = []
        by_cat = contestants[name].get("by_category", {})
        for cat in CATEGORIES:
            row.append(by_cat.get(cat, 0.0))
        data.append(row)

    data_arr = np.array(data)

    fig, ax = plt.subplots(figsize=(10, max(3, len(names) * 0.8)))
    im = ax.imshow(data_arr, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")

    ax.set_xticks(range(len(CATEGORIES)))
    ax.set_xticklabels(CATEGORY_LABELS, rotation=45, ha="right")
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names)

    # Annotate cells with values
    for i in range(len(names)):
        for j in range(len(CATEGORIES)):
            val = data_arr[i, j]
            color = "white" if val < 0.5 else "black"
            ax.text(j, i, f"{val:.0%}", ha="center", va="center", color=color, fontsize=11)

    ax.set_title(f"BOTCHA Benchmark — Pass Rate Heatmap\nRun: {run_id}")
    fig.colorbar(im, ax=ax, label="Pass Rate")
    plt.tight_layout()
    fig.savefig(output_dir / f"{run_id}-heatmap.png", dpi=150)
    plt.close(fig)
    print(f"  [charts] Heatmap saved")


def _generate_bar_chart(
    contestants: dict, output_dir: Path, run_id: str
) -> None:
    """Grouped bar chart: pass rate by contestant, grouped by category."""
    names = list(contestants.keys())
    n_contestants = len(names)
    n_categories = len(CATEGORIES)

    x = np.arange(n_categories)
    width = 0.8 / max(n_contestants, 1)

    fig, ax = plt.subplots(figsize=(12, 6))

    for i, name in enumerate(names):
        by_cat = contestants[name].get("by_category", {})
        values = [by_cat.get(cat, 0.0) for cat in CATEGORIES]
        offset = (i - n_contestants / 2 + 0.5) * width
        ax.bar(x + offset, values, width, label=name)

    ax.set_xlabel("Category")
    ax.set_ylabel("Pass Rate")
    ax.set_title(f"BOTCHA Benchmark — Pass Rate by Category\nRun: {run_id}")
    ax.set_xticks(x)
    ax.set_xticklabels(CATEGORY_LABELS)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="upper right")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(output_dir / f"{run_id}-bar-chart.png", dpi=150)
    plt.close(fig)
    print(f"  [charts] Bar chart saved")


def _generate_difficulty_curve(
    contestants: dict, output_dir: Path, run_id: str
) -> None:
    """Difficulty curve: pass rate vs difficulty, one line per contestant."""
    names = list(contestants.keys())

    fig, ax = plt.subplots(figsize=(8, 5))

    for name in names:
        by_diff = contestants[name].get("by_difficulty", {})
        values = [by_diff.get(d, 0.0) for d in DIFFICULTIES]
        ax.plot(DIFFICULTIES, values, marker="o", label=name, linewidth=2)

    ax.set_xlabel("Difficulty")
    ax.set_ylabel("Pass Rate")
    ax.set_title(f"BOTCHA Benchmark — Difficulty Curve\nRun: {run_id}")
    ax.set_ylim(-0.05, 1.05)
    ax.legend()
    ax.grid(alpha=0.3)
    plt.tight_layout()
    fig.savefig(output_dir / f"{run_id}-difficulty-curve.png", dpi=150)
    plt.close(fig)
    print(f"  [charts] Difficulty curve saved")
