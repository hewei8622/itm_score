#!/usr/bin/env python3
"""
07_plot_geo_comparison.py — comparison figures
===============================================
Cross-geography comparison plots:
  fig_cmp_01: Overall ARE stacked bar (4 geos side-by-side)
  fig_cmp_02: Usage-weighted vs uniform readiness gap
  fig_cmp_03: Desk vs non-desk usage share + readiness
  fig_cmp_04: Coverage & data quality summary
  fig_cmp_05: Duration distribution comparison (mirrors fig03)
  fig_cmp_06: Penalty multiplier comparison (mirrors fig06)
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

DESK_COLOR = "#4a90d9"
NONDESK_COLOR = "#d9534f"


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    task_df = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")
    sub_df = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    dom_df = pd.read_csv(GRAD_DATA / "geo_domain_summary.csv")
    cov_df = pd.read_csv(GRAD_DATA / "geo_coverage_report.csv")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_01: Overall ARE comparison
    # ══════════════════════════════════════════════════════════════════════
    fig, ax = plt.subplots(figsize=(10, 6))

    records = []
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo]
        if gt.empty:
            continue
        total = len(gt)
        desk_share = gt["is_desk"].mean() * 100
        records.append({
            "geo": geo, "label": GEO_LABELS[geo],
            "Avoid": (gt["ARE_Category"] == "Avoid").mean() * 100,
            "Rebound": (gt["ARE_Category"] == "Rebound").mean() * 100,
            "Enable": (gt["ARE_Category"] == "Enable").mean() * 100,
            "desk_share": desk_share, "n_tasks": total,
        })

    rdf = pd.DataFrame(records)
    x = np.arange(len(rdf))
    w = 0.55

    ax.bar(x, rdf["Avoid"], w, color=COLOR_MAP["Avoid"], alpha=0.85, label="Avoid")
    ax.bar(x, rdf["Rebound"], w, bottom=rdf["Avoid"],
           color=COLOR_MAP["Rebound"], alpha=0.85, label="Rebound")
    ax.bar(x, rdf["Enable"], w, bottom=rdf["Avoid"] + rdf["Rebound"],
           color=COLOR_MAP["Enable"], alpha=0.85, label="Enable")

    # Annotate percentages
    for i, (_, row) in enumerate(rdf.iterrows()):
        mid_avoid = row["Avoid"] / 2
        mid_rebound = row["Avoid"] + row["Rebound"] / 2
        mid_enable = row["Avoid"] + row["Rebound"] + row["Enable"] / 2
        ax.text(i, mid_avoid, f"{row['Avoid']:.0f}%", ha="center", va="center",
                fontsize=10, fontweight="bold", color="white")
        if row["Rebound"] > 5:
            ax.text(i, mid_rebound, f"{row['Rebound']:.0f}%", ha="center", va="center",
                    fontsize=9, fontweight="bold", color="white")
        ax.text(i, mid_enable, f"{row['Enable']:.0f}%", ha="center", va="center",
                fontsize=10, fontweight="bold", color="white")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{r['label']}\n(n={r['n_tasks']}, {r['desk_share']:.0f}% desk)"
                        for _, r in rdf.iterrows()], fontsize=10)
    ax.set_ylabel("% of Matched Tasks", fontsize=11)
    ax.set_ylim(0, 100)
    ax.set_title("Overall ARE Distribution by Geography\n"
                 "(Claude AI O*NET Usage, Nov 2025)",
                 fontsize=14, fontweight="bold")
    ax.legend(fontsize=10, framealpha=0.95)
    ax.grid(axis="y", alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_cmp_01_are_overview.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_01_are_overview.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_02: Weighted vs uniform readiness gap
    # ══════════════════════════════════════════════════════════════════════
    fig, ax = plt.subplots(figsize=(10, 6))

    gap_records = []
    for geo in GEOS:
        geo_sub = sub_df[sub_df["geo"] == geo]
        if geo_sub.empty:
            continue
        total_usage = geo_sub["total_usage_pct"].sum()
        if total_usage > 0:
            w_ready = (geo_sub["weighted_readiness"] * geo_sub["total_usage_pct"]).sum() / total_usage
        else:
            w_ready = geo_sub["weighted_readiness"].mean()
        u_ready = geo_sub["uniform_readiness"].mean()
        gap_records.append({"geo": geo, "label": GEO_LABELS[geo],
                            "weighted": w_ready, "uniform": u_ready, "gap": w_ready - u_ready})

    gdf = pd.DataFrame(gap_records)
    x = np.arange(len(gdf))
    bw = 0.35

    ax.bar(x - bw/2, gdf["uniform"], bw, color="#7fbbdc", edgecolor="#333", linewidth=0.8,
           label="Uniform (equal task weight)")
    ax.bar(x + bw/2, gdf["weighted"], bw, color="#1f77b4", edgecolor="#333", linewidth=0.8,
           label="Usage-weighted (Claude AI)")

    for i, (_, row) in enumerate(gdf.iterrows()):
        gap = row["gap"]
        sign = "+" if gap >= 0 else ""
        ax.annotate(f"{sign}{gap:.1f}pp", xy=(i + bw/2, row["weighted"]),
                    xytext=(0, 8), textcoords="offset points", ha="center",
                    fontsize=10, fontweight="bold", color="green" if gap >= 0 else "red")

    ax.set_xticks(x)
    ax.set_xticklabels(gdf["label"], fontsize=11)
    ax.set_ylabel("Mean Horizon Readiness Score", fontsize=11)
    ax.set_title("Usage-Weighted vs Uniform Readiness\n"
                 "(Positive gap = real usage skews toward AI-ready tasks)",
                 fontsize=13, fontweight="bold")
    ax.legend(fontsize=10, loc="upper right")
    ax.grid(axis="y", alpha=0.3, linestyle=":")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_cmp_02_weighted_vs_uniform.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_02_weighted_vs_uniform.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_03: Desk vs Non-Desk
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    desk_records = []
    for geo in GEOS:
        gt = task_df[task_df["geo"] == geo]
        if gt.empty:
            continue
        desk = gt[gt["is_desk"] == 1]
        nondesk = gt[gt["is_desk"] == 0]
        desk_usage = desk["usage_pct_norm"].sum()
        nondesk_usage = nondesk["usage_pct_norm"].sum()
        total = desk_usage + nondesk_usage
        desk_r = np.average(desk["horizon_readiness_score"],
                            weights=desk["usage_pct_norm"].clip(lower=1e-9)) if len(desk) > 0 else 0
        nondesk_r = np.average(nondesk["horizon_readiness_score"],
                               weights=nondesk["usage_pct_norm"].clip(lower=1e-9)) if len(nondesk) > 0 else 0
        desk_records.append({
            "geo": geo, "label": GEO_LABELS[geo],
            "desk_pct": desk_usage / total * 100 if total > 0 else 0,
            "nondesk_pct": nondesk_usage / total * 100 if total > 0 else 0,
            "desk_r": desk_r, "nondesk_r": nondesk_r,
        })

    ddf = pd.DataFrame(desk_records)
    x = np.arange(len(ddf))

    # Panel A: usage share
    ax1.bar(x, ddf["desk_pct"], 0.6, color=DESK_COLOR, alpha=0.85, label="Desk")
    ax1.bar(x, ddf["nondesk_pct"], 0.6, bottom=ddf["desk_pct"],
            color=NONDESK_COLOR, alpha=0.85, label="Non-desk")
    for i, (_, row) in enumerate(ddf.iterrows()):
        ax1.text(i, row["desk_pct"] / 2, f"{row['desk_pct']:.0f}%", ha="center",
                 va="center", fontsize=11, fontweight="bold", color="white")
        ax1.text(i, row["desk_pct"] + row["nondesk_pct"] / 2, f"{row['nondesk_pct']:.0f}%",
                 ha="center", va="center", fontsize=10, fontweight="bold", color="white")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ddf["label"], fontsize=10)
    ax1.set_ylabel("Usage Share (%)", fontsize=11)
    ax1.set_ylim(0, 100)
    ax1.set_title("Desk vs Non-Desk Usage Share", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: readiness
    bw = 0.35
    ax2.bar(x - bw/2, ddf["desk_r"], bw, color=DESK_COLOR, alpha=0.85, label="Desk")
    ax2.bar(x + bw/2, ddf["nondesk_r"], bw, color=NONDESK_COLOR, alpha=0.85, label="Non-desk")
    for i, (_, row) in enumerate(ddf.iterrows()):
        gap = row["desk_r"] - row["nondesk_r"]
        ax2.annotate(f"Δ{gap:.0f}", xy=(i, max(row["desk_r"], row["nondesk_r"])),
                     xytext=(0, 8), textcoords="offset points", ha="center",
                     fontsize=9, fontweight="bold", color="#333")
    ax2.set_xticks(x)
    ax2.set_xticklabels(ddf["label"], fontsize=10)
    ax2.set_ylabel("Weighted Mean Readiness", fontsize=11)
    ax2.set_title("Readiness: Desk vs Non-Desk", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_cmp_03_desk_nondesk.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_03_desk_nondesk.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_04: Coverage & data quality
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    x = np.arange(len(cov_df))
    labels = [GEO_LABELS.get(g, g) for g in cov_df["geo"]]

    # Panel A: Match rate
    ax1.bar(x, cov_df["match_rate_clusters"], 0.5, color="#4CAF50", alpha=0.85,
            label="Cluster match rate")
    ax1.bar(x + 0.5, cov_df["coverage_rate"], 0.5, color="#2196F3", alpha=0.85,
            label="Usage coverage rate")
    for i in range(len(cov_df)):
        ax1.text(i, cov_df.iloc[i]["match_rate_clusters"] + 1,
                 f"{cov_df.iloc[i]['match_rate_clusters']:.0f}%",
                 ha="center", fontsize=9, fontweight="bold")
        ax1.text(i + 0.5, cov_df.iloc[i]["coverage_rate"] + 1,
                 f"{cov_df.iloc[i]['coverage_rate']:.0f}%",
                 ha="center", fontsize=9, fontweight="bold")
    ax1.set_xticks(x + 0.25)
    ax1.set_xticklabels(labels, fontsize=10)
    ax1.set_ylabel("%", fontsize=11)
    ax1.set_ylim(0, 110)
    ax1.set_title("Data Matching Quality", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Task counts
    ax2.bar(x - 0.2, cov_df["aei_clusters_total"], 0.4, color="#FF9800", alpha=0.85,
            label="AEI O*NET clusters")
    ax2.bar(x + 0.2, cov_df["aei_clusters_matched"], 0.4, color="#4CAF50", alpha=0.85,
            label="Matched to project")
    for i in range(len(cov_df)):
        ax2.text(i - 0.2, cov_df.iloc[i]["aei_clusters_total"] + 5,
                 str(int(cov_df.iloc[i]["aei_clusters_total"])),
                 ha="center", fontsize=9)
        ax2.text(i + 0.2, cov_df.iloc[i]["aei_clusters_matched"] + 5,
                 str(int(cov_df.iloc[i]["aei_clusters_matched"])),
                 ha="center", fontsize=9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=10)
    ax2.set_ylabel("Count", fontsize=11)
    ax2.set_title("O*NET Task Counts", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle("Data Coverage & Join Quality — Geographic Analysis",
                 fontsize=13, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(GRAD_FIGS / "fig_cmp_04_coverage.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_04_coverage.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_05: Duration distribution (mirrors fig03)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(18, 12))
    fig.suptitle("Distribution of Task Durations by Domain — Geographic Comparison\n"
                 "(Log Scale, usage-matched tasks only)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        gt = task_df[task_df["geo"] == geo].copy()
        if gt.empty or "duration_min_median" not in gt.columns:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
            continue

        dom_medians = gt.groupby("Domain")["duration_min_median"].median().sort_values()
        domains = dom_medians.index.tolist()

        box_data = [gt[gt["Domain"] == d]["duration_min_median"].values for d in domains]
        bp = ax.boxplot(box_data, positions=range(len(domains)), vert=False,
                        widths=0.6, patch_artist=True, showfliers=True,
                        flierprops=dict(marker=".", markersize=3, alpha=0.3),
                        medianprops=dict(color="black", linewidth=1.5))
        for patch in bp["boxes"]:
            patch.set_facecolor("#5B9BD5")
            patch.set_alpha(0.7)

        ax.set_xscale("log")
        ax.set_yticks(range(len(domains)))
        ax.set_yticklabels(domains, fontsize=6)
        ax.set_xlabel("Task Duration (Minutes)", fontsize=9)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.grid(axis="x", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_cmp_05_duration_distribution.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_05_duration_distribution.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_cmp_06: Penalty comparison (mirrors fig06)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(1, 3, figsize=(18, 8))
    fig.suptitle("Penalty Sub-Factor Distributions — Geographic Comparison\n"
                 "(digi, reg, judgment scores 0-2)",
                 fontsize=14, fontweight="bold", y=1.01)

    geo_colors = {"US-NY": "#1f77b4", "US-CA": "#ff7f0e", "GB": "#2ca02c", "US": "#d62728"}

    for pidx, (penalty, label) in enumerate([("digi", "Digital Factor"),
                                              ("reg", "Regulatory Drag"),
                                              ("judgment", "Judgment")]):
        ax = axes[pidx]
        for geo in GEOS:
            gt = task_df[task_df["geo"] == geo]
            if gt.empty or penalty not in gt.columns:
                continue
            vals = gt[penalty].dropna()
            counts = vals.value_counts().sort_index()
            levels = [0, 1, 2]
            pcts = [(counts.get(l, 0) / len(vals) * 100) for l in levels]
            ax.bar(np.array(levels) + GEOS.index(geo) * 0.2 - 0.3, pcts, 0.18,
                   color=geo_colors[geo], alpha=0.85, label=GEO_SHORT[geo])

        ax.set_xticks([0, 1, 2])
        ax.set_xticklabels(["Low (0)", "Medium (1)", "High (2)"], fontsize=9)
        ax.set_ylabel("% of Tasks", fontsize=10)
        ax.set_title(label, fontsize=12, fontweight="bold")
        ax.legend(fontsize=9)
        ax.grid(axis="y", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_cmp_06_penalty_comparison.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_cmp_06_penalty_comparison.png")


if __name__ == "__main__":
    main()
