#!/usr/bin/env python3
"""
09_plot_usage_readiness_are.py — Real Usage vs Readiness/ARE (Nov 2025)
========================================================================
New figures showing how real Claude AI usage relates to readiness and ARE:

  fig_usage_01: Usage share vs Readiness scatter (task level, per geo)
  fig_usage_02: Usage-weighted ARE treemap-style (sector × geo)
  fig_usage_03: Top-20 tasks by usage with readiness + ARE bars (per geo)
  fig_usage_04: Usage concentration — cumulative usage vs task rank
  fig_usage_05: Domain usage share vs domain readiness (bubble scatter)
  fig_usage_06: Usage-weighted readiness by ARE category (grouped bars)
  fig_usage_07: Subsector usage heatmap across geos
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728"}
GEOS = ["US-NY", "US-CA", "GB", "US"]
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}
GEO_SHORT = {"US-NY": "NY", "US-CA": "CA", "GB": "UK", "US": "US"}
GEO_COLORS = {"US-NY": "#1f77b4", "US-CA": "#ff7f0e", "GB": "#2ca02c", "US": "#d62728"}


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    task_df = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")
    sub_df = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    dom_df = pd.read_csv(GRAD_DATA / "geo_domain_summary.csv")
    sec_df = pd.read_csv(GRAD_DATA / "geo_sector_summary.csv")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_01: Task-level Usage vs Readiness scatter (2×2)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle("Real Usage Share vs Horizon Readiness — Task Level\n"
                 "(Claude AI O*NET, Nov 2025 | Color = ARE Category, Size = Duration)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        gt = task_df[task_df["geo"] == geo].copy()
        if gt.empty:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        # Size by log-duration, clamped
        sizes = np.clip(np.log1p(gt["duration_min_median"]) * 8, 8, 120)
        colors = gt["ARE_Category"].map(COLOR_MAP)

        ax.scatter(gt["horizon_readiness_score"], gt["usage_pct_norm"],
                   s=sizes, c=colors, alpha=0.5, edgecolors="#333", linewidth=0.3)

        # Annotate top-5 by usage
        top5 = gt.nlargest(5, "usage_pct_norm")
        for _, row in top5.iterrows():
            label = str(row["task_text"])[:40]
            ax.annotate(label, xy=(row["horizon_readiness_score"], row["usage_pct_norm"]),
                        xytext=(5, 5), textcoords="offset points", fontsize=5,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.8, lw=0.3),
                        arrowprops=dict(arrowstyle="-", color="#999", lw=0.5))

        # Correlation
        corr = gt[["horizon_readiness_score", "usage_pct_norm"]].corr().iloc[0, 1]
        ax.text(0.98, 0.98, f"r = {corr:.3f}", transform=ax.transAxes,
                ha="right", va="top", fontsize=9, fontstyle="italic",
                bbox=dict(fc="white", alpha=0.9, edgecolor="#ccc"))

        ax.set_xlabel("Horizon Readiness Score (%)", fontsize=9)
        ax.set_ylabel("Usage Share (% of geo total)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]} (n={len(gt)})", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 100)
        ax.grid(alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
               markeredgecolor="#333", markersize=8, label=lbl)
               for lbl, c in COLOR_MAP.items()]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10, framealpha=0.95)
    plt.tight_layout(rect=[0, 0.05, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_usage_01_task_scatter.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_01_task_scatter.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_02: Usage-weighted ARE by Sector (grouped bars across geos)
    # ══════════════════════════════════════════════════════════════════════
    sectors = sorted(sec_df["Major_Sector"].unique())
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle("Usage-Weighted ARE Distribution by Major Sector\n"
                 "(Nov 2025, bar height = sector usage share of geo total)",
                 fontsize=14, fontweight="bold", y=0.99)

    for sidx, sector in enumerate(sectors[:4]):
        ax = axes[sidx // 2, sidx % 2]
        sec_data = sec_df[sec_df["Major_Sector"] == sector]

        geos_present = [g for g in GEOS if g in sec_data["geo"].values]
        x = np.arange(len(geos_present))
        w = 0.55

        for i, geo in enumerate(geos_present):
            row = sec_data[sec_data["geo"] == geo].iloc[0]
            usage = row["total_usage_pct"]
            a = row["pct_avoid"] / 100 * usage
            r = row["pct_rebound"] / 100 * usage
            e = row["pct_enable"] / 100 * usage

            ax.bar(i, a, w, color=COLOR_MAP["Avoid"], alpha=0.85)
            ax.bar(i, r, w, bottom=a, color=COLOR_MAP["Rebound"], alpha=0.85)
            ax.bar(i, e, w, bottom=a + r, color=COLOR_MAP["Enable"], alpha=0.85)

            # Readiness annotation on top
            ax.text(i, a + r + e + 0.3, f"R={row['weighted_readiness']:.0f}%",
                    ha="center", fontsize=8, fontweight="bold", color="#333")

        ax.set_xticks(x)
        ax.set_xticklabels([GEO_SHORT[g] for g in geos_present], fontsize=10)
        ax.set_ylabel("Usage Share (%)", fontsize=9)
        ax.set_title(sector, fontsize=12, fontweight="bold")
        ax.grid(axis="y", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [Patch(fc=c, alpha=0.85, label=l) for l, c in COLOR_MAP.items()]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10)
    plt.tight_layout(rect=[0, 0.05, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_usage_02_sector_are.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_02_sector_are.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_03: Top-20 tasks by usage with readiness + ARE (per geo)
    # ══════════════════════════════════════════════════════════════════════
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo].copy()
        if gt.empty:
            continue

        # Aggregate by unique task text (in case of multi-domain splits)
        task_agg = gt.groupby("task_text").agg(
            usage_pct_norm=("usage_pct_norm", "sum"),
            readiness=("horizon_readiness_score", "mean"),
            are=("ARE_Category", "first"),
            domain=("Domain", "first"),
            duration=("duration_min_median", "mean"),
        ).reset_index()

        top20 = task_agg.nlargest(20, "usage_pct_norm")

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 8),
                                        gridspec_kw={"width_ratios": [1.2, 1]})

        y = np.arange(len(top20))
        labels = [t[:55] + ("..." if len(t) > 55 else "") for t in top20["task_text"]]

        # Left: Usage bars colored by ARE
        colors = top20["are"].map(COLOR_MAP)
        ax1.barh(y, top20["usage_pct_norm"], 0.7, color=colors, alpha=0.85,
                 edgecolor="#333", linewidth=0.4)
        for i, (_, row) in enumerate(top20.iterrows()):
            ax1.text(row["usage_pct_norm"] + 0.05, i, f"{row['usage_pct_norm']:.2f}%",
                     va="center", fontsize=7, color="#333")
        ax1.set_yticks(y)
        ax1.set_yticklabels(labels, fontsize=6)
        ax1.set_xlabel("Usage Share (%)", fontsize=9)
        ax1.set_title("Top 20 Tasks by Usage", fontsize=11, fontweight="bold")
        ax1.invert_yaxis()
        ax1.grid(axis="x", alpha=0.3, linestyle=":")
        ax1.spines["top"].set_visible(False)
        ax1.spines["right"].set_visible(False)

        # Right: Readiness bars colored by ARE
        ax2.barh(y, top20["readiness"], 0.7, color=colors, alpha=0.85,
                 edgecolor="#333", linewidth=0.4)
        for i, (_, row) in enumerate(top20.iterrows()):
            ax2.text(row["readiness"] + 0.5, i, f"{row['readiness']:.0f}%",
                     va="center", fontsize=7, color="#333")
        ax2.set_yticks(y)
        ax2.set_yticklabels([])
        ax2.set_xlabel("Horizon Readiness (%)", fontsize=9)
        ax2.set_xlim(0, 100)
        ax2.set_title("Readiness of Top Tasks", fontsize=11, fontweight="bold")
        ax2.invert_yaxis()
        ax2.grid(axis="x", alpha=0.3, linestyle=":")
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)

        handles = [Patch(fc=c, alpha=0.85, label=l) for l, c in COLOR_MAP.items()]
        fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10)
        fig.suptitle(f"{GEO_LABELS[geo]} — Top 20 O*NET Tasks by Claude AI Usage\n"
                     f"(Nov 2025, colored by ARE category)",
                     fontsize=13, fontweight="bold", y=1.01)
        plt.tight_layout(rect=[0, 0.05, 1, 0.97])
        slug = geo.replace("-", "_")
        plt.savefig(GRAD_FIGS / f"fig_usage_03_top20_{slug}.png", dpi=200, bbox_inches="tight")
        plt.close()
        print(f"Saved fig_usage_03_top20_{slug}.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_04: Usage concentration — cumulative usage vs task rank
    # ══════════════════════════════════════════════════════════════════════
    fig, ax = plt.subplots(figsize=(10, 7))

    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo].copy()
        if gt.empty:
            continue
        task_agg = gt.groupby("task_text")["usage_pct_norm"].sum().sort_values(ascending=False)
        cumulative = task_agg.cumsum().values
        ranks = np.arange(1, len(cumulative) + 1) / len(cumulative) * 100

        ax.plot(ranks, cumulative, linewidth=2, color=GEO_COLORS[geo],
                label=f"{GEO_LABELS[geo]} ({len(task_agg)} tasks)")

    ax.axhline(y=80, color="#999", linestyle="--", alpha=0.5, label="80% usage")
    ax.axhline(y=50, color="#ccc", linestyle="--", alpha=0.5, label="50% usage")
    ax.set_xlabel("Task Rank Percentile (% of unique tasks)", fontsize=11)
    ax.set_ylabel("Cumulative Usage Share (%)", fontsize=11)
    ax.set_title("Usage Concentration — How Many Tasks Drive Most Usage?\n"
                 "(Claude AI O*NET, Nov 2025)",
                 fontsize=13, fontweight="bold")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_usage_04_concentration.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_04_concentration.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_04b: Usage normalized by total energy (Quads)
    # ══════════════════════════════════════════════════════════════════════
    import matplotlib.cm as cm

    energy_sec_04b = pd.read_csv(GRAD_DATA / "geo_energy_sectors.csv")
    GEO_ENERGY_Q = energy_sec_04b.groupby("geo")["energy_quads"].sum().to_dict()
    # {US-NY: 3.14, US-CA: 6.34, GB: 4.50, US: 57.43}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 7),
                                    gridspec_kw={"width_ratios": [1.2, 1]})
    fig.suptitle("Cumulative Usage per Quad of Total Energy by Task Rank\n"
                 "(Claude AI O*NET, Nov 2025 — energy-normalized, log-log scale)",
                 fontsize=14, fontweight="bold", y=1.01)

    # Panel A: cumulative usage/energy by task rank (log-log)
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo].copy()
        if gt.empty or geo not in GEO_ENERGY_Q:
            continue
        eq = GEO_ENERGY_Q[geo]
        task_agg = gt.groupby("task_text")["usage_count"].sum().sort_values(ascending=False)
        task_agg_norm = task_agg / eq
        cumulative = task_agg_norm.cumsum().values
        ranks = np.arange(1, len(cumulative) + 1)
        total = cumulative[-1]

        ax1.plot(ranks, cumulative, linewidth=2, color=GEO_COLORS[geo],
                 label=f"{GEO_LABELS[geo]} ({len(task_agg)} tasks, {total:,.0f}/Q)")

    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlabel("Task Rank (ordered by usage, log scale)", fontsize=11)
    ax1.set_ylabel("Cumulative Conversations per Quad (log)", fontsize=11)
    ax1.set_title("Cumulative Usage (Energy-Normalized)", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=8, loc="lower right")
    ax1.grid(alpha=0.3, linestyle=":", which="both")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: stacked bars by subsector, energy-normalized
    all_subsectors = sorted(task_df["Energy_Subsector"].dropna().unique())
    sub_cmap = plt.get_cmap("tab20", len(all_subsectors))
    sub_colors = {s: sub_cmap(i) for i, s in enumerate(all_subsectors)}

    geos_with_data = [g for g in GEOS if g in GEO_ENERGY_Q
                      and not task_df[task_df["geo"] == g].empty]
    x = np.arange(len(geos_with_data))

    # Build subsector × geo matrix of conversations/quad
    sub_geo_vals = {}
    for sub in all_subsectors:
        row = []
        for geo in geos_with_data:
            eq = GEO_ENERGY_Q[geo]
            gt = task_df[(task_df["geo"] == geo) & (task_df["Energy_Subsector"] == sub)]
            count = gt["usage_count"].sum() / eq if not gt.empty else 0
            row.append(count)
        sub_geo_vals[sub] = np.array(row)

    # Sort subsectors by mean across geos (ascending = small at bottom)
    sub_means = {s: v.mean() for s, v in sub_geo_vals.items() if v.sum() > 0}
    sub_sorted = sorted(sub_means.keys(), key=lambda s: sub_means[s])

    y_pos = np.arange(len(sub_sorted))
    n_geos = len(geos_with_data)
    bar_h = 0.8 / n_geos

    for gi, geo in enumerate(geos_with_data):
        vals = [sub_geo_vals[s][gi] for s in sub_sorted]
        # Replace 0 with tiny value for log display
        vals_plot = [max(v, 0.01) for v in vals]
        ax2.barh(y_pos + gi * bar_h - 0.4 + bar_h / 2, vals_plot, bar_h,
                 color=GEO_COLORS[geo], alpha=0.85, label=GEO_SHORT[geo],
                 edgecolor="#333", linewidth=0.3)

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(sub_sorted, fontsize=7.5)
    ax2.set_xscale("log")
    ax2.set_xlabel("Conversations per Quad (log scale)", fontsize=10)
    ax2.set_title("Usage per Quad by Subsector", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=8, loc="lower right")
    ax2.grid(axis="x", alpha=0.3, linestyle=":", which="both")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_usage_04b_absolute_concentration.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_04b_absolute_concentration.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_04c: Usage normalized by population
    # fig_usage_04d: Usage normalized by GDP
    # ══════════════════════════════════════════════════════════════════════
    # Population (2024 estimates, millions)
    #   NY: 19.6M, CA: 38.9M, UK: 67.7M, US: 334.9M
    # GDP (2024 estimates, trillion USD)
    #   NY: $2.05T, CA: $4.08T, UK: $3.50T (£2.77T @ 1.26), US: $28.78T
    # Sources: US Census Bureau, BEA state GDP, ONS UK GDP
    GEO_POP_M = {"US-NY": 19.6, "US-CA": 38.9, "GB": 67.7, "US": 334.9}
    GEO_GDP_T = {"US-NY": 2.05, "US-CA": 4.08, "GB": 3.50, "US": 28.78}

    # Compute total usage count per geo
    geo_usage = {}
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo]
        if gt.empty:
            continue
        geo_usage[geo] = gt.groupby("task_text")["usage_count"].sum().sum()

    # --- fig_usage_04c: per-capita ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
    fig.suptitle("Claude AI O*NET Usage Normalized by Population & GDP\n"
                 "(Nov 13–20, 2025 — weekly conversation counts)",
                 fontsize=14, fontweight="bold", y=1.02)

    geos_with_data = [g for g in GEOS if g in geo_usage]
    x = np.arange(len(geos_with_data))

    # Panel A: per million population
    per_capita = [geo_usage[g] / GEO_POP_M[g] for g in geos_with_data]
    bars = ax1.bar(x, per_capita, 0.55,
                   color=[GEO_COLORS[g] for g in geos_with_data],
                   alpha=0.85, edgecolor="#333", linewidth=0.8)
    for i, val in enumerate(per_capita):
        ax1.text(i, val + max(per_capita) * 0.02, f"{val:,.0f}",
                 ha="center", fontsize=10, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{GEO_SHORT[g]}\n(pop {GEO_POP_M[g]:.1f}M)"
                          for g in geos_with_data], fontsize=10)
    ax1.set_ylabel("Conversations per Million People", fontsize=11)
    ax1.set_title("Usage per Capita", fontsize=12, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: per trillion GDP
    per_gdp = [geo_usage[g] / GEO_GDP_T[g] for g in geos_with_data]
    bars = ax2.bar(x, per_gdp, 0.55,
                   color=[GEO_COLORS[g] for g in geos_with_data],
                   alpha=0.85, edgecolor="#333", linewidth=0.8)
    for i, val in enumerate(per_gdp):
        ax2.text(i, val + max(per_gdp) * 0.02, f"{val:,.0f}",
                 ha="center", fontsize=10, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{GEO_SHORT[g]}\n(GDP ${GEO_GDP_T[g]:.2f}T)"
                          for g in geos_with_data], fontsize=10)
    ax2.set_ylabel("Conversations per $Trillion GDP", fontsize=11)
    ax2.set_title("Usage per GDP", fontsize=12, fontweight="bold")
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(GRAD_FIGS / "fig_usage_04c_normalized_pop_gdp.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_04c_normalized_pop_gdp.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_04d: Energy per AI conversation — by Major Sector
    # ══════════════════════════════════════════════════════════════════════
    energy_sec = pd.read_csv(GRAD_DATA / "geo_energy_sectors.csv")
    energy_sub = pd.read_csv(GRAD_DATA / "geo_energy_subsectors.csv")

    # Aggregate usage counts by sector × geo from task_df
    task_sec_usage = task_df.groupby(["geo", "Major_Sector"])["usage_count"].sum().reset_index()
    task_sec_usage = task_sec_usage.rename(columns={"usage_count": "sector_usage_count"})

    sec_merged = task_sec_usage.merge(
        energy_sec[["geo", "Major_Sector", "energy_quads"]],
        on=["geo", "Major_Sector"], how="left")
    # Energy per conversation: TBtu per 1K conversations for readable numbers
    sec_merged["energy_tbtu"] = sec_merged["energy_quads"] * 1000  # quads → TBtu
    sec_merged["tbtu_per_1k_conv"] = (sec_merged["energy_tbtu"]
                                       / sec_merged["sector_usage_count"] * 1000)

    sectors = ["Commercial", "Residential", "Industrial", "Transportation"]
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle("Energy Consumption per 1,000 AI Conversations by Sector\n"
                 "(TBtu / 1K conversations, Nov 2025 — higher = more energy-intensive sector per AI use)",
                 fontsize=14, fontweight="bold", y=0.99)

    for sidx, sector in enumerate(sectors):
        ax = axes[sidx // 2, sidx % 2]
        sdata = sec_merged[sec_merged["Major_Sector"] == sector]

        geos_present = [g for g in GEOS if g in sdata["geo"].values]
        if not geos_present:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        x_pos = np.arange(len(geos_present))
        vals = []
        counts = []
        for g in geos_present:
            row = sdata[sdata["geo"] == g].iloc[0]
            vals.append(row["tbtu_per_1k_conv"])
            counts.append(row["sector_usage_count"])

        bars = ax.bar(x_pos, vals, 0.55,
                      color=[GEO_COLORS[g] for g in geos_present],
                      alpha=0.85, edgecolor="#333", linewidth=0.8)

        for i, val in enumerate(vals):
            ax.text(i, val + max(vals) * 0.03, f"{val:.1f}",
                    ha="center", fontsize=9, fontweight="bold")

        ax.set_xticks(x_pos)
        ax.set_xticklabels([f"{GEO_SHORT[g]}\n({int(c):,} conv)"
                            for g, c in zip(geos_present, counts)], fontsize=9)
        ax.set_ylabel("TBtu per 1K Conversations", fontsize=9)
        ax.set_title(sector, fontsize=12, fontweight="bold")
        ax.grid(axis="y", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_usage_04d_per_energy_sector.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_04d_per_energy_sector.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_04e: Energy per AI conversation — by Subsector
    # ══════════════════════════════════════════════════════════════════════
    task_sub_usage = task_df.groupby(["geo", "Energy_Subsector"])["usage_count"].sum().reset_index()
    task_sub_usage = task_sub_usage.rename(columns={"usage_count": "sub_usage_count"})

    sub_merged = task_sub_usage.merge(
        energy_sub[["geo", "Energy_Subsector", "energy_quads"]],
        on=["geo", "Energy_Subsector"], how="left")
    sub_merged["energy_tbtu"] = sub_merged["energy_quads"] * 1000
    sub_merged["tbtu_per_1k_conv"] = (sub_merged["energy_tbtu"]
                                       / sub_merged["sub_usage_count"] * 1000)

    # Sort subsectors by median energy/conv (descending = most energy-intensive at top)
    sub_median = (sub_merged.groupby("Energy_Subsector")["tbtu_per_1k_conv"]
                  .median().sort_values(ascending=True))
    sub_order = sub_median.index.tolist()

    fig, ax = plt.subplots(figsize=(14, max(len(sub_order) * 0.6 + 1, 8)))

    y_pos = np.arange(len(sub_order))
    n_geos = len(GEOS)
    bar_h = 0.8 / n_geos

    for gi, geo in enumerate(GEOS):
        geo_data = sub_merged[sub_merged["geo"] == geo]
        vals = []
        for sub in sub_order:
            row = geo_data[geo_data["Energy_Subsector"] == sub]
            if len(row) > 0 and row.iloc[0]["tbtu_per_1k_conv"] > 0:
                vals.append(row.iloc[0]["tbtu_per_1k_conv"])
            else:
                vals.append(0)

        ax.barh(y_pos + gi * bar_h - 0.4 + bar_h/2, vals, bar_h,
                color=GEO_COLORS[geo], alpha=0.85, label=GEO_SHORT[geo],
                edgecolor="#333", linewidth=0.3)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(sub_order, fontsize=8)
    ax.set_xlabel("TBtu per 1,000 AI Conversations", fontsize=11)
    ax.set_xscale("symlog", linthresh=1)
    ax.set_title("Energy Footprint per AI Conversation by Subsector\n"
                 "(TBtu / 1K conv, Nov 2025 — log scale | higher = more energy per AI use)",
                 fontsize=13, fontweight="bold")
    ax.legend(fontsize=10, loc="lower right")
    ax.grid(axis="x", alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_usage_04e_per_energy_subsector.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_04e_per_energy_subsector.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_05: Domain usage vs readiness bubble scatter (all geos)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(18, 14))
    fig.suptitle("Domain Usage Share vs Weighted Readiness\n"
                 "(Bubble size = task count, color = desk/non-desk)",
                 fontsize=14, fontweight="bold", y=0.99)

    DESK_COLOR = "#4a90d9"
    NONDESK_COLOR = "#d9534f"

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        gd = dom_df[dom_df["geo"] == geo].copy()
        if gd.empty:
            continue

        sizes = np.clip(gd["n_tasks"] * 3, 20, 500)
        colors = gd["is_desk"].map({1: DESK_COLOR, 0: NONDESK_COLOR})

        ax.scatter(gd["weighted_readiness"], gd["total_usage_pct"],
                   s=sizes, c=colors, alpha=0.6, edgecolors="#333", linewidth=0.5)

        # Label top domains by usage
        top = gd.nlargest(8, "total_usage_pct")
        for _, row in top.iterrows():
            name = row["Domain"][:25]
            ax.annotate(name, xy=(row["weighted_readiness"], row["total_usage_pct"]),
                        xytext=(5, 5), textcoords="offset points", fontsize=6,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.8, lw=0.3))

        corr = gd[["weighted_readiness", "total_usage_pct"]].corr().iloc[0, 1]
        ax.text(0.98, 0.98, f"r = {corr:.3f}", transform=ax.transAxes,
                ha="right", va="top", fontsize=9, fontstyle="italic",
                bbox=dict(fc="white", alpha=0.9, edgecolor="#ccc"))

        ax.set_xlabel("Weighted Readiness (%)", fontsize=9)
        ax.set_ylabel("Usage Share (%)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]} ({len(gd)} domains)", fontsize=11, fontweight="bold")
        ax.grid(alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=DESK_COLOR,
               markeredgecolor="#333", markersize=10, label="Desk"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=NONDESK_COLOR,
               markeredgecolor="#333", markersize=10, label="Non-desk"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=10)
    plt.tight_layout(rect=[0, 0.04, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_usage_05_domain_bubble.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_05_domain_bubble.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_06: Usage-weighted readiness by ARE category
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Panel A: mean readiness by ARE × geo
    records = []
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo]
        for cat in ["Avoid", "Rebound", "Enable"]:
            subset = gt[gt["ARE_Category"] == cat]
            if subset.empty:
                continue
            w = np.average(subset["horizon_readiness_score"],
                           weights=subset["usage_pct_norm"].clip(lower=1e-9))
            records.append({"geo": geo, "ARE": cat, "readiness": w, "n": len(subset),
                            "usage_share": subset["usage_pct_norm"].sum()})

    rdf = pd.DataFrame(records)
    x = np.arange(len(GEOS))
    w_bar = 0.25
    for ci, cat in enumerate(["Avoid", "Rebound", "Enable"]):
        cat_data = rdf[rdf["ARE"] == cat]
        vals = [cat_data[cat_data["geo"] == g]["readiness"].values[0]
                if g in cat_data["geo"].values else 0 for g in GEOS]
        ax1.bar(x + ci * w_bar - w_bar, vals, w_bar, color=COLOR_MAP[cat],
                alpha=0.85, label=cat)

    ax1.set_xticks(x)
    ax1.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax1.set_ylabel("Usage-Weighted Mean Readiness (%)", fontsize=10)
    ax1.set_title("Readiness by ARE Category", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: usage share by ARE × geo
    for ci, cat in enumerate(["Avoid", "Rebound", "Enable"]):
        cat_data = rdf[rdf["ARE"] == cat]
        vals = [cat_data[cat_data["geo"] == g]["usage_share"].values[0]
                if g in cat_data["geo"].values else 0 for g in GEOS]
        ax2.bar(x + ci * w_bar - w_bar, vals, w_bar, color=COLOR_MAP[cat],
                alpha=0.85, label=cat)

    ax2.set_xticks(x)
    ax2.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax2.set_ylabel("Usage Share (%)", fontsize=10)
    ax2.set_title("Usage Share by ARE Category", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle("Usage-Weighted Readiness and Usage Share by ARE Category\n"
                 "(Claude AI, Nov 2025)", fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout(rect=[0, 0, 1, 0.97])
    plt.savefig(GRAD_FIGS / "fig_usage_06_are_readiness.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_06_are_readiness.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_usage_07: Subsector usage heatmap across geos
    # ══════════════════════════════════════════════════════════════════════
    pivot = sub_df.pivot_table(index="Energy_Subsector", columns="geo",
                               values="total_usage_pct", fill_value=0)
    # Reorder columns
    pivot = pivot[[g for g in GEOS if g in pivot.columns]]
    # Sort by total usage
    pivot["_total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("_total", ascending=True)
    pivot = pivot.drop(columns="_total")

    fig, ax = plt.subplots(figsize=(10, max(len(pivot) * 0.5 + 1, 6)))

    im = ax.imshow(pivot.values, aspect="auto", cmap="YlOrRd", interpolation="nearest")

    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([GEO_SHORT.get(c, c) for c in pivot.columns], fontsize=11)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index, fontsize=8)

    # Annotate cells
    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val = pivot.iloc[i, j]
            color = "white" if val > pivot.values.max() * 0.6 else "black"
            ax.text(j, i, f"{val:.1f}", ha="center", va="center",
                    fontsize=8, fontweight="bold", color=color)

    cb = plt.colorbar(im, ax=ax, shrink=0.8)
    cb.set_label("Usage Share (%)", fontsize=10)

    ax.set_title("Energy Subsector Usage Share Across Geographies\n"
                 "(Claude AI O*NET, Nov 2025)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_usage_07_subsector_heatmap.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_usage_07_subsector_heatmap.png")


if __name__ == "__main__":
    main()
