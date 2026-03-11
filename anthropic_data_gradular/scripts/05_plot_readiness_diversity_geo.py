#!/usr/bin/env python3
"""
05_plot_readiness_diversity_geo.py — mirrors fig05
====================================================
Box-and-whisker plot of task-level readiness scores by domain,
coloured by desk (green) vs non-desk (orange), with individual
task dots overlaid. One panel per geo.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"

GEOS = ["US-NY", "US-CA", "GB", "US"]
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}

DESK_COLOR = "#66bb6a"
NONDESK_COLOR = "#ffa726"


def draw_box_panel(ax, geo_tasks, geo_label):
    """Draw fig05-style box plot for one geo."""
    if geo_tasks.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        ax.set_title(geo_label, fontsize=11, fontweight="bold")
        return

    # Sort domains by median readiness
    dom_medians = geo_tasks.groupby("Domain")["horizon_readiness_score"].median().sort_values()
    domains = dom_medians.index.tolist()

    y_positions = []
    box_data = []
    colors = []

    for i, dom in enumerate(domains):
        dom_tasks = geo_tasks[geo_tasks["Domain"] == dom]["horizon_readiness_score"].values
        box_data.append(dom_tasks)
        y_positions.append(i)
        colors.append(DESK_COLOR if geo_tasks[geo_tasks["Domain"] == dom]["is_desk"].iloc[0] else NONDESK_COLOR)

    bp = ax.boxplot(box_data, positions=y_positions, vert=False, widths=0.6,
                    patch_artist=True, showfliers=False,
                    medianprops=dict(color="black", linewidth=1.5),
                    whiskerprops=dict(color="#666", linewidth=0.8),
                    capprops=dict(color="#666", linewidth=0.8))

    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)

    # Overlay individual dots (jittered)
    for i, dom in enumerate(domains):
        vals = geo_tasks[geo_tasks["Domain"] == dom]["horizon_readiness_score"].values
        is_desk = geo_tasks[geo_tasks["Domain"] == dom]["is_desk"].iloc[0]
        jitter = np.random.normal(0, 0.12, len(vals))
        ax.scatter(vals, i + jitter, s=6, alpha=0.4, zorder=2,
                   color=DESK_COLOR if is_desk else NONDESK_COLOR,
                   edgecolors="none")

    ax.set_yticks(range(len(domains)))
    ax.set_yticklabels(domains, fontsize=6)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Task-Level Penalized Readiness Score (%)", fontsize=9)
    ax.set_title(f"{geo_label}\n(Box = IQR, Whiskers = 1.5×IQR, Dots = Individual Tasks)",
                 fontsize=10, fontweight="bold")
    ax.grid(axis="x", alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    task_df = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")

    # ── Per-geo box plots ─────────────────────────────────────────────────
    for geo in GEOS:
        geo_tasks = task_df[task_df["geo"] == geo].copy()
        if geo_tasks.empty:
            continue

        n_domains = geo_tasks["Domain"].nunique()
        fig_h = max(n_domains * 0.35 + 1.5, 6)
        fig, ax = plt.subplots(figsize=(12, fig_h))
        draw_box_panel(ax, geo_tasks, GEO_LABELS[geo])

        handles = [
            Patch(facecolor=DESK_COLOR, alpha=0.7, label="Desk / Digital"),
            Patch(facecolor=NONDESK_COLOR, alpha=0.7, label="Physical / Non-Desk"),
        ]
        ax.legend(handles=handles, loc="lower right", fontsize=9, framealpha=0.95)

        plt.tight_layout()
        slug = geo.replace("-", "_")
        out = GRAD_FIGS / f"fig05_readiness_diversity_{slug}.png"
        plt.savefig(out, dpi=200, bbox_inches="tight")
        plt.close()
        print(f"Saved {out.name}")

    # ── Combined 2x2 panel ───────────────────────────────────────────────
    fig, axes = plt.subplots(2, 2, figsize=(22, 16))
    fig.suptitle("Within-Domain Task Readiness Diversity — Geographic Comparison\n"
                 "(Box = IQR, Whiskers = 1.5×IQR, Dots = Individual Tasks)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        geo_tasks = task_df[task_df["geo"] == geo].copy()
        draw_box_panel(ax, geo_tasks, GEO_LABELS[geo])

    handles = [
        Patch(facecolor=DESK_COLOR, alpha=0.7, label="Desk / Digital"),
        Patch(facecolor=NONDESK_COLOR, alpha=0.7, label="Physical / Non-Desk"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=11, framealpha=0.95)
    plt.tight_layout(rect=[0, 0.04, 1, 0.96])
    out = GRAD_FIGS / "fig05_readiness_diversity_combined.png"
    plt.savefig(out, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


if __name__ == "__main__":
    main()
