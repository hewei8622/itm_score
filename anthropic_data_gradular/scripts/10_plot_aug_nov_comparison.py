#!/usr/bin/env python3
"""
10_plot_aug_nov_comparison.py — Aug vs Nov 2025 temporal comparison
===================================================================
Statistical and aggregated comparison between Aug and Nov AEI data:

  fig_temporal_01: ARE shift Aug→Nov (grouped bars per geo)
  fig_temporal_02: Readiness shift Aug→Nov (paired bars per geo)
  fig_temporal_03: Usage concentration shift (Lorenz curves)
  fig_temporal_04: Domain-level readiness change (slope chart per geo)
  fig_temporal_05: Sector usage share change (butterfly chart)
  fig_temporal_06: Coverage comparison Aug vs Nov
  fig_temporal_07: Top tasks gained/lost between periods
  fig_temporal_08: Desk vs non-desk shift
  fig_temporal_09: Subsector readiness change heatmap (delta)
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyArrowPatch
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

AUG_COLOR = "#7fbbdc"
NOV_COLOR = "#1f4e79"


def load_data():
    """Load both Nov (primary) and Aug data."""
    nov_task = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")
    nov_dom = pd.read_csv(GRAD_DATA / "geo_domain_summary.csv")
    nov_sub = pd.read_csv(GRAD_DATA / "geo_subsector_summary.csv")
    nov_sec = pd.read_csv(GRAD_DATA / "geo_sector_summary.csv")
    nov_cov = pd.read_csv(GRAD_DATA / "geo_coverage_report.csv")

    aug_task = pd.read_csv(GRAD_DATA / "geo_task_readiness_aug.csv")
    aug_dom = pd.read_csv(GRAD_DATA / "geo_domain_summary_aug.csv")
    aug_sub = pd.read_csv(GRAD_DATA / "geo_subsector_summary_aug.csv")
    aug_sec = pd.read_csv(GRAD_DATA / "geo_sector_summary_aug.csv")
    aug_cov = pd.read_csv(GRAD_DATA / "geo_coverage_report_aug.csv")

    return {
        "nov": {"task": nov_task, "dom": nov_dom, "sub": nov_sub, "sec": nov_sec, "cov": nov_cov},
        "aug": {"task": aug_task, "dom": aug_dom, "sub": aug_sub, "sec": aug_sec, "cov": aug_cov},
    }


def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)
    data = load_data()

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_01: ARE distribution shift Aug→Nov
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(1, 4, figsize=(18, 6), sharey=True)
    fig.suptitle("ARE Distribution Shift: Aug → Nov 2025\n"
                 "(Stacked bars show task-level ARE split per geography)",
                 fontsize=14, fontweight="bold", y=1.02)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx]
        records = []
        for period, label, color_alpha in [("aug", "Aug", 0.6), ("nov", "Nov", 0.9)]:
            gt = data[period]["task"][data[period]["task"]["geo"] == geo]
            if gt.empty:
                continue
            records.append({
                "period": label,
                "Avoid": (gt["ARE_Category"] == "Avoid").mean() * 100,
                "Rebound": (gt["ARE_Category"] == "Rebound").mean() * 100,
                "Enable": (gt["ARE_Category"] == "Enable").mean() * 100,
                "n": len(gt),
            })

        if not records:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        rdf = pd.DataFrame(records)
        x = np.arange(len(rdf))
        w = 0.55

        ax.bar(x, rdf["Avoid"], w, color=COLOR_MAP["Avoid"], alpha=0.85)
        ax.bar(x, rdf["Rebound"], w, bottom=rdf["Avoid"], color=COLOR_MAP["Rebound"], alpha=0.85)
        ax.bar(x, rdf["Enable"], w, bottom=rdf["Avoid"] + rdf["Rebound"],
               color=COLOR_MAP["Enable"], alpha=0.85)

        # Annotate
        for i, (_, row) in enumerate(rdf.iterrows()):
            m_a = row["Avoid"] / 2
            m_r = row["Avoid"] + row["Rebound"] / 2
            m_e = row["Avoid"] + row["Rebound"] + row["Enable"] / 2
            if row["Avoid"] > 8:
                ax.text(i, m_a, f"{row['Avoid']:.0f}%", ha="center", va="center",
                        fontsize=9, fontweight="bold", color="white")
            if row["Rebound"] > 8:
                ax.text(i, m_r, f"{row['Rebound']:.0f}%", ha="center", va="center",
                        fontsize=8, fontweight="bold", color="white")
            if row["Enable"] > 8:
                ax.text(i, m_e, f"{row['Enable']:.0f}%", ha="center", va="center",
                        fontsize=9, fontweight="bold", color="white")

        ax.set_xticks(x)
        ax.set_xticklabels([f"{r['period']}\n(n={r['n']})" for _, r in rdf.iterrows()], fontsize=9)
        ax.set_ylim(0, 100)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if idx == 0:
            ax.set_ylabel("% of Tasks", fontsize=10)

    handles = [Patch(fc=c, alpha=0.85, label=l) for l, c in COLOR_MAP.items()]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10)
    plt.tight_layout(rect=[0, 0.06, 1, 0.95])
    plt.savefig(GRAD_FIGS / "fig_temporal_01_are_shift.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_01_are_shift.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_02: Readiness shift Aug→Nov (weighted + uniform)
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Readiness Shift: Aug → Nov 2025",
                 fontsize=14, fontweight="bold", y=1.01)

    records = []
    for geo in GEOS:
        for period in ["aug", "nov"]:
            gt = data[period]["task"][data[period]["task"]["geo"] == geo]
            if gt.empty:
                continue
            wt = np.average(gt["horizon_readiness_score"],
                            weights=gt["usage_pct_norm"].clip(lower=1e-9))
            un = gt["horizon_readiness_score"].mean()
            records.append({"geo": geo, "period": period, "weighted": wt, "uniform": un})

    rdf = pd.DataFrame(records)
    x = np.arange(len(GEOS))
    bw = 0.35

    # Panel A: weighted readiness
    aug_w = [rdf[(rdf["geo"] == g) & (rdf["period"] == "aug")]["weighted"].values[0]
             if len(rdf[(rdf["geo"] == g) & (rdf["period"] == "aug")]) > 0 else 0 for g in GEOS]
    nov_w = [rdf[(rdf["geo"] == g) & (rdf["period"] == "nov")]["weighted"].values[0]
             if len(rdf[(rdf["geo"] == g) & (rdf["period"] == "nov")]) > 0 else 0 for g in GEOS]

    ax1.bar(x - bw/2, aug_w, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug 2025")
    ax1.bar(x + bw/2, nov_w, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov 2025")

    for i in range(len(GEOS)):
        delta = nov_w[i] - aug_w[i]
        sign = "+" if delta >= 0 else ""
        c = "#228B22" if delta >= 0 else "#d62728"
        ax1.annotate(f"{sign}{delta:.1f}", xy=(i + bw/2, nov_w[i]),
                     xytext=(0, 8), textcoords="offset points", ha="center",
                     fontsize=9, fontweight="bold", color=c)

    ax1.set_xticks(x)
    ax1.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax1.set_ylabel("Score (%)", fontsize=10)
    ax1.set_title("Usage-Weighted Readiness", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: uniform readiness
    aug_u = [rdf[(rdf["geo"] == g) & (rdf["period"] == "aug")]["uniform"].values[0]
             if len(rdf[(rdf["geo"] == g) & (rdf["period"] == "aug")]) > 0 else 0 for g in GEOS]
    nov_u = [rdf[(rdf["geo"] == g) & (rdf["period"] == "nov")]["uniform"].values[0]
             if len(rdf[(rdf["geo"] == g) & (rdf["period"] == "nov")]) > 0 else 0 for g in GEOS]

    ax2.bar(x - bw/2, aug_u, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug 2025")
    ax2.bar(x + bw/2, nov_u, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov 2025")

    for i in range(len(GEOS)):
        delta = nov_u[i] - aug_u[i]
        sign = "+" if delta >= 0 else ""
        c = "#228B22" if delta >= 0 else "#d62728"
        ax2.annotate(f"{sign}{delta:.1f}", xy=(i + bw/2, nov_u[i]),
                     xytext=(0, 8), textcoords="offset points", ha="center",
                     fontsize=9, fontweight="bold", color=c)

    ax2.set_xticks(x)
    ax2.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax2.set_ylabel("Score (%)", fontsize=10)
    ax2.set_title("Uniform Readiness", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_02_readiness_shift.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_02_readiness_shift.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_03: Usage concentration comparison (Lorenz curves)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Usage Concentration: Aug vs Nov 2025\n"
                 "(Lorenz-style cumulative curves)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        for period, color, lw in [("aug", AUG_COLOR, 2), ("nov", NOV_COLOR, 2.5)]:
            gt = data[period]["task"][data[period]["task"]["geo"] == geo]
            if gt.empty:
                continue
            task_agg = gt.groupby("task_text")["usage_pct_norm"].sum().sort_values(ascending=False)
            cum = task_agg.cumsum().values
            ranks = np.arange(1, len(cum) + 1) / len(cum) * 100
            label = f"{'Aug' if period == 'aug' else 'Nov'} ({len(task_agg)} tasks)"
            ax.plot(ranks, cum, linewidth=lw, color=color, label=label)

        ax.plot([0, 100], [0, 100], "--", color="#ccc", linewidth=0.8, label="Perfect equality")
        ax.set_xlabel("Task Rank Percentile", fontsize=9)
        ax.set_ylabel("Cumulative Usage (%)", fontsize=9)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 102)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_03_concentration.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_03_concentration.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_04: Domain readiness change (slope chart)
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(16, 14))
    fig.suptitle("Domain Readiness Change: Aug → Nov 2025\n"
                 "(Slope chart, top 15 domains by Nov usage)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        aug_d = data["aug"]["dom"][data["aug"]["dom"]["geo"] == geo]
        nov_d = data["nov"]["dom"][data["nov"]["dom"]["geo"] == geo]

        if nov_d.empty:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        # Top 15 by Nov usage
        top_nov = nov_d.nlargest(15, "total_usage_pct")
        merged = top_nov.merge(aug_d[["Domain", "weighted_readiness"]],
                               on="Domain", how="left", suffixes=("_nov", "_aug"))

        y = np.arange(len(merged))
        labels = merged["Domain"].values

        for i, (_, row) in enumerate(merged.iterrows()):
            aug_r = row.get("weighted_readiness_aug", np.nan)
            nov_r = row["weighted_readiness_nov"] if "weighted_readiness_nov" in row else row["weighted_readiness"]

            if pd.notna(aug_r):
                color = "#228B22" if nov_r >= aug_r else "#d62728"
                ax.plot([aug_r, nov_r], [i, i], color=color, linewidth=2, alpha=0.7)
                ax.scatter([aug_r], [i], s=40, color=AUG_COLOR, zorder=3, edgecolors="#333", linewidth=0.5)
                ax.scatter([nov_r], [i], s=50, color=NOV_COLOR, zorder=3, edgecolors="#333", linewidth=0.5)
                delta = nov_r - aug_r
                sign = "+" if delta >= 0 else ""
                ax.text(max(aug_r, nov_r) + 1, i, f"{sign}{delta:.0f}",
                        fontsize=7, va="center", color=color, fontweight="bold")
            else:
                ax.scatter([nov_r], [i], s=50, color=NOV_COLOR, zorder=3,
                           edgecolors="#333", linewidth=0.5, marker="D")
                ax.text(nov_r + 1, i, "new", fontsize=7, va="center", color="#999")

        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=7)
        ax.set_xlabel("Weighted Readiness (%)", fontsize=9)
        ax.set_xlim(0, 100)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=AUG_COLOR,
               markeredgecolor="#333", markersize=8, label="Aug 2025"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=NOV_COLOR,
               markeredgecolor="#333", markersize=8, label="Nov 2025"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=10)
    plt.tight_layout(rect=[0, 0.04, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_04_domain_slope.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_04_domain_slope.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_05: Sector usage share change (butterfly chart)
    # ══════════════════════════════════════════════════════════════════════
    sectors = ["Commercial", "Residential", "Industrial", "Transportation"]
    fig, axes = plt.subplots(1, 4, figsize=(20, 6), sharey=True)
    fig.suptitle("Sector Usage Share Change: Aug → Nov 2025\n"
                 "(Left = Aug, Right = Nov, colored by direction of change)",
                 fontsize=14, fontweight="bold", y=1.03)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx]
        aug_s = data["aug"]["sec"][data["aug"]["sec"]["geo"] == geo]
        nov_s = data["nov"]["sec"][data["nov"]["sec"]["geo"] == geo]

        y = np.arange(len(sectors))
        for i, sector in enumerate(sectors):
            aug_val = aug_s[aug_s["Major_Sector"] == sector]["total_usage_pct"].values
            nov_val = nov_s[nov_s["Major_Sector"] == sector]["total_usage_pct"].values
            a = aug_val[0] if len(aug_val) > 0 else 0
            n = nov_val[0] if len(nov_val) > 0 else 0

            color = "#228B22" if n >= a else "#d62728"
            ax.barh(i - 0.15, -a, 0.3, color=AUG_COLOR, alpha=0.85, edgecolor="#333", linewidth=0.5)
            ax.barh(i + 0.15, n, 0.3, color=NOV_COLOR, alpha=0.85, edgecolor="#333", linewidth=0.5)

            ax.text(-a - 0.3, i - 0.15, f"{a:.1f}%", ha="right", va="center", fontsize=7, color="#555")
            ax.text(n + 0.3, i + 0.15, f"{n:.1f}%", ha="left", va="center", fontsize=7, color="#555")

            delta = n - a
            if abs(delta) > 0.1:
                sign = "+" if delta >= 0 else ""
                ax.text(n + 2.5, i, f"{sign}{delta:.1f}", ha="left", va="center",
                        fontsize=8, fontweight="bold", color=color)

        ax.axvline(0, color="#333", linewidth=0.8)
        ax.set_yticks(y)
        if idx == 0:
            ax.set_yticklabels(sectors, fontsize=9)
        ax.set_xlabel("Usage Share (%)", fontsize=9)
        ax.set_title(GEO_SHORT[geo], fontsize=12, fontweight="bold")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles = [
        Patch(fc=AUG_COLOR, alpha=0.85, label="Aug 2025"),
        Patch(fc=NOV_COLOR, alpha=0.85, label="Nov 2025"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, fontsize=10)
    plt.tight_layout(rect=[0, 0.06, 1, 0.95])
    plt.savefig(GRAD_FIGS / "fig_temporal_05_sector_butterfly.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_05_sector_butterfly.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_06: Coverage comparison
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle("Data Coverage: Aug vs Nov 2025", fontsize=13, fontweight="bold", y=1.01)

    aug_cov = data["aug"]["cov"]
    nov_cov = data["nov"]["cov"]

    x = np.arange(len(GEOS))
    bw = 0.35

    # Panel A: match rate
    aug_mr = [aug_cov[aug_cov["geo"] == g]["match_rate_clusters"].values[0]
              if g in aug_cov["geo"].values else 0 for g in GEOS]
    nov_mr = [nov_cov[nov_cov["geo"] == g]["match_rate_clusters"].values[0]
              if g in nov_cov["geo"].values else 0 for g in GEOS]

    ax1.bar(x - bw/2, aug_mr, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug")
    ax1.bar(x + bw/2, nov_mr, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov")
    for i in range(len(GEOS)):
        ax1.text(i - bw/2, aug_mr[i] + 1, f"{aug_mr[i]:.0f}%", ha="center", fontsize=8)
        ax1.text(i + bw/2, nov_mr[i] + 1, f"{nov_mr[i]:.0f}%", ha="center", fontsize=8)
    ax1.set_xticks(x)
    ax1.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax1.set_ylabel("%", fontsize=10)
    ax1.set_ylim(0, 110)
    ax1.set_title("Cluster Match Rate", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: usage coverage
    aug_cr = [aug_cov[aug_cov["geo"] == g]["coverage_rate"].values[0]
              if g in aug_cov["geo"].values else 0 for g in GEOS]
    nov_cr = [nov_cov[nov_cov["geo"] == g]["coverage_rate"].values[0]
              if g in nov_cov["geo"].values else 0 for g in GEOS]

    ax2.bar(x - bw/2, aug_cr, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug")
    ax2.bar(x + bw/2, nov_cr, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov")
    for i in range(len(GEOS)):
        ax2.text(i - bw/2, aug_cr[i] + 1, f"{aug_cr[i]:.0f}%", ha="center", fontsize=8)
        ax2.text(i + bw/2, nov_cr[i] + 1, f"{nov_cr[i]:.0f}%", ha="center", fontsize=8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax2.set_ylabel("%", fontsize=10)
    ax2.set_ylim(0, 110)
    ax2.set_title("Usage Coverage Rate", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_06_coverage.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_06_coverage.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_07: Top tasks gained/lost
    # ══════════════════════════════════════════════════════════════════════
    fig, axes = plt.subplots(2, 2, figsize=(18, 14))
    fig.suptitle("Tasks with Largest Usage Change: Aug → Nov 2025\n"
                 "(Top 10 gains and losses by usage share delta)",
                 fontsize=14, fontweight="bold", y=0.99)

    for idx, geo in enumerate(GEOS):
        ax = axes[idx // 2, idx % 2]
        aug_t = data["aug"]["task"][data["aug"]["task"]["geo"] == geo]
        nov_t = data["nov"]["task"][data["nov"]["task"]["geo"] == geo]

        if aug_t.empty or nov_t.empty:
            ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
            continue

        aug_agg = aug_t.groupby("task_text")["usage_pct_norm"].sum().rename("aug_usage")
        nov_agg = nov_t.groupby("task_text")["usage_pct_norm"].sum().rename("nov_usage")
        merged = pd.DataFrame({"aug_usage": aug_agg, "nov_usage": nov_agg}).fillna(0)
        merged["delta"] = merged["nov_usage"] - merged["aug_usage"]

        top_gains = merged.nlargest(10, "delta")
        top_losses = merged.nsmallest(10, "delta")
        combined = pd.concat([top_gains, top_losses]).sort_values("delta")

        y = np.arange(len(combined))
        labels = [t[:45] + ("..." if len(t) > 45 else "") for t in combined.index]
        colors = ["#228B22" if d >= 0 else "#d62728" for d in combined["delta"]]

        ax.barh(y, combined["delta"], 0.7, color=colors, alpha=0.85,
                edgecolor="#333", linewidth=0.3)
        for i, (_, row) in enumerate(combined.iterrows()):
            sign = "+" if row["delta"] >= 0 else ""
            side = "left" if row["delta"] >= 0 else "right"
            offset = 0.02 if row["delta"] >= 0 else -0.02
            ax.text(row["delta"] + offset, i, f"{sign}{row['delta']:.2f}%",
                    ha=side, va="center", fontsize=6, color="#333")

        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=5.5)
        ax.axvline(0, color="#333", linewidth=0.8)
        ax.set_xlabel("Δ Usage Share (%)", fontsize=9)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.grid(axis="x", alpha=0.3, linestyle=":")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_07_tasks_gained_lost.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_07_tasks_gained_lost.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_08: Desk vs Non-desk shift
    # ══════════════════════════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Desk vs Non-Desk Usage & Readiness Shift: Aug → Nov 2025",
                 fontsize=13, fontweight="bold", y=1.01)

    DESK_C = "#4a90d9"
    NDESK_C = "#d9534f"

    records = []
    for geo in GEOS:
        for period in ["aug", "nov"]:
            gt = data[period]["task"][data[period]["task"]["geo"] == geo]
            if gt.empty:
                continue
            desk = gt[gt["is_desk"] == 1]
            nondesk = gt[gt["is_desk"] == 0]
            d_usage = desk["usage_pct_norm"].sum()
            nd_usage = nondesk["usage_pct_norm"].sum()
            total = d_usage + nd_usage
            d_r = np.average(desk["horizon_readiness_score"],
                             weights=desk["usage_pct_norm"].clip(1e-9)) if len(desk) > 0 else 0
            nd_r = np.average(nondesk["horizon_readiness_score"],
                              weights=nondesk["usage_pct_norm"].clip(1e-9)) if len(nondesk) > 0 else 0
            records.append({
                "geo": geo, "period": period,
                "desk_pct": d_usage / total * 100 if total > 0 else 0,
                "desk_r": d_r, "nondesk_r": nd_r,
            })

    ddf = pd.DataFrame(records)

    # Panel A: Desk usage share
    x = np.arange(len(GEOS))
    bw = 0.35
    aug_desk = [ddf[(ddf["geo"] == g) & (ddf["period"] == "aug")]["desk_pct"].values[0]
                if len(ddf[(ddf["geo"] == g) & (ddf["period"] == "aug")]) > 0 else 0 for g in GEOS]
    nov_desk = [ddf[(ddf["geo"] == g) & (ddf["period"] == "nov")]["desk_pct"].values[0]
                if len(ddf[(ddf["geo"] == g) & (ddf["period"] == "nov")]) > 0 else 0 for g in GEOS]

    ax1.bar(x - bw/2, aug_desk, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug")
    ax1.bar(x + bw/2, nov_desk, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov")
    for i in range(len(GEOS)):
        delta = nov_desk[i] - aug_desk[i]
        sign = "+" if delta >= 0 else ""
        c = "#228B22" if delta >= 0 else "#d62728"
        ax1.annotate(f"{sign}{delta:.1f}pp", xy=(i + bw/2, nov_desk[i]),
                     xytext=(0, 8), textcoords="offset points", ha="center",
                     fontsize=8, fontweight="bold", color=c)
    ax1.set_xticks(x)
    ax1.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax1.set_ylabel("Desk Usage Share (%)", fontsize=10)
    ax1.set_title("Desk Domain Usage Share", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9)
    ax1.grid(axis="y", alpha=0.3, linestyle=":")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: Readiness gap (desk - nondesk)
    aug_gap = []
    nov_gap = []
    for g in GEOS:
        a = ddf[(ddf["geo"] == g) & (ddf["period"] == "aug")]
        n = ddf[(ddf["geo"] == g) & (ddf["period"] == "nov")]
        aug_gap.append(a["desk_r"].values[0] - a["nondesk_r"].values[0] if len(a) > 0 else 0)
        nov_gap.append(n["desk_r"].values[0] - n["nondesk_r"].values[0] if len(n) > 0 else 0)

    ax2.bar(x - bw/2, aug_gap, bw, color=AUG_COLOR, edgecolor="#333", linewidth=0.8, label="Aug")
    ax2.bar(x + bw/2, nov_gap, bw, color=NOV_COLOR, edgecolor="#333", linewidth=0.8, label="Nov")
    ax2.axhline(0, color="#333", linewidth=0.8)
    for i in range(len(GEOS)):
        ax2.text(i - bw/2, aug_gap[i] + (1 if aug_gap[i] >= 0 else -2),
                 f"{aug_gap[i]:.0f}", ha="center", fontsize=8)
        ax2.text(i + bw/2, nov_gap[i] + (1 if nov_gap[i] >= 0 else -2),
                 f"{nov_gap[i]:.0f}", ha="center", fontsize=8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([GEO_SHORT[g] for g in GEOS], fontsize=11)
    ax2.set_ylabel("Readiness Gap (Desk - Non-desk)", fontsize=10)
    ax2.set_title("Desk vs Non-Desk Readiness Gap", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3, linestyle=":")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(GRAD_FIGS / "fig_temporal_08_desk_shift.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_08_desk_shift.png")

    # ══════════════════════════════════════════════════════════════════════
    # fig_temporal_09: Subsector readiness change heatmap
    # ══════════════════════════════════════════════════════════════════════
    aug_sub = data["aug"]["sub"]
    nov_sub = data["nov"]["sub"]

    # Build delta pivot
    all_subs = sorted(set(aug_sub["Energy_Subsector"].unique()) |
                      set(nov_sub["Energy_Subsector"].unique()))

    delta_records = []
    for geo in GEOS:
        for sub in all_subs:
            aug_val = aug_sub[(aug_sub["geo"] == geo) & (aug_sub["Energy_Subsector"] == sub)]["weighted_readiness"]
            nov_val = nov_sub[(nov_sub["geo"] == geo) & (nov_sub["Energy_Subsector"] == sub)]["weighted_readiness"]
            a = aug_val.values[0] if len(aug_val) > 0 else np.nan
            n = nov_val.values[0] if len(nov_val) > 0 else np.nan
            if pd.notna(a) and pd.notna(n):
                delta = n - a
            elif pd.notna(n):
                delta = np.nan  # new in Nov
            else:
                delta = np.nan
            delta_records.append({"Energy_Subsector": sub, "geo": geo, "delta": delta})

    delta_df = pd.DataFrame(delta_records)
    pivot = delta_df.pivot_table(index="Energy_Subsector", columns="geo", values="delta")
    pivot = pivot[[g for g in GEOS if g in pivot.columns]]

    # Drop rows with all NaN
    pivot = pivot.dropna(how="all")
    # Sort by mean delta
    pivot["_mean"] = pivot.mean(axis=1)
    pivot = pivot.sort_values("_mean")
    pivot = pivot.drop(columns="_mean")

    fig, ax = plt.subplots(figsize=(10, max(len(pivot) * 0.5 + 1, 6)))

    vmax = max(abs(pivot.min().min()), abs(pivot.max().max()), 5)
    im = ax.imshow(pivot.values, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax,
                   interpolation="nearest")

    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([GEO_SHORT.get(c, c) for c in pivot.columns], fontsize=11)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index, fontsize=8)

    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val = pivot.iloc[i, j]
            if pd.isna(val):
                ax.text(j, i, "—", ha="center", va="center", fontsize=8, color="#999")
            else:
                sign = "+" if val >= 0 else ""
                color = "white" if abs(val) > vmax * 0.5 else "black"
                ax.text(j, i, f"{sign}{val:.1f}", ha="center", va="center",
                        fontsize=8, fontweight="bold", color=color)

    cb = plt.colorbar(im, ax=ax, shrink=0.8)
    cb.set_label("Δ Weighted Readiness (pp)", fontsize=10)

    ax.set_title("Subsector Readiness Change: Aug → Nov 2025\n"
                 "(Green = improvement, Red = decline)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(GRAD_FIGS / "fig_temporal_09_subsector_delta.png", dpi=200, bbox_inches="tight")
    plt.close()
    print("Saved fig_temporal_09_subsector_delta.png")


if __name__ == "__main__":
    main()
