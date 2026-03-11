#!/usr/bin/env python3
"""
04_plot_are_breakdown_geo.py — mirrors fig02
=============================================
Two-panel horizontal stacked bar chart per geo:
  Left:  Domain-level ARE distribution (sorted by Primary Impact)
  Right: Energy Subsector-level ARE distribution

Plus a comparison panel: all geos side-by-side at sector level.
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

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728"}
IMPACT_ORDER = {"Enable": 0, "Avoid": 1, "Rebound": 2}
GEOS = ["US-NY", "US-CA", "GB", "US"]
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}


def sort_for_plot(df):
    """Sort by Primary Impact group, then by dominant %."""
    df = df.copy()
    df["_sort_group"] = df["Primary Impact"].map(IMPACT_ORDER)
    def dominant_pct(row):
        if row["Primary Impact"] == "Enable":
            return row["pct_enable"]
        elif row["Primary Impact"] == "Rebound":
            return row["pct_rebound"]
        return row["pct_avoid"]
    df["_sort_pct"] = df.apply(dominant_pct, axis=1)
    return df.sort_values(["_sort_group", "_sort_pct"], ascending=[True, False])


def draw_stacked_bars(ax, df, label_col, title, annotate_n=True):
    """Horizontal stacked bar chart matching fig02 style."""
    df = sort_for_plot(df)
    labels = df[label_col].values
    y_pos = np.arange(len(labels))
    bar_h = 0.75

    avoid = df["pct_avoid"].values
    rebound = df["pct_rebound"].values
    enable = df["pct_enable"].values

    ax.barh(y_pos, avoid, bar_h, color=COLOR_MAP["Avoid"], alpha=0.85)
    ax.barh(y_pos, rebound, bar_h, left=avoid, color=COLOR_MAP["Rebound"], alpha=0.85)
    ax.barh(y_pos, enable, bar_h, left=avoid + rebound, color=COLOR_MAP["Enable"], alpha=0.85)

    # Percentage labels inside bars
    for i in range(len(labels)):
        # Only show if segment > 8%
        if avoid[i] > 8:
            ax.text(avoid[i] / 2, i, f"{avoid[i]:.0f}%", ha="center", va="center",
                    fontsize=6, fontweight="bold", color="white")
        if rebound[i] > 8:
            ax.text(avoid[i] + rebound[i] / 2, i, f"{rebound[i]:.0f}%", ha="center",
                    va="center", fontsize=6, fontweight="bold", color="white")
        if enable[i] > 8:
            ax.text(avoid[i] + rebound[i] + enable[i] / 2, i, f"{enable[i]:.0f}%",
                    ha="center", va="center", fontsize=6, fontweight="bold", color="white")

    # Task count annotations on right
    if annotate_n and "n_tasks" in df.columns:
        for i, (_, row) in enumerate(df.iterrows()):
            ax.text(101, i, f"n={row['n_tasks']}", fontsize=6, va="center", color="#666")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=7)
    ax.set_xlim(0, 108 if annotate_n else 100)
    ax.set_xlabel("% of Tasks", fontsize=9)
    ax.set_title(title, fontsize=11, fontweight="bold", pad=8)
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    sub_df = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    dom_df = pd.read_csv(GRAD_DATA / "geo_domain_summary.csv")

    # ── Per-geo two-panel (fig02 style) ───────────────────────────────────
    for geo in GEOS:
        geo_dom = dom_df[dom_df["geo"] == geo].copy()
        geo_sub = sub_df[sub_df["geo"] == geo].copy()
        if geo_dom.empty:
            continue

        n_dom = len(geo_dom)
        n_sub = len(geo_sub)
        fig_h = max(n_dom, n_sub) * 0.35 + 2.5

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, fig_h),
                                        gridspec_kw={"width_ratios": [1.3, 1]})
        fig.suptitle(f"A.R.E. Classification Breakdown: {GEO_LABELS[geo]}\n"
                     f"(Task-Level Keyword Heuristics, Usage from Claude AI Nov 2025)",
                     fontsize=13, fontweight="bold", y=1.02)

        # Mark desk/non-desk in domain labels
        geo_dom["label"] = geo_dom.apply(
            lambda r: f"{'[D] ' if r.get('is_desk', 0) else '[N] '}{r['Domain']}", axis=1)
        draw_stacked_bars(ax1, geo_dom, "label",
                          f"ARE by Domain ({n_dom} domains)")
        draw_stacked_bars(ax2, geo_sub, "Energy_Subsector",
                          f"ARE by Energy Subsector ({n_sub} subsectors)")

        handles = [
            Patch(facecolor=COLOR_MAP["Avoid"], alpha=0.85, label="Avoid (Optimization)"),
            Patch(facecolor=COLOR_MAP["Rebound"], alpha=0.85, label="Rebound (Induced Demand)"),
            Patch(facecolor=COLOR_MAP["Enable"], alpha=0.85, label="Enable (Compute Shift)"),
        ]
        fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10, framealpha=0.95)
        plt.tight_layout(rect=[0, 0.05, 1, 0.97])
        slug = geo.replace("-", "_")
        out = GRAD_FIGS / f"fig02_are_breakdown_{slug}.png"
        plt.savefig(out, dpi=200, bbox_inches="tight")
        plt.close()
        print(f"Saved {out.name}")

    # ── Sector-level comparison across geos ───────────────────────────────
    sec_df = pd.read_csv(GRAD_DATA / "geo_sector_summary.csv")

    sectors = ["Commercial", "Residential", "Industrial", "Transportation"]
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle("A.R.E. Distribution by Major Sector — Geographic Comparison\n"
                 "(Real energy sectors: Commercial, Residential, Industrial, Transportation)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, sector in enumerate(sectors):
        ax = axes[idx // 2, idx % 2]
        sec_data = sec_df[sec_df["Major_Sector"] == sector].copy()

        if sec_data.empty:
            ax.text(0.5, 0.5, f"No data for {sector}", ha="center", va="center",
                    transform=ax.transAxes)
            continue

        geos_present = [g for g in GEOS if g in sec_data["geo"].values]
        y_pos = np.arange(len(geos_present))
        bar_h = 0.6

        for i, geo in enumerate(geos_present):
            row = sec_data[sec_data["geo"] == geo].iloc[0]
            a, r, e = row["pct_avoid"], row["pct_rebound"], row["pct_enable"]
            ax.barh(i, a, bar_h, color=COLOR_MAP["Avoid"], alpha=0.85)
            ax.barh(i, r, bar_h, left=a, color=COLOR_MAP["Rebound"], alpha=0.85)
            ax.barh(i, e, bar_h, left=a + r, color=COLOR_MAP["Enable"], alpha=0.85)
            ax.text(101, i, f"n={row['n_tasks']}", fontsize=8, va="center", color="#666")

        ax.set_yticks(y_pos)
        ax.set_yticklabels([GEO_LABELS[g] for g in geos_present], fontsize=9)
        ax.set_xlim(0, 115)
        ax.set_xlabel("% of Tasks", fontsize=9)
        ax.set_title(f"{sector}", fontsize=12, fontweight="bold")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [
        Patch(facecolor=COLOR_MAP["Avoid"], alpha=0.85, label="Avoid"),
        Patch(facecolor=COLOR_MAP["Rebound"], alpha=0.85, label="Rebound"),
        Patch(facecolor=COLOR_MAP["Enable"], alpha=0.85, label="Enable"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=11, framealpha=0.95)
    plt.tight_layout(rect=[0, 0.05, 1, 0.95])
    out = GRAD_FIGS / "fig02_are_sector_comparison.png"
    plt.savefig(out, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


if __name__ == "__main__":
    main()
