#!/usr/bin/env python3
"""
11_two_regime_adoption_model.py — Two-Regime Adoption Model
============================================================
Models AI agent adoption as interpolation between two regimes:

  Observed regime (α=0): Today's Claude AI usage — constrained by
    regulation, physical barriers, trust, awareness.
  Theoretical regime (α=1): GenOE 10yr exposure × METR readiness —
    expert-estimated future AI penetration weighted by capability.

The adoption parameter α ∈ [0,1] controls the interpolation, acting as
a "scenario knob" for different stages of AI maturity.

Per-subsector friction is derived from the gap between observed and
theoretical usage distributions. ARE composition and energy impact
shift as α changes.

Produces: fig_adoption_01 through fig_adoption_07
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"
PROJ_ROOT = GRAD_ROOT.parent
PROJ_DATA = PROJ_ROOT / "data"

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728"}
GEO_COLORS = {"US-NY": "#1f77b4", "US-CA": "#ff7f0e", "GB": "#2ca02c", "US": "#d62728"}
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}
GEOS = ["US-NY", "US-CA", "GB", "US"]


# ═══════════════════════════════════════════════════════════════════════
# Data Loading
# ═══════════════════════════════════════════════════════════════════════

def load_genoe_by_domain():
    """Load GenOE exposure data, return dict domain -> genoe_exposure_10yr."""
    path = PROJ_DATA / "domain_validation_metrics_joined.csv"
    df = pd.read_csv(path)
    return df.set_index("domain")["genoe_exposure_10yr"].dropna().to_dict()


def attach_genoe(task_df, genoe_map):
    """Attach GenOE 10yr exposure to each task row based on Domain."""
    task_df = task_df.copy()
    task_df["genoe_10yr"] = task_df["Domain"].map(genoe_map).fillna(0.30)
    return task_df


# ═══════════════════════════════════════════════════════════════════════
# Core Model
# ═══════════════════════════════════════════════════════════════════════

def compute_regime_distributions(task_df, geo):
    """
    For a given geo, compute observed vs theoretical usage distributions
    at the subsector level.

    Theoretical share uses GenOE 10yr × readiness as the future adoption proxy.
    """
    g = task_df[task_df["geo"] == geo].copy()
    if g.empty:
        return pd.DataFrame()

    # Theoretical weight per task: genoe_10yr × readiness
    g["theo_weight"] = g["genoe_10yr"] * g["horizon_readiness_score"]
    total_theo = g["theo_weight"].sum()
    if total_theo == 0:
        total_theo = 1.0

    # Observed: actual usage share per subsector
    obs = g.groupby("Energy_Subsector").agg(
        n_tasks=("Task", "count"),
        observed_share=("usage_pct_norm", "sum"),
        mean_readiness=("horizon_readiness_score", "mean"),
        mean_genoe=("genoe_10yr", "mean"),
        mean_prob=("model_success_prob_est", "mean"),
        mean_penalty=("penalty_multiplier", "mean"),
        mean_duration=("duration_min_median", "mean"),
        mean_digi=("digi", "mean"),
        mean_reg=("reg", "mean"),
        mean_judg=("judgment", "mean"),
        pct_avoid=("ARE_Category", lambda x: (x == "Avoid").mean() * 100),
        pct_rebound=("ARE_Category", lambda x: (x == "Rebound").mean() * 100),
        pct_enable=("ARE_Category", lambda x: (x == "Enable").mean() * 100),
    ).reset_index()

    # Theoretical: GenOE × readiness weighted share
    theo = g.groupby("Energy_Subsector")["theo_weight"].sum().reset_index()
    theo.columns = ["Energy_Subsector", "theo_weight_sum"]
    theo["theoretical_share"] = theo["theo_weight_sum"] / total_theo * 100.0

    merged = obs.merge(theo[["Energy_Subsector", "theoretical_share"]],
                       on="Energy_Subsector", how="left")

    # Friction ratio: observed / theoretical
    merged["friction_ratio"] = merged["observed_share"] / merged["theoretical_share"].clip(lower=1e-6)
    merged["adoption_gap"] = merged["observed_share"] - merged["theoretical_share"]

    # ARE dominant
    def dominant_are(row):
        if row["pct_enable"] >= 35:
            return "Enable"
        return "Avoid" if row["pct_avoid"] >= row["pct_rebound"] else "Rebound"
    merged["ARE_dominant"] = merged.apply(dominant_are, axis=1)

    merged["geo"] = geo
    return merged.sort_values("observed_share", ascending=False)


def compute_are_at_alpha(task_df, geo, alpha):
    """
    At scenario α, compute ARE composition weighted by interpolated usage.
    α=0: observed (today), α=1: theoretical (GenOE × readiness future)
    """
    g = task_df[task_df["geo"] == geo].copy()
    if g.empty:
        return {}

    g["theo_weight"] = g["genoe_10yr"] * g["horizon_readiness_score"]
    total_t = g["theo_weight"].sum()
    if total_t == 0:
        total_t = 1.0
    g["theo_share"] = g["theo_weight"] / total_t * 100.0
    g["scenario_weight"] = (1 - alpha) * g["usage_pct_norm"] + alpha * g["theo_share"]

    total_w = g["scenario_weight"].sum()
    if total_w == 0:
        return {"Avoid": 0, "Rebound": 0, "Enable": 0}

    return {cat: g.loc[g["ARE_Category"] == cat, "scenario_weight"].sum() / total_w * 100
            for cat in ["Avoid", "Rebound", "Enable"]}


def compute_energy_impact_at_alpha(task_df, energy_df, geo, alpha):
    """Compute energy exposure at scenario α."""
    g = task_df[task_df["geo"] == geo].copy()
    e = energy_df[energy_df["geo"] == geo].copy()
    if g.empty or e.empty:
        return pd.DataFrame()

    g["theo_weight"] = g["genoe_10yr"] * g["horizon_readiness_score"]
    total_t = g["theo_weight"].sum()
    if total_t == 0:
        total_t = 1.0
    g["theo_share"] = g["theo_weight"] / total_t * 100.0
    g["scenario_weight"] = (1 - alpha) * g["usage_pct_norm"] + alpha * g["theo_share"]

    sub_agg = g.groupby("Energy_Subsector").agg(
        scenario_usage=("scenario_weight", "sum"),
        mean_readiness=("horizon_readiness_score", "mean"),
        pct_avoid=("ARE_Category", lambda x: (x == "Avoid").mean() * 100),
        pct_enable=("ARE_Category", lambda x: (x == "Enable").mean() * 100),
    ).reset_index()

    merged = sub_agg.merge(e[["Energy_Subsector", "energy_quads"]],
                           on="Energy_Subsector", how="left")
    merged["energy_quads"] = merged["energy_quads"].fillna(0.01)
    merged["energy_exposure"] = merged["scenario_usage"] * merged["energy_quads"]
    return merged


# ═══════════════════════════════════════════════════════════════════════
# Visualizations
# ═══════════════════════════════════════════════════════════════════════

def fig01_observed_vs_theoretical(all_regimes):
    """Log-log scatter: observed share vs theoretical share per subsector."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 14))

    for ax, geo in zip(axes.flat, GEOS):
        rd = all_regimes[geo]
        if rd.empty:
            continue

        ax.set_xscale("log")
        ax.set_yscale("log")

        # Diagonal = no friction
        lims = [0.01, 200]
        ax.plot(lims, lims, "k--", alpha=0.3, lw=1, zorder=1)

        for _, row in rd.iterrows():
            color = COLOR_MAP.get(row["ARE_dominant"], "#888")
            size = max(row["n_tasks"] ** 0.7 * 20, 40)
            ax.scatter(row["theoretical_share"], row["observed_share"],
                       s=size, c=color, alpha=0.8, edgecolors="#333",
                       linewidths=0.7, zorder=3)

            label = row["Energy_Subsector"]
            if len(label) > 25:
                label = label[:22] + "..."
            fr = row["friction_ratio"]
            ax.annotate(
                f"{label}\nF={fr:.2f}",
                xy=(row["theoretical_share"], row["observed_share"]),
                xytext=(8, 4), textcoords="offset points",
                fontsize=6.5, va="bottom", ha="left",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color,
                          alpha=0.85, lw=0.6),
            )

        ax.set_xlabel("Theoretical Share (GenOE×Readiness) %", fontsize=9)
        ax.set_ylabel("Observed Share (Claude AI Usage) %", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.set_xlim(0.01, 200)
        ax.set_ylim(0.01, 200)
        ax.grid(True, ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # Region labels
        ax.text(0.08, 0.92, "Over-adopted\n(low friction)",
                transform=ax.transAxes, fontsize=8, color="#666",
                fontstyle="italic", ha="left", va="top")
        ax.text(0.92, 0.08, "Under-adopted\n(high friction)",
                transform=ax.transAxes, fontsize=8, color="#666",
                fontstyle="italic", ha="right", va="bottom")

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
               markeredgecolor="#333", markersize=10, label=lbl)
        for lbl, c in [("Avoid", COLOR_MAP["Avoid"]),
                        ("Enable", COLOR_MAP["Enable"]),
                        ("Rebound", COLOR_MAP["Rebound"])]
    ]
    handles.append(Line2D([0], [0], ls="--", color="k", alpha=0.4,
                          label="No friction line"))
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=10,
               bbox_to_anchor=(0.5, -0.02))

    fig.suptitle("Two-Regime Adoption Model: Observed vs Theoretical Usage Share\n"
                 "Theoretical = GenOE 10yr Exposure × METR Readiness | "
                 "F = friction ratio",
                 fontsize=12, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_01_observed_vs_theoretical.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig02_friction_bar(all_regimes):
    """Horizontal bar: friction ratios by subsector, log x-axis."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    for ax, geo in zip(axes.flat, GEOS):
        rd = all_regimes[geo].sort_values("friction_ratio")
        if rd.empty:
            continue

        colors = [COLOR_MAP.get(r, "#888") for r in rd["ARE_dominant"]]
        bars = ax.barh(rd["Energy_Subsector"], rd["friction_ratio"],
                       color=colors, edgecolor="#333", linewidth=0.5, alpha=0.85)

        ax.axvline(1.0, color="k", ls="--", lw=1, alpha=0.5)
        ax.set_xscale("log")

        for bar, (_, row) in zip(bars, rd.iterrows()):
            fr = row["friction_ratio"]
            ax.text(fr * 1.08, bar.get_y() + bar.get_height() / 2,
                    f"{fr:.2f}", va="center", ha="left", fontsize=8)

        ax.set_xlabel("Friction Ratio — log scale (Observed / Theoretical)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.grid(True, axis="x", ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle("Adoption Friction by Energy Subsector (GenOE-based Theoretical)\n"
                 ">1 = over-adopted vs capability, <1 = under-adopted (barriers dominate)",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_02_friction_ratios.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig03_scenario_trajectories(task_df, all_regimes):
    """Subsector usage share trajectories as α goes 0→1, log y-axis."""
    alphas = np.linspace(0, 1, 51)
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    for ax, geo in zip(axes.flat, GEOS):
        rd = all_regimes[geo]
        if rd.empty:
            continue

        ax.set_yscale("log")

        for _, row in rd.iterrows():
            shares = np.array([(1 - a) * row["observed_share"] + a * row["theoretical_share"]
                               for a in alphas])
            shares = np.clip(shares, 0.001, None)
            color = COLOR_MAP.get(row["ARE_dominant"], "#888")
            label = row["Energy_Subsector"]
            if len(label) > 28:
                label = label[:25] + "..."
            lw = 2.5 if row["observed_share"] > 1 else 1.2
            ax.plot(alphas, shares, color=color, lw=lw, alpha=0.85)

            # Label at α=1 end
            ax.text(1.02, shares[-1], label, fontsize=6, va="center",
                    color=color, fontweight="bold", clip_on=False)

        ax.set_xlabel("Adoption Parameter α\n(0 = Today's Usage, 1 = GenOE×Readiness Future)",
                       fontsize=9)
        ax.set_ylabel("Usage Share % (log)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 1)
        ax.grid(True, ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.axvline(0, color="#d62728", ls="-", lw=0.8, alpha=0.3)
        ax.axvline(1, color="#1f77b4", ls="-", lw=0.8, alpha=0.3)
        ylims = ax.get_ylim()
        ax.text(0.02, ylims[1] * 0.7, "Today", fontsize=8,
                color="#d62728", va="top", fontstyle="italic")
        ax.text(0.95, ylims[1] * 0.7, "Future", fontsize=8,
                color="#1f77b4", va="top", ha="right", fontstyle="italic")

    fig.suptitle("Adoption Scenario Trajectories: Subsector Usage Share vs α\n"
                 "Log scale reveals shifts in smaller subsectors as barriers fall",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_03_scenario_trajectories.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig04_are_composition_shift(task_df):
    """
    Stacked area: ARE composition as α goes 0→1 per geo.
    Fixed annotation positioning.
    """
    alphas = np.linspace(0, 1, 51)
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    for ax, geo in zip(axes.flat, GEOS):
        avoid_vals, rebound_vals, enable_vals = [], [], []

        for a in alphas:
            comp = compute_are_at_alpha(task_df, geo, a)
            avoid_vals.append(comp.get("Avoid", 0))
            rebound_vals.append(comp.get("Rebound", 0))
            enable_vals.append(comp.get("Enable", 0))

        ax.stackplot(alphas,
                     avoid_vals, rebound_vals, enable_vals,
                     labels=["Avoid", "Rebound", "Enable"],
                     colors=[COLOR_MAP["Avoid"], COLOR_MAP["Rebound"],
                             COLOR_MAP["Enable"]],
                     alpha=0.8)

        ax.set_xlabel("Adoption Parameter α (0=Today → 1=GenOE Future)", fontsize=9)
        ax.set_ylabel("ARE Composition %", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 100)
        ax.grid(True, ls=":", alpha=0.2)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # Today annotation (top-left in axes coords)
        today_txt = (f"Today (α=0): A={avoid_vals[0]:.1f}%  "
                     f"R={rebound_vals[0]:.1f}%  E={enable_vals[0]:.1f}%")
        future_txt = (f"Future (α=1): A={avoid_vals[-1]:.1f}%  "
                      f"R={rebound_vals[-1]:.1f}%  E={enable_vals[-1]:.1f}%")
        ax.text(0.03, 0.97, today_txt, transform=ax.transAxes, fontsize=7,
                color="white", fontweight="bold", va="top",
                bbox=dict(fc="#333", alpha=0.7, boxstyle="round,pad=0.3"))
        ax.text(0.97, 0.97, future_txt, transform=ax.transAxes, fontsize=7,
                color="white", fontweight="bold", va="top", ha="right",
                bbox=dict(fc="#333", alpha=0.7, boxstyle="round,pad=0.3"))

        # Arrows showing direction of change
        for cat, v0, v1, ypos in [
            ("Avoid", avoid_vals[0], avoid_vals[-1], 0.15),
            ("Rebound", rebound_vals[0], rebound_vals[-1], 0.08),
            ("Enable", enable_vals[0], enable_vals[-1], 0.03),
        ]:
            delta = v1 - v0
            arrow = "↑" if delta > 0.5 else ("↓" if delta < -0.5 else "→")
            ax.text(0.5, ypos, f"{cat}: {delta:+.1f}pp {arrow}",
                    transform=ax.transAxes, fontsize=8, ha="center",
                    color=COLOR_MAP[cat], fontweight="bold",
                    bbox=dict(fc="white", ec=COLOR_MAP[cat], alpha=0.9,
                              boxstyle="round,pad=0.2", lw=0.8))

        ax.legend(loc="center right", fontsize=8, framealpha=0.9)

    fig.suptitle("ARE Composition Shift Under Adoption Scenarios\n"
                 "How Avoid/Rebound/Enable balance changes from today to GenOE future",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_04_are_shift.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig05_energy_exposure_scenarios(task_df, energy_sub_df):
    """Energy exposure under α scenarios, log y-axis."""
    alphas_show = [0.0, 0.25, 0.5, 0.75, 1.0]
    alpha_labels = ["α=0 (Today)", "α=0.25", "α=0.5", "α=0.75", "α=1.0 (Future)"]
    alpha_colors = plt.get_cmap("RdYlBu_r")(np.linspace(0.15, 0.85, len(alphas_show)))

    fig, axes = plt.subplots(2, 2, figsize=(18, 14))

    for ax, geo in zip(axes.flat, GEOS):
        results = {}
        for a in alphas_show:
            ei = compute_energy_impact_at_alpha(task_df, energy_sub_df, geo, a)
            if ei.empty:
                continue
            for _, row in ei.iterrows():
                sub = row["Energy_Subsector"]
                results.setdefault(sub, []).append(row["energy_exposure"])

        if not results:
            continue

        subsectors = sorted(results.keys(),
                            key=lambda s: max(results.get(s, [0])),
                            reverse=True)
        subsectors = [s for s in subsectors if max(results.get(s, [0])) > 0.0005][:10]

        x = np.arange(len(subsectors))
        width = 0.15

        for i, (a, label, color) in enumerate(zip(alphas_show, alpha_labels, alpha_colors)):
            vals = [results.get(s, [0] * len(alphas_show))[i]
                    if len(results.get(s, [])) > i else 0
                    for s in subsectors]
            offset = (i - len(alphas_show) / 2 + 0.5) * width
            ax.bar(x + offset, vals, width * 0.9, color=color,
                   edgecolor="#333", linewidth=0.4, label=label, alpha=0.85)

        ax.set_yscale("log")
        short_labels = [s[:20] + "..." if len(s) > 20 else s for s in subsectors]
        ax.set_xticks(x)
        ax.set_xticklabels(short_labels, rotation=35, ha="right", fontsize=7.5)
        ax.set_ylabel("Energy Exposure (Usage×Quads) — log", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.grid(True, axis="y", ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0, 0].legend(fontsize=7, loc="upper right", ncol=2)
    fig.suptitle("Energy Exposure Under Adoption Scenarios (log scale)\n"
                 "Usage Share × Energy Intensity at different α stages",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_05_energy_exposure.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig06_constraint_decomposition(all_regimes):
    """Scatter: constraint scores vs friction ratio, log y-axis."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 7))
    constraint_cols = [("mean_reg", "Regulatory (reg)"),
                       ("mean_judg", "Judgment"),
                       ("mean_digi", "Digital (digi)")]

    for ax, (col, label) in zip(axes, constraint_cols):
        ax.set_yscale("log")
        for geo in GEOS:
            rd = all_regimes[geo]
            if rd.empty:
                continue
            sig = rd[rd["n_tasks"] >= 3]
            ax.scatter(sig[col], sig["friction_ratio"],
                       s=sig["n_tasks"] * 2.5, c=GEO_COLORS[geo],
                       alpha=0.7, edgecolors="#333", linewidths=0.5,
                       label=GEO_LABELS[geo])

            for _, row in sig.iterrows():
                name = row["Energy_Subsector"]
                if len(name) > 18:
                    name = name[:15] + "..."
                ax.annotate(name, xy=(row[col], row["friction_ratio"]),
                            fontsize=5.5, alpha=0.7, xytext=(3, 3),
                            textcoords="offset points")

        ax.axhline(1.0, color="k", ls="--", lw=0.8, alpha=0.4)
        ax.set_xlabel(f"Mean {label} Score", fontsize=10)
        ax.set_ylabel("Friction Ratio (log)", fontsize=10)
        ax.set_title(f"Friction vs {label}", fontsize=11, fontweight="bold")
        ax.grid(True, ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].legend(fontsize=8, loc="best")
    fig.suptitle("Constraint Decomposition of Adoption Friction\n"
                 "Which barriers explain the gap between observed and GenOE-theoretical adoption?",
                 fontsize=13, fontweight="bold", y=1.05)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_06_constraint_decomposition.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig07_metr_timeline_scenarios(task_df, energy_sub_df):
    """
    METR benchmark timeline → adoption α → ARE composition.
    Panel A: h50/h80 growth with implied α (log y for horizons).
    Panel B: ARE composition evolution along capability trajectory (US).
    """
    bench_path = PROJ_DATA / "benchmark_results_1_1.yaml"
    if not bench_path.exists():
        print(f"  Skipping fig07: {bench_path} not found")
        return

    with open(bench_path) as f:
        benchmarks = yaml.safe_load(f)

    results = benchmarks.get("results", {})

    timeline = []
    for key, val in results.items():
        rd = str(val.get("release_date", ""))
        if not rd or rd < "2023-01-01":
            continue
        metrics = val.get("metrics", {})
        h50 = metrics.get("p50_horizon_length", {}).get("estimate", 0)
        h80 = metrics.get("p80_horizon_length", {}).get("estimate", 0)
        if h50 > 0:
            timeline.append({
                "model": key.replace("_inspect", "").replace("_", " ").title(),
                "date": pd.Timestamp(rd),
                "h50": h50,
                "h80": h80,
            })

    if not timeline:
        return

    tl = pd.DataFrame(timeline).sort_values("date")

    # Map h50 to α via log scale (capability grows exponentially)
    log_h50 = np.log10(tl["h50"])
    log_min, log_max = log_h50.min(), log_h50.max()
    tl["alpha"] = ((log_h50 - log_min) / (log_max - log_min)).clip(0, 1)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 13), height_ratios=[1, 1.2])

    # Panel A
    ax1b = ax1.twinx()
    ax1.plot(tl["date"], tl["h50"], "o-", color="#1f77b4", lw=2, markersize=6,
             label="h50 (minutes)")
    ax1.plot(tl["date"], tl["h80"], "s--", color="#ff7f0e", lw=1.5, markersize=5,
             label="h80 (minutes)")
    ax1b.plot(tl["date"], tl["alpha"], "D-", color="#2ca02c", lw=2, markersize=6,
              label="Implied α (log-mapped)")

    for _, row in tl.iterrows():
        name = row["model"]
        if len(name) > 22:
            name = name[:19] + "..."
        ax1.annotate(name, xy=(row["date"], row["h50"]),
                     xytext=(0, 12), textcoords="offset points",
                     fontsize=5.5, rotation=35, ha="left")

    ax1.set_yscale("log")
    ax1.set_ylabel("METR Horizon Length (minutes, log)", fontsize=10, color="#1f77b4")
    ax1b.set_ylabel("Implied Adoption α", fontsize=10, color="#2ca02c")
    ax1b.set_ylim(-0.05, 1.05)
    ax1.set_title("Panel A: METR Capability Growth → Adoption Scenario (α log-mapped from h50)",
                   fontsize=11, fontweight="bold")
    ax1.grid(True, ls=":", alpha=0.3, which="both")

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1b.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8)

    # Panel B: ARE composition using GenOE-based theoretical, US
    geo = "US"
    avoid_ts, rebound_ts, enable_ts = [], [], []
    for _, row in tl.iterrows():
        comp = compute_are_at_alpha(task_df, geo, row["alpha"])
        avoid_ts.append(comp.get("Avoid", 0))
        rebound_ts.append(comp.get("Rebound", 0))
        enable_ts.append(comp.get("Enable", 0))

    ax2.stackplot(tl["date"],
                  avoid_ts, rebound_ts, enable_ts,
                  labels=["Avoid", "Rebound", "Enable"],
                  colors=[COLOR_MAP["Avoid"], COLOR_MAP["Rebound"],
                          COLOR_MAP["Enable"]],
                  alpha=0.8)

    # Mark Nov 2025 AEI observation
    nov_date = pd.Timestamp("2025-11-01")
    ax2.axvline(nov_date, color="k", ls="--", lw=1.5, alpha=0.6)
    ax2.text(nov_date, 97, " AEI Nov '25\n observation",
             fontsize=8, fontweight="bold", va="top")

    # Annotate first and last ARE values
    ax2.text(tl["date"].iloc[0], 50,
             f"A={avoid_ts[0]:.0f}% R={rebound_ts[0]:.0f}% E={enable_ts[0]:.0f}%",
             fontsize=7, color="white", fontweight="bold",
             bbox=dict(fc="#333", alpha=0.6, boxstyle="round,pad=0.2"))
    ax2.text(tl["date"].iloc[-1], 50,
             f"A={avoid_ts[-1]:.0f}% R={rebound_ts[-1]:.0f}% E={enable_ts[-1]:.0f}%",
             fontsize=7, color="white", fontweight="bold", ha="right",
             bbox=dict(fc="#333", alpha=0.6, boxstyle="round,pad=0.2"))

    ax2.set_ylabel("ARE Composition % (US National)", fontsize=10)
    ax2.set_xlabel("Model Release Date (proxy for capability)", fontsize=10)
    ax2.set_title("Panel B: ARE Composition Evolution Along Capability Trajectory (US)\n"
                   "Theoretical future = GenOE 10yr × Readiness",
                   fontsize=11, fontweight="bold")
    ax2.set_ylim(0, 100)
    ax2.legend(loc="upper right", fontsize=9)
    ax2.grid(True, ls=":", alpha=0.2)

    fig.suptitle("METR Benchmark Timeline → Adoption Scenario → ARE Energy Impact\n"
                 "GenOE 10yr exposure as theoretical future reference",
                 fontsize=14, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_07_metr_timeline.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig08_genoe_domain_comparison(task_df):
    """
    Domain-level: observed usage vs GenOE 10yr exposure.
    Shows which domains are over/under-adopted relative to expert forecasts.
    """
    # Use US national for broadest coverage
    g = task_df[task_df["geo"] == "US"].copy()
    if g.empty:
        return

    dom = g.groupby("Domain").agg(
        observed_share=("usage_pct_norm", "sum"),
        mean_genoe=("genoe_10yr", "first"),
        mean_readiness=("horizon_readiness_score", "mean"),
        n_tasks=("Task", "count"),
        pct_avoid=("ARE_Category", lambda x: (x == "Avoid").mean() * 100),
        pct_enable=("ARE_Category", lambda x: (x == "Enable").mean() * 100),
        pct_rebound=("ARE_Category", lambda x: (x == "Rebound").mean() * 100),
    ).reset_index()

    # Dominant ARE
    def dom_are(row):
        if row["pct_enable"] >= 35:
            return "Enable"
        return "Avoid" if row["pct_avoid"] >= row["pct_rebound"] else "Rebound"
    dom["ARE_dominant"] = dom.apply(dom_are, axis=1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 9))

    # Panel A: scatter observed vs GenOE
    ax1.set_xscale("log")
    ax1.set_yscale("log")

    for _, row in dom.iterrows():
        color = COLOR_MAP.get(row["ARE_dominant"], "#888")
        size = max(row["n_tasks"] ** 0.6 * 15, 25)
        ax1.scatter(row["mean_genoe"] * 100, row["observed_share"],
                    s=size, c=color, alpha=0.8, edgecolors="#333", linewidths=0.6)

        label = row["Domain"]
        if len(label) > 22:
            label = label[:19] + "..."
        ax1.annotate(label, xy=(row["mean_genoe"] * 100, row["observed_share"]),
                     xytext=(6, 3), textcoords="offset points", fontsize=6,
                     bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=color,
                               alpha=0.8, lw=0.5))

    ax1.set_xlabel("GenOE 10yr Exposure % (expert forecast)", fontsize=10)
    ax1.set_ylabel("Observed Claude AI Usage Share % (Nov 2025)", fontsize=10)
    ax1.set_title("Panel A: Domain Usage vs GenOE Forecast (US National)",
                   fontsize=11, fontweight="bold")
    ax1.grid(True, ls=":", alpha=0.3, which="both")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: sorted horizontal bars — observed vs GenOE normalized
    dom_sorted = dom.sort_values("observed_share")
    # Normalize GenOE to share basis for comparison
    genoe_total = (dom["mean_genoe"] * dom["n_tasks"]).sum()
    dom_sorted["genoe_share"] = (dom_sorted["mean_genoe"] * dom_sorted["n_tasks"]) / genoe_total * 100

    y_pos = np.arange(len(dom_sorted))
    bar_h = 0.35

    colors_obs = [COLOR_MAP.get(r, "#888") for r in dom_sorted["ARE_dominant"]]
    ax2.barh(y_pos - bar_h / 2, dom_sorted["observed_share"], bar_h,
             color=colors_obs, alpha=0.8, edgecolor="#333", linewidth=0.4,
             label="Observed (Claude AI)")
    ax2.barh(y_pos + bar_h / 2, dom_sorted["genoe_share"], bar_h,
             color="#aaa", alpha=0.6, edgecolor="#555", linewidth=0.4,
             label="Theoretical (GenOE-weighted)")

    ax2.set_xscale("log")
    ax2.set_yticks(y_pos)
    short_doms = [d[:25] + "..." if len(d) > 25 else d for d in dom_sorted["Domain"]]
    ax2.set_yticklabels(short_doms, fontsize=7)
    ax2.set_xlabel("Usage Share % (log)", fontsize=10)
    ax2.set_title("Panel B: Observed vs GenOE-Theoretical Share by Domain",
                   fontsize=11, fontweight="bold")
    ax2.legend(fontsize=9, loc="lower right")
    ax2.grid(True, axis="x", ls=":", alpha=0.3, which="both")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
               markeredgecolor="#333", markersize=9, label=lbl)
        for lbl, c in [("Avoid", COLOR_MAP["Avoid"]),
                        ("Enable", COLOR_MAP["Enable"]),
                        ("Rebound", COLOR_MAP["Rebound"])]
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10,
               bbox_to_anchor=(0.5, -0.03))

    fig.suptitle("Domain-Level: Observed AI Usage vs GenOE 10yr Expert Forecast (US)\n"
                 "Gap reveals adoption friction per domain",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_adoption_08_genoe_domain.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def save_regime_data(all_regimes):
    """Save computed regime data for downstream use."""
    frames = []
    for geo, rd in all_regimes.items():
        if not rd.empty:
            frames.append(rd)
    if frames:
        out = pd.concat(frames, ignore_index=True)
        out.to_csv(GRAD_DATA / "two_regime_adoption.csv", index=False)
        print(f"Saved two_regime_adoption.csv ({len(out)} rows)")


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    print("Loading data...")
    task_df = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")
    energy_sub_df = pd.read_csv(GRAD_DATA / "geo_energy_subsectors.csv")

    # Attach GenOE exposure
    genoe_map = load_genoe_by_domain()
    task_df = attach_genoe(task_df, genoe_map)
    print(f"  GenOE 10yr mapped for {(task_df['genoe_10yr'] > 0).sum()}/{len(task_df)} task rows")

    print("\nComputing two-regime distributions (GenOE-based theoretical)...")
    all_regimes = {}
    for geo in GEOS:
        rd = compute_regime_distributions(task_df, geo)
        all_regimes[geo] = rd
        if not rd.empty:
            print(f"\n  {GEO_LABELS[geo]}:")
            for _, row in rd.iterrows():
                fr = row["friction_ratio"]
                arrow = "▲" if fr > 1.1 else ("▼" if fr < 0.9 else "≈")
                print(f"    {row['Energy_Subsector']:35s} "
                      f"obs={row['observed_share']:5.1f}% "
                      f"theo={row['theoretical_share']:5.1f}% "
                      f"genoe={row['mean_genoe']:.2f} "
                      f"F={fr:.2f} {arrow}")

    save_regime_data(all_regimes)

    print("\n--- Generating figures ---")
    fig01_observed_vs_theoretical(all_regimes)
    fig02_friction_bar(all_regimes)
    fig03_scenario_trajectories(task_df, all_regimes)
    fig04_are_composition_shift(task_df)
    fig05_energy_exposure_scenarios(task_df, energy_sub_df)
    fig06_constraint_decomposition(all_regimes)
    fig07_metr_timeline_scenarios(task_df, energy_sub_df)
    fig08_genoe_domain_comparison(task_df)

    print("\nDone.")


if __name__ == "__main__":
    main()
