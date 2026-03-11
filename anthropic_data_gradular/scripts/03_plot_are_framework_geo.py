#!/usr/bin/env python3
"""
03_plot_are_framework_geo.py — mirrors fig01
=============================================
ARE Framework scatter: X = readiness, Y = energy (log), bubbles = subsectors.
One panel per geo, styled like the main project's fig01 with coloured ARE zones.
"""
from __future__ import annotations

import os, sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728"}
ZONE_COLORS = {"Enable": "#cce5ff", "Rebound": "#ffcccc", "Avoid": "#ccffcc"}
GEOS = ["US-NY", "US-CA", "GB", "US"]
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}


def draw_scatter(ax, sub_merged, geo_label, show_ylabel=True):
    """Draw fig01-style scatter for one geo."""
    ax.set_yscale("log")

    # ARE zone backgrounds
    ax.axhspan(0.001, 1000, xmin=0.0, xmax=0.35, color=ZONE_COLORS["Rebound"], alpha=0.25, zorder=0)
    ax.axhspan(0.001, 1000, xmin=0.35, xmax=0.65, color=ZONE_COLORS["Enable"], alpha=0.2, zorder=0)
    ax.axhspan(0.001, 1000, xmin=0.65, xmax=1.0, color=ZONE_COLORS["Avoid"], alpha=0.2, zorder=0)

    # Zone labels
    ax.text(12, 0.015, "REBOUND\nZONE", fontsize=7, color="#d62728",
            fontweight="bold", ha="center", va="bottom", alpha=0.6)
    ax.text(50, 0.015, "ENABLE\nZONE", fontsize=7, color="#1f77b4",
            fontweight="bold", ha="center", va="bottom", alpha=0.6)
    ax.text(85, 0.015, "AVOID\nZONE", fontsize=7, color="#2ca02c",
            fontweight="bold", ha="center", va="bottom", alpha=0.6)

    if sub_merged.empty:
        ax.text(0.5, 0.5, f"No data", ha="center", va="center",
                transform=ax.transAxes, fontsize=12)
        ax.set_title(geo_label, fontsize=12, fontweight="bold")
        return

    for _, row in sub_merged.iterrows():
        x = row["weighted_readiness"]
        y = max(row["energy_quads"], 0.005)
        n = row["n_tasks"]
        primary = row["Primary Impact"]
        color = COLOR_MAP.get(primary, "#888")

        size = max(np.sqrt(n) * 20, 40)
        ax.scatter(x, y, s=size, c=color, alpha=0.8, edgecolors="#333",
                   linewidths=0.8, zorder=3)

        label = row["Energy_Subsector"]
        if len(label) > 28:
            label = label[:25] + "..."
        eq = row["energy_quads"]
        eq_str = f"{eq:.2f}" if eq < 1 else f"{eq:.1f}"
        ax.annotate(
            f"{label}\n({eq_str}Q, n={n})",
            xy=(x, y), xytext=(6, 0), textcoords="offset points",
            fontsize=5.5, va="center", ha="left", zorder=5,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, alpha=0.9, lw=0.7),
        )

    y_vals = sub_merged["energy_quads"].values
    y_vals = y_vals[y_vals > 0]
    if len(y_vals) > 0:
        ax.set_ylim(max(y_vals.min() * 0.2, 0.005), y_vals.max() * 5)
    ax.set_xlim(-5, 105)
    ax.set_xlabel("Deployment Readiness Index %", fontsize=9)
    if show_ylabel:
        ax.set_ylabel("Energy Consumption (Quads, log)", fontsize=9)
    ax.set_title(geo_label, fontsize=12, fontweight="bold")
    ax.grid(True, linestyle=":", alpha=0.3, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    sub_df = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    energy_df = pd.read_csv(GRAD_DATA / "geo_energy_subsectors.csv")

    fig, axes = plt.subplots(2, 2, figsize=(20, 14))
    fig.suptitle("The A.R.E. Framework: AI Impact on Energy Demand — Geographic Comparison\n"
                 "(Usage-weighted readiness from Claude AI O*NET mapping, Nov 2025)",
                 fontsize=15, fontweight="bold", y=0.98)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        geo_sub = sub_df[sub_df["geo"] == geo].copy()
        geo_energy = energy_df[energy_df["geo"] == geo].copy()
        merged = geo_sub.merge(
            geo_energy[["Energy_Subsector", "energy_quads"]],
            on="Energy_Subsector", how="left")
        merged["energy_quads"] = merged["energy_quads"].fillna(0.01)
        draw_scatter(ax, merged, GEO_LABELS[geo], show_ylabel=(idx % 2 == 0))

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markeredgecolor="#333",
               markersize=10, label=lbl)
        for lbl, c in [("Avoid (Optimization)", COLOR_MAP["Avoid"]),
                        ("Enable (Compute Shift)", COLOR_MAP["Enable"]),
                        ("Rebound (Induced Demand)", COLOR_MAP["Rebound"])]
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=11, framealpha=0.95)
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    out = GRAD_FIGS / "fig01_are_framework_geo.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


if __name__ == "__main__":
    main()
