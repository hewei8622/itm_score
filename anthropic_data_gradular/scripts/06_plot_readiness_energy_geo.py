#!/usr/bin/env python3
"""
06_plot_readiness_energy_geo.py — mirrors fig07
================================================
Horizon Readiness vs Energy Consumption scatter with mini pie charts
showing ARE split. Sized by task count. One per geo + combined.

Also produces a SECTOR-level version using real energy data.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnchoredOffsetbox, VPacker, HPacker, TextArea, DrawingArea
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728"}
GEOS = ["US-NY", "US-CA", "GB", "US"]
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}


def draw_pie_scatter(ax, merged, geo_label, level_label="Subsector"):
    """Draw fig07-style scatter with pie chart bubbles."""
    if merged.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        ax.set_title(geo_label, fontsize=11, fontweight="bold")
        return

    ax.set_yscale("log")
    size_scale = 8.0

    # First pass: draw invisible scatter to set axes
    for _, row in merged.iterrows():
        ax.scatter(row["weighted_readiness"], max(row["energy_quads"], 0.005),
                   s=1, alpha=0)

    y_vals = merged["energy_quads"].values
    y_vals = y_vals[y_vals > 0]
    if len(y_vals) > 0:
        ax.set_ylim(max(y_vals.min() * 0.3, 0.005), y_vals.max() * 5)
    ax.set_xlim(-5, 105)

    # Draw pies via inset axes
    fig = ax.get_figure()
    fig.canvas.draw()
    trans_data = ax.transData
    trans_inv = fig.transFigure.inverted()

    for _, row in merged.iterrows():
        x_data = row["weighted_readiness"]
        y_data = max(row["energy_quads"], 0.005)
        n = row["n_tasks"]

        r_pts = ((np.sqrt(n) * size_scale) ** 1.3) ** 0.5
        r_pts = max(r_pts, 4)

        disp_xy = trans_data.transform((x_data, y_data))
        fig_xy = trans_inv.transform(disp_xy)
        fig_size = fig.get_size_inches()
        size_disp = r_pts * 2.5
        fig_w = size_disp / (fig_size[0] * fig.dpi)
        fig_h = size_disp / (fig_size[1] * fig.dpi)

        left = fig_xy[0] - fig_w / 2
        bottom = fig_xy[1] - fig_h / 2

        inset = fig.add_axes([left, bottom, fig_w, fig_h], zorder=4)
        inset.set_aspect("equal")

        sizes = [row["pct_avoid"], row["pct_rebound"], row["pct_enable"]]
        pie_colors = [COLOR_MAP["Avoid"], COLOR_MAP["Rebound"], COLOR_MAP["Enable"]]
        filtered = [(s, c) for s, c in zip(sizes, pie_colors) if s > 0]
        if filtered:
            s_vals, c_vals = zip(*filtered)
        else:
            s_vals, c_vals = [1], ["#cccccc"]

        inset.pie(s_vals, colors=c_vals, startangle=90, counterclock=False,
                  wedgeprops=dict(edgecolor="#333", linewidth=0.6, alpha=0.85))
        inset.set_frame_on(False)

    # Labels
    for _, row in merged.iterrows():
        x = row["weighted_readiness"]
        y = max(row["energy_quads"], 0.005)
        label = row.get("Energy_Subsector", row.get("Major_Sector", "?"))
        if len(label) > 25:
            label = label[:22] + "..."
        eq = row["energy_quads"]
        eq_str = f"{eq:.2f}" if eq < 1 else f"{eq:.1f}"
        primary = row["Primary Impact"]
        color = COLOR_MAP.get(primary, "#888")

        ax.annotate(
            f"{label}\n({eq_str}Q, n={row['n_tasks']})",
            xy=(x, y), xytext=(8, 0), textcoords="offset points",
            fontsize=5.5, va="center", ha="left", zorder=5,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, alpha=0.9, lw=0.7),
            arrowprops=dict(arrowstyle="-|>", color=color, alpha=0.5, lw=0.8,
                            shrinkA=2, shrinkB=2),
        )

    ax.set_xlabel("Mean Horizon Readiness (Penalized) %", fontsize=9)
    ax.set_ylabel("Energy Consumption (Quads)", fontsize=9)
    ax.set_title(f"{geo_label} — Readiness vs Energy ({level_label})\n"
                 f"Pie = ARE Split, Size = Task Count",
                 fontsize=10, fontweight="bold")
    ax.grid(True, linestyle=":", alpha=0.4, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    sub_df = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    sec_df = pd.read_csv(GRAD_DATA / "geo_sector_summary.csv")
    energy_sub_df = pd.read_csv(GRAD_DATA / "geo_energy_subsectors.csv")
    energy_sec_df = pd.read_csv(GRAD_DATA / "geo_energy_sectors.csv")

    # ── Per-geo subsector scatter (fig07 style) ──────────────────────────
    for geo in GEOS:
        geo_sub = sub_df[sub_df["geo"] == geo].copy()
        geo_energy = energy_sub_df[energy_sub_df["geo"] == geo].copy()
        merged = geo_sub.merge(geo_energy[["Energy_Subsector", "energy_quads"]],
                               on="Energy_Subsector", how="left")
        merged["energy_quads"] = merged["energy_quads"].fillna(0.01)

        fig, ax = plt.subplots(figsize=(14, 9))
        draw_pie_scatter(ax, merged, GEO_LABELS[geo], "Subsector")

        handles = [
            Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markeredgecolor="#333",
                   markersize=10, label=lbl)
            for lbl, c in [("Avoid (Optimization)", COLOR_MAP["Avoid"]),
                            ("Enable (Compute Shift)", COLOR_MAP["Enable"]),
                            ("Rebound (Induced Demand)", COLOR_MAP["Rebound"])]
        ]
        ax.legend(handles=handles, loc="upper left", fontsize=9, framealpha=0.95,
                  title="ARE Category", title_fontsize=10)

        ax.text(0.02, 0.02,
                "Subsector energy: national-ratio proxy | Sector totals: real EIA/ECUK",
                transform=ax.transAxes, fontsize=7, fontstyle="italic", color="#999",
                va="bottom")

        plt.tight_layout()
        slug = geo.replace("-", "_")
        out = GRAD_FIGS / f"fig07_readiness_energy_{slug}.png"
        plt.savefig(out, dpi=250, bbox_inches="tight")
        plt.close()
        print(f"Saved {out.name}")

    # ── Sector-level scatter (REAL energy data) ──────────────────────────
    for geo in GEOS:
        geo_sec = sec_df[sec_df["geo"] == geo].copy()
        geo_energy = energy_sec_df[energy_sec_df["geo"] == geo].copy()
        merged = geo_sec.merge(geo_energy[["Major_Sector", "energy_quads"]],
                               on="Major_Sector", how="left")
        merged["energy_quads"] = merged["energy_quads"].fillna(0.01)
        # Rename for compatibility
        merged["Energy_Subsector"] = merged["Major_Sector"]

        fig, ax = plt.subplots(figsize=(12, 8))
        draw_pie_scatter(ax, merged, GEO_LABELS[geo], "Sector (Real Energy Data)")

        handles = [
            Line2D([0], [0], marker="o", color="w", markerfacecolor=c, markeredgecolor="#333",
                   markersize=10, label=lbl)
            for lbl, c in [("Avoid", COLOR_MAP["Avoid"]),
                            ("Enable", COLOR_MAP["Enable"]),
                            ("Rebound", COLOR_MAP["Rebound"])]
        ]
        ax.legend(handles=handles, loc="upper left", fontsize=9, framealpha=0.95)
        ax.text(0.02, 0.02, "Sector energy: REAL (EIA SEDS / ECUK 2020)",
                transform=ax.transAxes, fontsize=8, fontstyle="italic", color="#228B22",
                fontweight="bold", va="bottom")

        plt.tight_layout()
        slug = geo.replace("-", "_")
        out = GRAD_FIGS / f"fig07_readiness_energy_sector_{slug}.png"
        plt.savefig(out, dpi=250, bbox_inches="tight")
        plt.close()
        print(f"Saved {out.name}")


if __name__ == "__main__":
    main()
