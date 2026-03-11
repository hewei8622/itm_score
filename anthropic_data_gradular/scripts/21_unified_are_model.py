#!/usr/bin/env python3
"""
21_unified_are_model.py — Unified METR+ARE Two-Regime Model
=============================================================
Complete pipeline:
  1. Load tasks with deployment features (digi, reg, judgment, duration)
     and demand features (demand_bound, demand_elasticity)
  2. Derive ARE from demand features:
       open → Enable, bounded+inelastic → Avoid, bounded+elastic → Rebound
  3. Compute readiness with METR-locked h50/h80, fitted β + penalty weights
  4. Apply readiness thresholds → Adoptable vs Non-adoptable
  5. Fit two regimes: observed (Claude AI) and theoretical (Eloundou)
  6. Generate figures

METR parameters (fixed): h50, h80, cap_enable=0.50, cap_avoid=0.80
Fitted parameters: β, w_phys, w_fric, w_judg (4 total, per regime)
Sensitivity parameters: T_enable, T_nonable (adoption thresholds)
"""
from __future__ import annotations

import os, sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.lines import Line2D
from scipy.optimize import differential_evolution
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
GRAD_FIGS = GRAD_ROOT / "figures"
BUNDLE = GRAD_ROOT / "labor_market_plot_data_bundle"
PROJ_ROOT = GRAD_ROOT.parent
PROJ_DATA = PROJ_ROOT / "data"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(PROJ_ROOT / "scripts"))
from score_demand_features_lib import score_demand_bound, score_demand_elasticity, classify_are_demand
from subsector_mapping import add_subsector_column

COLOR_MAP = {"Avoid": "#2ca02c", "Enable": "#1f77b4", "Rebound": "#d62728",
             "Non-adoptable": "#999999"}
GEO_COLORS = {"US-NY": "#1f77b4", "US-CA": "#ff7f0e", "GB": "#2ca02c", "US": "#d62728"}
GEO_LABELS = {"US-NY": "New York", "US-CA": "California",
              "GB": "United Kingdom", "US": "US National"}
GEOS = ["US-NY", "US-CA", "GB", "US"]

# ── METR Benchmarks (fixed) ──────────────────────────────────────────
# Claude Opus 4.6 (2026-02-05) — latest SOTA at time of analysis
METR_H50 = 870.027186   # minutes (~14.5 hours)
METR_H80 = 62.851039    # minutes (~1 hour)
CAP_ENABLE = 0.50
CAP_AVOID = 0.80

# ── Default thresholds (sensitivity parameters) ──────────────────────
T_ENABLE_DEFAULT = 40.0   # % readiness for Enable adoption
T_AVOID_DEFAULT = 70.0    # % readiness for Avoid adoption
T_REBOUND_DEFAULT = 80.0  # % readiness for Rebound adoption

# ── Success probability model selection ────────────────────────────────
# "two_curve": original piecewise power-law (Enable uses h50/cap50, Non-Enable uses h80/cap80)
# "hill":      single continuous Hill function passing through (h80,0.80) and (h50,0.50)
PROB_MODEL = "hill"   # <-- change to "two_curve" to revert

# ── Fitting bounds ────────────────────────────────────────────────────
# For Hill, β is the direct exponent (HILL_K≈0.528 = exact anchors)
if PROB_MODEL == "hill":
    BOUNDS = [
        (0.2, 2.0),   # beta (direct exponent; 0.528 = anchor-exact)
        (0.0, 2.0),   # w_phys
        (0.0, 3.0),   # w_fric
        (0.0, 3.0),   # w_judg
    ]
else:
    BOUNDS = [
        (0.2, 3.0),   # beta (power-law exponent)
        (0.0, 2.0),   # w_phys
        (0.0, 3.0),   # w_fric
        (0.0, 3.0),   # w_judg
    ]

# Pre-compute Hill exponent from the two METR anchor points:
#   P(D) = 1 / (1 + (D / h50)^k)  where k = ln(0.25) / ln(h80/h50)
HILL_K = np.log(0.25) / np.log(METR_H80 / METR_H50)


# ═══════════════════════════════════════════════════════════════════════
# Model Functions
# ═══════════════════════════════════════════════════════════════════════

def success_prob_two_curve(duration, is_enable, beta):
    """Two-curve piecewise power-law: P = cap × min(1, (h/D)^β)."""
    d = np.maximum(duration, 1e-3)
    cap = np.where(is_enable, CAP_ENABLE, CAP_AVOID)
    h = np.where(is_enable, METR_H50, METR_H80)
    return cap * np.minimum(1.0, (h / d) ** beta)


def success_prob_hill(duration, beta):
    """Continuous Hill function: P = 1 / (1 + (D / h50)^β).

    β is the direct exponent (not multiplied by k).
    β = HILL_K ≈ 0.528 reproduces both METR anchor points exactly.
    β > HILL_K → steeper; β < HILL_K → flatter.
    """
    d = np.maximum(duration, 1e-3)
    return 1.0 / (1.0 + (d / METR_H50) ** beta)


def success_prob(duration, is_enable, beta):
    """Dispatch to selected model."""
    if PROB_MODEL == "hill":
        return success_prob_hill(duration, beta)
    return success_prob_two_curve(duration, is_enable, beta)


def penalty_multiplier(digi, reg, judg, w_phys, w_fric, w_judg):
    """Combined penalty from 3 constraint channels."""
    digital_factor = np.clip(digi / 2.0 + 0.1, 0, 1)
    m_p = 1.0 - (1.0 - digital_factor) * w_phys
    m_r = 1.0 - (reg / 2.0) * w_fric
    m_j = 1.0 - (judg / 2.0) * w_judg
    return np.clip(m_p * m_r * m_j, 0.01, 1.0)


def readiness_score_raw(duration, is_enable, beta):
    """Non-penalised readiness score (0-100) — duration + METR only."""
    P = success_prob(duration, is_enable, beta)
    return np.minimum(P * 100.0, 100.0)


def readiness_score(duration, digi, reg, judg, is_enable, beta, w_phys, w_fric, w_judg):
    """Penalized readiness score (0-100)."""
    P = success_prob(duration, is_enable, beta)
    M = penalty_multiplier(digi, reg, judg, w_phys, w_fric, w_judg)
    return np.minimum(P * 100.0, 100.0) * M


def classify_adoptability(readiness, are_demand, t_enable, t_avoid, t_rebound):
    """Apply readiness thresholds to get final ARE with adoptability."""
    result = np.full(len(readiness), "Non-adoptable", dtype=object)
    for i in range(len(readiness)):
        if are_demand[i] == "Enable":
            if readiness[i] >= t_enable:
                result[i] = "Enable"
        elif are_demand[i] == "Avoid":
            if readiness[i] >= t_avoid:
                result[i] = "Avoid"
        elif are_demand[i] == "Rebound":
            if readiness[i] >= t_rebound:
                result[i] = "Rebound"
    return result


# ═══════════════════════════════════════════════════════════════════════
# Fitting
# ═══════════════════════════════════════════════════════════════════════

def build_eloundou_domain_map(task_scored_path):
    """Build domain → Eloundou gpt4_gamma mapping via O*NET occupation codes."""
    # Our task data has onet_soc_codes → Domain mapping
    tasks = pd.read_csv(task_scored_path)
    occ_domain = {}
    for _, row in tasks.iterrows():
        for code in str(row["onet_soc_codes"]).split(";"):
            code = code.strip()
            if code and code != "nan":
                occ_domain.setdefault(code, set()).add(row["Domain"])

    # Eloundou task-level: aggregate gpt4_gamma by occupation
    elt = pd.read_csv(BUNDLE / "eloundou_2023_task_level_official_clean.csv")
    el_occ = elt.groupby("onet_soc_code")["gpt4_gamma_E1_plus_E2_derived"].mean().reset_index()
    el_occ.columns = ["occ_code", "eloundou_gamma"]

    # Map each occ to domain (take first alphabetically if multiple)
    el_occ["Domain"] = el_occ["occ_code"].map(
        lambda c: sorted(occ_domain.get(c, {"Unknown"}))[0])

    # Aggregate to domain level
    dom_gamma = el_occ.groupby("Domain")["eloundou_gamma"].mean().to_dict()
    return dom_gamma


def prepare_domain_data(task_df, eloundou_map, geo):
    """Aggregate task-level data to domain level."""
    g = task_df[task_df["geo"] == geo].copy()
    g["eloundou_gamma"] = g["Domain"].map(eloundou_map).fillna(0.30)

    dom = g.groupby("Domain").agg(
        usage_share=("usage_pct_norm", "sum"),
        mean_duration=("duration_min_median", "mean"),
        mean_digi=("digi", "mean"),
        mean_reg=("reg", "mean"),
        mean_judg=("judgment", "mean"),
        eloundou=("eloundou_gamma", "first"),
        n_tasks=("Task", "count"),
        pct_enable=("ARE_demand", lambda x: (x == "Enable").mean()),
    ).reset_index()

    dom["is_enable"] = dom["pct_enable"] > 0.5
    dom["target_obs"] = dom["usage_share"] / dom["usage_share"].sum()
    # Eloundou target: absolute mean exposure per domain (0–1)
    dom["target_eloundou"] = dom["eloundou"]
    return dom


def model_predict_domain(params, dom):
    """Predict domain-level usage share (relative distribution, sums to 1)."""
    beta, w_p, w_f, w_j = params
    P = success_prob(dom["mean_duration"].values, dom["is_enable"].values, beta)
    M = penalty_multiplier(dom["mean_digi"].values, dom["mean_reg"].values,
                           dom["mean_judg"].values, w_p, w_f, w_j)
    scores = P * M * dom["n_tasks"].values
    return scores / scores.sum()


def model_predict_domain_absolute(params, dom):
    """Predict domain-level absolute exposure (0–1 per domain).

    P(D) × M gives per-task success×penalty ∈ [0,1], interpreted as
    the fraction of tasks in that domain that the model predicts are
    AI-exposed.  No n_tasks weighting, no normalisation.
    """
    beta, w_p, w_f, w_j = params
    P = success_prob(dom["mean_duration"].values, dom["is_enable"].values, beta)
    M = penalty_multiplier(dom["mean_digi"].values, dom["mean_reg"].values,
                           dom["mean_judg"].values, w_p, w_f, w_j)
    return P * M   # 0–1 per domain


def fit_regime(dom, target_col, seed=42, mode="relative"):
    """Fit β + 3 penalty weights to a target.

    mode="relative" — target is a distribution (sums to 1), KL divergence loss.
    mode="absolute" — target is absolute exposure (0–1 per domain), MSE loss.
    """
    target = dom[target_col].values

    if mode == "absolute":
        def objective(params):
            pred = model_predict_domain_absolute(params, dom)
            return np.mean((pred - target) ** 2)

        result = differential_evolution(objective, BOUNDS, seed=seed,
                                         maxiter=2000, tol=1e-12, polish=True)
        pred = model_predict_domain_absolute(result.x, dom)
        rho, _ = spearmanr(pred, target)
        fit_metric = float(result.fun)  # MSE
    else:
        def objective(params):
            pred = model_predict_domain(params, dom)
            pred = np.clip(pred, 1e-10, None)
            target_c = np.clip(target, 1e-10, None)
            return np.sum(target_c * np.log(target_c / pred))

        result = differential_evolution(objective, BOUNDS, seed=seed,
                                         maxiter=2000, tol=1e-12, polish=True)
        pred = model_predict_domain(result.x, dom)
        rho, _ = spearmanr(pred, target)
        fit_metric = float(result.fun)  # KL

    params = {"beta": result.x[0], "w_phys": result.x[1],
              "w_fric": result.x[2], "w_judg": result.x[3]}
    return params, fit_metric, rho, pred


# ═══════════════════════════════════════════════════════════════════════
# Build geo task data with new ARE
# ═══════════════════════════════════════════════════════════════════════

def rebuild_geo_task_data(task_readiness_path, demand_features_path):
    """Merge demand features into geo task readiness data."""
    task_df = pd.read_csv(task_readiness_path)
    demand_df = pd.read_csv(demand_features_path)

    # Build lookup: (Domain, Task) → demand features
    demand_lookup = {}
    for _, row in demand_df.iterrows():
        key = (row["Domain"], row["Task"])
        demand_lookup[key] = {
            "demand_bound": row["demand_bound"],
            "demand_elasticity": row["demand_elasticity"],
            "ARE_demand": row["ARE_demand"],
        }

    # Attach to geo task data
    bounds, elasts, ares = [], [], []
    for _, row in task_df.iterrows():
        key = (row["Domain"], row["Task"])
        if key in demand_lookup:
            d = demand_lookup[key]
            bounds.append(d["demand_bound"])
            elasts.append(d["demand_elasticity"])
            ares.append(d["ARE_demand"])
        else:
            # Score on the fly
            b = score_demand_bound(row["Task"], row["Domain"])
            e = score_demand_elasticity(row["Task"], row["Domain"])
            bounds.append(b)
            elasts.append(e)
            ares.append(classify_are_demand(b, e))

    task_df["demand_bound"] = bounds
    task_df["demand_elasticity"] = elasts
    task_df["ARE_demand"] = ares
    return task_df


# ═══════════════════════════════════════════════════════════════════════
# Visualization Functions
# ═══════════════════════════════════════════════════════════════════════

def fig01_are_distribution(task_df):
    """ARE distribution by demand features, all geos."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))

    for ax, geo in zip(axes.flat, GEOS):
        g = task_df[task_df["geo"] == geo]

        # Count by ARE_demand
        counts = g["ARE_demand"].value_counts()
        cats = ["Enable", "Avoid", "Rebound"]
        vals = [counts.get(c, 0) for c in cats]
        colors = [COLOR_MAP[c] for c in cats]

        bars = ax.bar(cats, vals, color=colors, edgecolor="#333", linewidth=0.5, alpha=0.85)
        for bar, v in zip(bars, vals):
            pct = v / len(g) * 100
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                    f"{v}\n({pct:.0f}%)", ha="center", fontsize=9)

        ax.set_ylabel("Number of Tasks", fontsize=10)
        ax.set_title(f"{GEO_LABELS[geo]} (n={len(g)})", fontsize=11, fontweight="bold")
        ax.grid(True, axis="y", ls=":", alpha=0.3)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle("ARE Classification from Demand Features\n"
                 "open→Enable | bounded+inelastic→Avoid | bounded+elastic→Rebound",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_01_are_distribution.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig02_fitted_params(all_fits):
    """Compare fitted parameters across regimes and geos."""
    param_names = ["beta", "w_phys", "w_fric", "w_judg"]
    param_labels = ["Decay β", "w_phys\n(Physical)", "w_fric\n(Regulatory)", "w_judg\n(Judgment)"]

    fig, axes = plt.subplots(1, 4, figsize=(20, 6))

    for ax, pname, plabel in zip(axes, param_names, param_labels):
        x_pos = []
        x_lab = []
        vals = []
        colors = []
        hatches = []
        pos = 0

        for geo in GEOS:
            if geo not in all_fits:
                continue
            # Observed
            x_pos.append(pos)
            x_lab.append(f"{GEO_LABELS[geo][:6]}\nObs")
            vals.append(all_fits[geo]["observed"]["params"][pname])
            colors.append(GEO_COLORS[geo])
            hatches.append("")
            pos += 0.7

            # Eloundou
            x_pos.append(pos)
            x_lab.append(f"{GEO_LABELS[geo][:6]}\nEloundou")
            vals.append(all_fits[geo]["eloundou"]["params"][pname])
            colors.append(GEO_COLORS[geo])
            hatches.append("//")
            pos += 1.3

        bars = ax.bar(x_pos, vals, width=0.55, color=colors,
                       edgecolor="#333", linewidth=0.5, alpha=0.85)
        for b, h in zip(bars, hatches):
            if h:
                b.set_hatch(h)
                b.set_alpha(0.6)

        ax.set_xticks(x_pos)
        ax.set_xticklabels(x_lab, fontsize=6)
        ax.set_title(plabel, fontsize=11, fontweight="bold")
        ax.grid(True, axis="y", ls=":", alpha=0.3)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Fixed params annotation
    axes[0].axhline(1.0, color="k", ls="--", lw=0.8, alpha=0.3)
    axes[0].text(0.5, 0.95, f"METR fixed: h50={METR_H50:.1f}min h80={METR_H80:.1f}min",
                 transform=axes[0].transAxes, fontsize=7, ha="center", va="top",
                 bbox=dict(fc="lightyellow", ec="#ccc", boxstyle="round,pad=0.3"))

    fig.suptitle("Fitted Parameters: Observed (Today) vs Eloundou (Theoretical Ceiling)\n"
                 "h50/h80 locked to METR | Only β + 3 penalty weights fitted",
                 fontsize=13, fontweight="bold", y=1.05)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_02_fitted_params.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig03_predicted_vs_actual(all_fits, all_dom):
    """Log-log fit quality scatter."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 14))

    for ax, geo in zip(axes.flat, GEOS):
        if geo not in all_fits:
            continue
        dom = all_dom[geo]
        ax.set_xscale("log")
        ax.set_yscale("log")

        pred_obs = all_fits[geo]["observed"]["pred"]
        ax.scatter(dom["target_obs"], pred_obs, s=dom["n_tasks"] * 1.5,
                   c=GEO_COLORS[geo], alpha=0.7, edgecolors="#333", linewidths=0.5,
                   label=f"Observed (ρ={all_fits[geo]['observed']['rho']:.2f})", zorder=3)

        pred_gen = all_fits[geo]["eloundou"]["pred"]
        # Eloundou is absolute (0–1), plot on secondary axes (top-right inset)
        ax_el = ax.inset_axes([0.55, 0.05, 0.42, 0.42])
        ax_el.scatter(dom["target_eloundou"], pred_gen, s=dom["n_tasks"] * 1.2,
                      c=GEO_COLORS[geo], alpha=0.5, marker="D", edgecolors="#333",
                      linewidths=0.5, zorder=3)
        el_lims = [0, 1.05]
        ax_el.plot(el_lims, el_lims, "k--", alpha=0.3, lw=1)
        ax_el.set_xlim(el_lims); ax_el.set_ylim(el_lims)
        ax_el.set_xlabel("Eloundou γ", fontsize=7)
        ax_el.set_ylabel("Predicted", fontsize=7)
        ax_el.set_title(f"Eloundou (ρ={all_fits[geo]['eloundou']['rho']:.2f})",
                        fontsize=7, fontweight="bold")
        ax_el.tick_params(labelsize=6)
        ax_el.grid(True, ls=":", alpha=0.3)

        for i, row in dom.iterrows():
            if row["target_obs"] > 0.03:
                name = row["Domain"][:18]
                ax.annotate(name, xy=(dom["target_obs"].iloc[i] if i < len(dom["target_obs"]) else 0.01,
                                      pred_obs[i] if i < len(pred_obs) else 0.01),
                            fontsize=5.5, xytext=(4, 3), textcoords="offset points", alpha=0.7)

        lims = [3e-4, 0.5]
        ax.plot(lims, lims, "k--", alpha=0.3, lw=1)
        ax.set_xlim(lims); ax.set_ylim(lims)
        ax.set_xlabel("Observed Target Share (log)", fontsize=9)
        ax.set_ylabel("Predicted Share (log)", fontsize=9)
        ax.set_title(GEO_LABELS[geo], fontsize=11, fontweight="bold")
        ax.legend(fontsize=8, loc="upper left")
        ax.grid(True, ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    fig.suptitle("Model Fit: Predicted vs Target Domain Share (METR-locked)\n"
                 "h50/h80 fixed from benchmarks, only β + penalty weights fitted",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_03_fit_quality.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def _compute_adoptability_cases(g, all_fits, geo):
    """Compute adoptability for 4 cases: 2 regimes × {penalised, raw}."""
    is_enable = (g["ARE_demand"] == "Enable").values
    cases = {}
    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        r_pen = readiness_score(
            g["duration_min_median"].values, g["digi"].values,
            g["reg"].values, g["judgment"].values,
            is_enable, p["beta"], p["w_phys"], p["w_fric"], p["w_judg"])
        r_raw = readiness_score_raw(
            g["duration_min_median"].values, is_enable, p["beta"])
        cases[f"{regime_key}_pen"] = classify_adoptability(
            r_pen, g["ARE_demand"].values, T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)
        cases[f"{regime_key}_raw"] = classify_adoptability(
            r_raw, g["ARE_demand"].values, T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)
    return cases


def fig04_adoptability_comparison(task_df, all_fits):
    """
    Show ARE+adoptability: 4 bars per category
    (observed-penalised, observed-raw, eloundou-penalised, eloundou-raw).
    """
    fig, axes = plt.subplots(2, 2, figsize=(18, 13))

    # (label, case_key, hatch, edgecolor_for_regime)
    # Penalised = solid fill, Non-penalised = hatched
    # Observed = dark edge, Eloundou = orange edge
    bar_configs = [
        ("Obs Pen",   "observed_pen",  "",    "#333333", 1.0),
        ("Obs Raw",   "observed_raw",  "///", "#333333", 0.45),
        ("El. Pen",   "eloundou_pen",  "",    "#ff7f0e", 1.0),
        ("El. Raw",   "eloundou_raw",  "///", "#ff7f0e", 0.45),
    ]
    cats = ["Enable", "Avoid", "Rebound", "Non-adoptable"]

    for ax, geo in zip(axes.flat, GEOS):
        g = task_df[task_df["geo"] == geo].copy()
        if geo not in all_fits:
            continue

        cases = _compute_adoptability_cases(g, all_fits, geo)

        x = np.arange(len(cats))
        n_bars = len(bar_configs)
        width = 0.8 / n_bars

        for i, (blabel, case_key, hatch, ec, fill_alpha) in enumerate(bar_configs):
            counts = pd.Series(cases[case_key]).value_counts()
            vals = [counts.get(c, 0) for c in cats]
            offset = (i - (n_bars - 1) / 2) * width
            colors = [COLOR_MAP[c] for c in cats]
            bars = ax.bar(x + offset, vals, width * 0.9, color=colors,
                          edgecolor=ec, linewidth=1.2 if ec == "#ff7f0e" else 0.6,
                          alpha=fill_alpha)
            for b in bars:
                b.set_hatch(hatch)
            for j, v in enumerate(vals):
                if v > 0:
                    ax.text(x[j] + offset, v + 1, str(v), ha="center",
                            fontsize=5.5, rotation=45)

        ax.set_xticks(x)
        ax.set_xticklabels(cats, fontsize=9)
        ax.set_ylabel("Number of Tasks", fontsize=10)
        ax.set_title(f"{GEO_LABELS[geo]} (n={len(g)})", fontsize=11, fontweight="bold")
        ax.grid(True, axis="y", ls=":", alpha=0.3)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Legend — two rows: ARE categories + encoding key
    legend_handles = []
    # Row 1: ARE categories
    for c in cats:
        legend_handles.append(
            plt.Rectangle((0, 0), 1, 1, fc=COLOR_MAP[c], ec="#333", lw=0.8, label=c))
    # Row 2: encoding
    legend_handles.append(
        plt.Rectangle((0, 0), 1, 1, fc="#aaa", ec="#333", lw=0.8,
                       label="Solid = Penalised"))
    legend_handles.append(
        plt.Rectangle((0, 0), 1, 1, fc="#aaa", ec="#333", lw=0.8, hatch="///",
                       alpha=0.45, label="Hatched = Non-penalised"))
    legend_handles.append(
        plt.Rectangle((0, 0), 1, 1, fc="#ccc", ec="#333333", lw=2.0,
                       label="Dark edge = Observed"))
    legend_handles.append(
        plt.Rectangle((0, 0), 1, 1, fc="#ccc", ec="#ff7f0e", lw=2.0,
                       label="Orange edge = Eloundou"))

    fig.legend(handles=legend_handles, loc="lower center", ncol=4, fontsize=9,
               bbox_to_anchor=(0.5, -0.06), frameon=True, fancybox=True,
               edgecolor="#ccc")

    fig.suptitle("Adoptability: Penalised vs Non-penalised × Observed vs Eloundou\n"
                 f"T_enable={T_ENABLE_DEFAULT}%, T_avoid={T_AVOID_DEFAULT}%, T_rebound={T_REBOUND_DEFAULT}%",
                 fontsize=12, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_04_adoptability.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def _sensitivity_sweep_panel(task_df, all_fits, h50_scale=1.0, suffix="", title_extra=""):
    """Sensitivity sweep helper: threshold sweeps at a given h50 scale."""
    geo = "US"
    if geo not in all_fits:
        return

    g = task_df[task_df["geo"] == geo].copy()
    is_enable = (g["ARE_demand"] == "Enable").values
    thresholds = np.arange(10, 95, 5)
    dur = g["duration_min_median"].values
    d = np.maximum(dur, 1e-3)
    h50_s = METR_H50 * h50_scale

    # Use HILL_K for capability scenarios — preserves METR anchor shape
    P = 1.0 / (1.0 + (d / h50_s) ** HILL_K)
    r_raw = np.minimum(P * 100.0, 100.0)

    # Pre-compute readiness for all 4 cases with scaled h50
    readiness_cases = {}
    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        M = penalty_multiplier(g["digi"].values, g["reg"].values,
                               g["judgment"].values,
                               p["w_phys"], p["w_fric"], p["w_judg"])
        readiness_cases[f"{regime_key}_pen"] = r_raw * M
        readiness_cases[f"{regime_key}_raw"] = r_raw

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    case_styles = [
        ("observed_pen",  "Obs Penalised",    "-",  "o", "#1f77b4"),
        ("observed_raw",  "Obs Raw",           "--", "s", "#1f77b4"),
        ("eloundou_pen",  "Eloundou Penalised", "-", "D", "#ff7f0e"),
        ("eloundou_raw",  "Eloundou Raw",      "--", "^", "#ff7f0e"),
    ]

    # Top-left: sweep T_enable → Enable count
    ax = axes[0, 0]
    for ckey, clabel, ls, mk, clr in case_styles:
        r = readiness_cases[ckey]
        counts = [(classify_adoptability(r, g["ARE_demand"].values,
                   t, T_AVOID_DEFAULT, T_REBOUND_DEFAULT) == "Enable").sum()
                  for t in thresholds]
        ax.plot(thresholds, counts, f"{mk}{ls}", color=clr, lw=2, ms=4, label=clabel)
    ax.axvline(T_ENABLE_DEFAULT, color="k", ls=":", lw=1, alpha=0.5)
    ax.set_xlabel("T_enable (%)")
    ax.set_ylabel("Adoptable Enable Tasks")
    ax.set_title("Enable: Sweep T_enable", fontweight="bold")
    ax.legend(fontsize=7); ax.grid(True, ls=":", alpha=0.3)

    # Top-right: sweep T_avoid → Avoid count
    ax = axes[0, 1]
    for ckey, clabel, ls, mk, clr in case_styles:
        r = readiness_cases[ckey]
        counts = [(classify_adoptability(r, g["ARE_demand"].values,
                   T_ENABLE_DEFAULT, t, T_REBOUND_DEFAULT) == "Avoid").sum()
                  for t in thresholds]
        ax.plot(thresholds, counts, f"{mk}{ls}", color=clr, lw=2, ms=4, label=clabel)
    ax.axvline(T_AVOID_DEFAULT, color="k", ls=":", lw=1, alpha=0.5)
    ax.set_xlabel("T_avoid (%)")
    ax.set_ylabel("Adoptable Avoid Tasks")
    ax.set_title("Avoid: Sweep T_avoid", fontweight="bold")
    ax.legend(fontsize=7); ax.grid(True, ls=":", alpha=0.3)

    # Bottom-left: sweep T_rebound → Rebound count
    ax = axes[1, 0]
    for ckey, clabel, ls, mk, clr in case_styles:
        r = readiness_cases[ckey]
        counts = [(classify_adoptability(r, g["ARE_demand"].values,
                   T_ENABLE_DEFAULT, T_AVOID_DEFAULT, t) == "Rebound").sum()
                  for t in thresholds]
        ax.plot(thresholds, counts, f"{mk}{ls}", color=clr, lw=2, ms=4, label=clabel)
    ax.axvline(T_REBOUND_DEFAULT, color="k", ls=":", lw=1, alpha=0.5)
    ax.set_xlabel("T_rebound (%)")
    ax.set_ylabel("Adoptable Rebound Tasks")
    ax.set_title("Rebound: Sweep T_rebound", fontweight="bold")
    ax.legend(fontsize=7); ax.grid(True, ls=":", alpha=0.3)

    # Bottom-right: combined sweep (T_avoid = T_rebound = t) → Non-adoptable
    ax = axes[1, 1]
    for ckey, clabel, ls, mk, clr in case_styles:
        r = readiness_cases[ckey]
        counts = [(classify_adoptability(r, g["ARE_demand"].values,
                   T_ENABLE_DEFAULT, t, t) == "Non-adoptable").sum()
                  for t in thresholds]
        ax.plot(thresholds, counts, f"{mk}{ls}", color=clr, lw=2, ms=4, label=clabel)
    ax.axvline(T_AVOID_DEFAULT, color="k", ls=":", lw=1, alpha=0.3, label=f"T_avoid={T_AVOID_DEFAULT}%")
    ax.axvline(T_REBOUND_DEFAULT, color="k", ls="--", lw=1, alpha=0.3, label=f"T_rebound={T_REBOUND_DEFAULT}%")
    ax.set_xlabel("T_avoid = T_rebound (%)")
    ax.set_ylabel("Non-adoptable Tasks")
    ax.set_title("Non-adoptable: Joint Sweep", fontweight="bold")
    ax.legend(fontsize=7); ax.grid(True, ls=":", alpha=0.3)

    for ax in axes.flat:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    scale_str = f"h50 = {h50_s:.0f} min ({h50_scale:.0f}× today)" if h50_scale != 1.0 else f"h50 = {METR_H50:.0f} min (today)"
    fig.suptitle(f"Sensitivity Analysis (US National){title_extra}\n"
                 f"{scale_str}  |  Defaults: T_enable={T_ENABLE_DEFAULT}%, "
                 f"T_avoid={T_AVOID_DEFAULT}%, T_rebound={T_REBOUND_DEFAULT}%",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / f"fig_unified_05_sensitivity{suffix}.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig05_sensitivity_sweep(task_df, all_fits):
    """Sensitivity sweeps: today's h50 and 10× h50."""
    _sensitivity_sweep_panel(task_df, all_fits, h50_scale=1.0, suffix="")
    _sensitivity_sweep_panel(task_df, all_fits, h50_scale=10.0, suffix="_10x",
                             title_extra=" — 10× AI Capability")


def fig06_regime_gap(task_df, all_fits):
    """
    Show adoption gap: penalised vs raw × observed vs eloundou.
    2×2 grid: rows = penalised/raw, cols = per-geo summary.
    """
    fig, axes = plt.subplots(2, 2, figsize=(18, 13))

    for col, penalty_mode, pen_label in [(0, "pen", "Penalised"), (1, "raw", "Non-penalised")]:
        for row, geo in [(0, "US"), (1, "US-NY")]:
            ax = axes[row, col]
            g = task_df[task_df["geo"] == geo].copy()
            if geo not in all_fits:
                continue

            is_enable = (g["ARE_demand"] == "Enable").values
            for regime_key in ["observed", "eloundou"]:
                p = all_fits[geo][regime_key]["params"]
                if penalty_mode == "pen":
                    r = readiness_score(
                        g["duration_min_median"].values, g["digi"].values,
                        g["reg"].values, g["judgment"].values,
                        is_enable, p["beta"], p["w_phys"], p["w_fric"], p["w_judg"])
                else:
                    r = readiness_score_raw(
                        g["duration_min_median"].values, is_enable, p["beta"])
                g[f"ARE_{regime_key}"] = classify_adoptability(
                    r, g["ARE_demand"].values, T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)

            # Count transitions
            transitions = {}
            for _, r in g.iterrows():
                key = f"{r['ARE_observed']} → {r['ARE_eloundou']}"
                transitions[key] = transitions.get(key, 0) + 1

            sorted_trans = sorted(transitions.items(), key=lambda x: -x[1])[:10]
            labels = [t[0] for t in sorted_trans]
            counts = [t[1] for t in sorted_trans]
            colors = [COLOR_MAP.get(lab.split(" → ")[1], "#888") for lab in labels]

            ax.barh(range(len(labels)), counts, color=colors, edgecolor="#333",
                    linewidth=0.4, alpha=0.85)
            ax.set_yticks(range(len(labels)))
            ax.set_yticklabels(labels, fontsize=8)
            ax.set_xlabel("Task Count", fontsize=9)
            ax.set_title(f"{GEO_LABELS[geo]} — {pen_label}", fontsize=10, fontweight="bold")
            ax.grid(True, axis="x", ls=":", alpha=0.3)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            gap = sum(1 for _, r in g.iterrows()
                      if r["ARE_observed"] == "Non-adoptable"
                      and r["ARE_eloundou"] != "Non-adoptable")
            ax.text(0.95, 0.05, f"Gap: {gap} tasks",
                    transform=ax.transAxes, fontsize=10, ha="right", va="bottom",
                    fontweight="bold", color="#d62728",
                    bbox=dict(fc="lightyellow", ec="#d62728", boxstyle="round,pad=0.3"))

    fig.suptitle("Adoption Gap: Observed → Eloundou Transitions\n"
                 "Penalised (left) vs Non-penalised (right) readiness",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_06_regime_gap.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig07_demand_feature_scatter(task_df):
    """Scatter: deployment features vs demand features, colored by ARE."""
    geo = "US"
    g = task_df[task_df["geo"] == geo].copy()

    fig, axes = plt.subplots(1, 3, figsize=(20, 7))

    # Panel A: duration vs digi, colored by ARE_demand
    ax = axes[0]
    for cat in ["Enable", "Avoid", "Rebound"]:
        mask = g["ARE_demand"] == cat
        ax.scatter(g.loc[mask, "digi"], g.loc[mask, "duration_min_median"],
                   c=COLOR_MAP[cat], alpha=0.4, s=15, label=cat, edgecolors="none")
    ax.set_xlabel("Digital Score (digi)", fontsize=10)
    ax.set_ylabel("Duration (minutes)", fontsize=10)
    ax.set_yscale("log")
    ax.set_title("Deployment vs Demand: digi vs duration", fontsize=10, fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(True, ls=":", alpha=0.3)

    # Panel B: reg vs judgment, colored by demand_bound
    ax = axes[1]
    for bound, color, label in [("open", "#1f77b4", "Open"), ("bounded", "#d62728", "Bounded")]:
        mask = g["demand_bound"] == bound
        ax.scatter(g.loc[mask, "reg"], g.loc[mask, "judgment"],
                   c=color, alpha=0.3, s=15, label=label, edgecolors="none")
    ax.set_xlabel("Regulatory Score (reg)", fontsize=10)
    ax.set_ylabel("Judgment Score", fontsize=10)
    ax.set_title("Constraints vs Demand Bound", fontsize=10, fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(True, ls=":", alpha=0.3)

    # Panel C: readiness histogram by ARE_demand
    ax = axes[2]
    for cat in ["Enable", "Avoid", "Rebound"]:
        mask = g["ARE_demand"] == cat
        # Use hand-tuned readiness as a reference
        ax.hist(g.loc[mask, "horizon_readiness_score"], bins=30, alpha=0.5,
                color=COLOR_MAP[cat], label=cat, edgecolor="#333", linewidth=0.3)
    ax.axvline(T_ENABLE_DEFAULT, color=COLOR_MAP["Enable"], ls="--", lw=1.5,
               label=f"T_enable={T_ENABLE_DEFAULT}%")
    ax.axvline(T_AVOID_DEFAULT, color=COLOR_MAP["Avoid"], ls="--", lw=1.5,
               label=f"T_avoid={T_AVOID_DEFAULT}%")
    ax.axvline(T_REBOUND_DEFAULT, color=COLOR_MAP["Rebound"], ls="--", lw=1.5,
               label=f"T_rebound={T_REBOUND_DEFAULT}%")
    ax.set_xlabel("Readiness Score %", fontsize=10)
    ax.set_ylabel("Count", fontsize=10)
    ax.set_title("Readiness by ARE Category", fontsize=10, fontweight="bold")
    ax.legend(fontsize=8)
    ax.grid(True, ls=":", alpha=0.3)

    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle("Feature Space: Deployment Side vs Demand Side (US National)\n"
                 "ARE derived from demand features, readiness from deployment features",
                 fontsize=13, fontweight="bold", y=1.05)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_07_feature_scatter.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig00_success_probability_curves():
    """Hill function: today's curve and future AI capability scenarios."""
    D = np.logspace(np.log10(0.5), np.log10(5000), 500)
    D_MAX_TASKS = 600.0  # longest task duration in our data

    fig, axes = plt.subplots(1, 2, figsize=(18, 7))

    # ── Left panel: today's Hill curve with METR anchors ──
    ax = axes[0]
    P_today = 1.0 / (1.0 + (D / METR_H50) ** HILL_K)
    ax.plot(D, P_today, "-", color="#2ca02c", lw=3,
            label=f"Today (Claude Opus 4.6)")

    # Anchor dashed lines
    ax.axhline(0.80, color="#d62728", ls="--", lw=1.2, alpha=0.5)
    ax.axhline(0.50, color="#1f77b4", ls="--", lw=1.2, alpha=0.5)
    ax.axvline(METR_H80, color="#d62728", ls="--", lw=1.2, alpha=0.5)
    ax.axvline(METR_H50, color="#1f77b4", ls="--", lw=1.2, alpha=0.5)

    # Anchor points
    ax.plot(METR_H80, 0.80, "o", color="#d62728", ms=12, zorder=5,
            markeredgecolor="k", markeredgewidth=1.5)
    ax.plot(METR_H50, 0.50, "o", color="#1f77b4", ms=12, zorder=5,
            markeredgecolor="k", markeredgewidth=1.5)
    ax.annotate(f"P$_{{80}}$: h = {METR_H80:.0f} min",
                xy=(METR_H80, 0.80), xytext=(4, 0.88),
                fontsize=10, fontweight="bold", color="#d62728",
                arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.5))
    ax.annotate(f"P$_{{50}}$: h = {METR_H50:.0f} min",
                xy=(METR_H50, 0.50), xytext=(1500, 0.58),
                fontsize=10, fontweight="bold", color="#1f77b4",
                arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=1.5))

    # Show task duration range
    ax.axvspan(10, D_MAX_TASKS, alpha=0.06, color="#333", zorder=0)
    ax.text(80, 0.03, "Task duration\nrange (10–600 min)",
            fontsize=8, color="#555", ha="center")

    # Formula
    ax.text(0.03, 0.15,
            r"$P(D) = \frac{1}{1 + (D / h_{50})^{k}}$"
            f"\nk = {HILL_K:.3f} (from METR anchors)",
            transform=ax.transAxes, fontsize=10, va="bottom",
            bbox=dict(fc="white", ec="#ccc", boxstyle="round,pad=0.4"))

    ax.set_xscale("log")
    ax.set_xlabel("Task Duration D (minutes, log scale)", fontsize=11)
    ax.set_ylabel("Success Probability P(D)", fontsize=11)
    ax.set_title("Today's AI: Hill Success Probability", fontsize=12, fontweight="bold")
    ax.legend(fontsize=10, loc="upper right")
    ax.set_ylim(-0.02, 1.05)
    ax.set_xlim(0.5, 5000)
    ax.grid(True, ls=":", alpha=0.3, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # ── Right panel: h50 scaled up to 10× ──
    ax = axes[1]
    H50_SCALES = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    scale_cmap = plt.cm.plasma(np.linspace(0.1, 0.85, len(H50_SCALES)))

    for scale, clr in zip(H50_SCALES, scale_cmap):
        h50_s = METR_H50 * scale
        P = 1.0 / (1.0 + (D / h50_s) ** HILL_K)
        lw = 3.0 if scale == 1.0 else 1.8
        pct = int((scale - 1) * 100)
        label = f"Today (h50={h50_s:.0f})" if scale == 1.0 else f"+{pct}% (h50={h50_s:.0f})"
        ax.plot(D, P, "-", color=clr, lw=lw, label=label)

    # Anchor dashed lines
    ax.axhline(0.80, color="#d62728", ls="--", lw=0.8, alpha=0.3)
    ax.axhline(0.50, color="#1f77b4", ls="--", lw=0.8, alpha=0.3)
    ax.axvline(D_MAX_TASKS, color="#333", ls="--", lw=1, alpha=0.4)
    ax.text(D_MAX_TASKS * 1.15, 0.02, f"Max task\n{D_MAX_TASKS:.0f} min",
            fontsize=8, color="#555")

    ax.plot(METR_H80, 0.80, "o", color="#d62728", ms=8, zorder=5,
            markeredgecolor="k", markeredgewidth=1)
    ax.plot(METR_H50, 0.50, "o", color="#1f77b4", ms=8, zorder=5,
            markeredgecolor="k", markeredgewidth=1)

    ax.set_xscale("log")
    ax.set_xlabel("Task Duration D (minutes, log scale)", fontsize=11)
    ax.set_ylabel("Success Probability P(D)", fontsize=11)
    ax.set_title("AI Capability Scenarios: h50 Scaled up to 10×", fontsize=12, fontweight="bold")
    ax.legend(fontsize=8, loc="upper right")
    ax.set_ylim(-0.02, 1.05)
    ax.set_xlim(0.5, 5000)
    ax.grid(True, ls=":", alpha=0.3, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.text(0.03, 0.05,
            r"$P(D) = \frac{1}{1 + (D / h_{50})^{k}}$, k fixed"
            f"\nShape preserved, horizon shifts right",
            transform=ax.transAxes, fontsize=9, va="bottom",
            bbox=dict(fc="white", ec="#ccc", boxstyle="round,pad=0.4"))

    fig.suptitle("Success Probability: Today vs Future AI Capability (h50 scaling up to 10×)\n"
                 f"METR anchors: h80={METR_H80:.0f}min (P=0.80), h50={METR_H50:.0f}min (P=0.50)  |  "
                 f"k={HILL_K:.3f}",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_00_success_prob_curves.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def _compute_adoptability_scaled(g, all_fits, geo, h50_scale):
    """Recompute adoptability with a scaled h50 (for capability scenarios).

    Uses HILL_K (METR anchor-exact exponent) for the success probability curve
    so that scaling h50 preserves the h80/h50 relationship. Penalty weights
    still come from the fitted regime parameters.
    """
    dur = g["duration_min_median"].values
    d = np.maximum(dur, 1e-3)
    h50_s = METR_H50 * h50_scale
    # Use HILL_K for capability scenarios — preserves METR anchor shape
    P = 1.0 / (1.0 + (d / h50_s) ** HILL_K)
    r_raw = np.minimum(P * 100.0, 100.0)

    cases = {}
    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        M = penalty_multiplier(g["digi"].values, g["reg"].values,
                               g["judgment"].values,
                               p["w_phys"], p["w_fric"], p["w_judg"])
        r_pen = r_raw * M
        cases[f"{regime_key}_pen"] = classify_adoptability(
            r_pen, g["ARE_demand"].values, T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)
        cases[f"{regime_key}_raw"] = classify_adoptability(
            r_raw, g["ARE_demand"].values, T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)
    return cases


def fig08_capability_scenarios(task_df, all_fits):
    """
    Comprehensive capability scenario analysis:
    Scale h50 by +10% to +50% and show how adoptability changes
    across all 4 cases and all ARE categories.

    Layout: 2×2 grid
      Top-left:     Enable adoptable count vs h50 scale
      Top-right:    Avoid adoptable count vs h50 scale
      Bottom-left:  Rebound adoptable count vs h50 scale
      Bottom-right: Summary table / total adoptable %
    """
    H50_SCALES = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    scale_labels = ["1×"] + [f"{int(s)}×" for s in H50_SCALES[1:]]
    geo = "US"
    if geo not in all_fits:
        print("Skipping fig08: US not in fits")
        return

    g = task_df[task_df["geo"] == geo].copy()
    n_total = len(g)

    # Count ARE_demand categories
    n_enable_demand = (g["ARE_demand"] == "Enable").sum()
    n_avoid_demand = (g["ARE_demand"] == "Avoid").sum()
    n_rebound_demand = (g["ARE_demand"] == "Rebound").sum()

    # With HILL_K for capability scenarios, raw readiness is identical
    # for both regimes — only penalties differ (observed vs eloundou weights).
    # Plot 3 lines: obs-pen, eloundou-pen, raw (shared).
    case_styles = [
        ("observed_pen",  "Obs Penalties",       "-",  "o", "#1f77b4"),
        ("eloundou_pen",  "Eloundou Penalties",  "-",  "D", "#ff7f0e"),
        ("observed_raw",  "Raw (no penalty)",    "--", "s", "#2ca02c"),
    ]
    cats = ["Enable", "Avoid", "Rebound"]
    demand_pools = {"Enable": n_enable_demand, "Avoid": n_avoid_demand,
                    "Rebound": n_rebound_demand}

    # Compute adoptability for each scale × case
    results = {ckey: {cat: [] for cat in cats} for ckey, *_ in case_styles}
    for scale in H50_SCALES:
        cases = _compute_adoptability_scaled(g, all_fits, geo, scale)
        for ckey, *_ in case_styles:
            counts = pd.Series(cases[ckey]).value_counts()
            for cat in cats:
                results[ckey][cat].append(counts.get(cat, 0))

    fig, axes = plt.subplots(2, 2, figsize=(18, 14))

    # Top-left / Top-right / Bottom-left: Enable, Avoid, Rebound
    for idx, cat in enumerate(cats):
        row, col = divmod(idx, 2)
        ax = axes[row, col]
        pool = demand_pools[cat]

        for ckey, clabel, ls, mk, clr in case_styles:
            vals = results[ckey][cat]
            pcts = [v / pool * 100 if pool > 0 else 0 for v in vals]
            ax.plot(H50_SCALES, pcts, f"{mk}{ls}", color=clr, lw=2.5, ms=7,
                    label=clabel, markeredgecolor="#333", markeredgewidth=0.5)
            # Annotate endpoints
            ax.annotate(f"{vals[-1]}", xy=(H50_SCALES[-1], pcts[-1]),
                        xytext=(8, 0), textcoords="offset points",
                        fontsize=8, color=clr, fontweight="bold")

        ax.set_xlabel("h50 Scale Factor", fontsize=11)
        ax.set_ylabel(f"% of {cat} Pool Adopted", fontsize=11)
        ax.set_title(f"{cat} Tasks (pool = {pool})", fontsize=12, fontweight="bold",
                     color=COLOR_MAP[cat])
        ax.set_xticks(H50_SCALES)
        ax.set_xticklabels(scale_labels, fontsize=9)
        ax.legend(fontsize=8, loc="upper left")
        ax.grid(True, ls=":", alpha=0.3)
        ax.set_ylim(bottom=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Bottom-right: total adoptable % across all categories
    ax = axes[1, 1]
    for ckey, clabel, ls, mk, clr in case_styles:
        total_adopted = [sum(results[ckey][cat][i] for cat in cats)
                         for i in range(len(H50_SCALES))]
        pcts = [v / n_total * 100 for v in total_adopted]
        ax.plot(H50_SCALES, pcts, f"{mk}{ls}", color=clr, lw=2.5, ms=7,
                label=clabel, markeredgecolor="#333", markeredgewidth=0.5)
        # Show count at last point
        ax.annotate(f"{total_adopted[-1]}/{n_total}",
                    xy=(H50_SCALES[-1], pcts[-1]),
                    xytext=(8, 0), textcoords="offset points",
                    fontsize=8, color=clr, fontweight="bold")

    ax.set_xlabel("h50 Scale Factor", fontsize=11)
    ax.set_ylabel("% of All Tasks Adopted", fontsize=11)
    ax.set_title(f"Total Adoptability (n = {n_total})", fontsize=12, fontweight="bold")
    ax.set_xticks(H50_SCALES)
    ax.set_xticklabels(scale_labels, fontsize=9)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(True, ls=":", alpha=0.3)
    ax.set_ylim(bottom=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.suptitle(
        "AI Capability Scenario Analysis: h50 Scaling Impact on Adoptability\n"
        f"US National  |  METR-anchored curve (k={HILL_K:.3f})  |  "
        f"T_enable={T_ENABLE_DEFAULT}%, T_avoid={T_AVOID_DEFAULT}%, T_rebound={T_REBOUND_DEFAULT}%",
        fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_08_capability_scenarios.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")

    # ── Print tabular summary ──
    print("\n=== Capability Scenario Analysis (US National) ===")
    print(f"{'Scale':<8} {'Case':<22} {'Enable':>8} {'Avoid':>8} {'Rebound':>8} {'Total':>8} {'%Total':>8}")
    print("-" * 72)
    for i, (scale, slabel) in enumerate(zip(H50_SCALES, scale_labels)):
        for ckey, clabel, *_ in case_styles:
            e = results[ckey]["Enable"][i]
            a = results[ckey]["Avoid"][i]
            r = results[ckey]["Rebound"][i]
            t = e + a + r
            print(f"{slabel:<8} {clabel:<22} {e:>8} {a:>8} {r:>8} {t:>8} {t/n_total*100:>7.1f}%")
        if i < len(H50_SCALES) - 1:
            print()

    # ── Marginal gains summary ──
    print(f"\n=== Marginal Gains: {scale_labels[-1]} h50 vs Today ===")
    for ckey, clabel, *_ in case_styles:
        for cat in cats:
            base = results[ckey][cat][0]
            final = results[ckey][cat][-1]
            delta = final - base
            pool = demand_pools[cat]
            pct_gain = delta / pool * 100 if pool > 0 else 0
            print(f"  {clabel:<22} {cat:<10}: {base:>4} → {final:>4}  "
                  f"(+{delta}, +{pct_gain:.1f}pp of pool)")


def _draw_energy_dual_panel(ax, sub_agg, energy_map, title,
                            pen_readiness_col, raw_readiness_col,
                            pen_adopt_prefix, raw_adopt_prefix,
                            color_map_are, size_scale=8.0):
    """Draw energy scatter with two sets of solid pies per subsector.

    Penalised pies: dark (#333) border, drawn at pen_readiness_col x.
    Raw pies: thick purple border, drawn at raw_readiness_col x.
    Both are solid-filled adoptability pies (Enable/Avoid/Rebound/Non-adoptable).
    """
    adopt_cats = ["Enable", "Avoid", "Rebound", "Non-adoptable"]
    adopt_colors = [color_map_are[c] for c in adopt_cats]
    cat_keys = ["enable", "avoid", "rebound", "nonadoptable"]

    # Border styles: (prefix, readiness_col, edge_color, edge_width, zorder, alpha)
    pie_configs = [
        (pen_adopt_prefix, pen_readiness_col, "#333333", 1.0, 4, 0.85),
        (raw_adopt_prefix, raw_readiness_col, "#8b5cf6", 1.0, 5, 0.80),
    ]

    ax.set_yscale("log")
    ax.set_ylim(0.15, 30)
    ax.set_xlim(-5, 105)

    fig = ax.get_figure()
    fig.canvas.draw()
    trans_data = ax.transData
    trans_inv = fig.transFigure.inverted()

    label_data = []

    for _, row in sub_agg.iterrows():
        sub = row["Energy_Subsector"]
        eq = energy_map.get(sub, 1.0)
        n = row["n_tasks"]
        r_pts = ((np.sqrt(n) * size_scale) ** 1.3) ** 0.5

        for adopt_pfx, rcol, ec, elw, zord, alpha in pie_configs:
            x_val = row[rcol]
            ratios = [row.get(f"pct_{ck}_{adopt_pfx}", 0) for ck in cat_keys]

            disp_xy = trans_data.transform((x_val, eq))
            fig_size = fig.get_size_inches()
            size_disp = r_pts * 2.0
            fig_w = size_disp / (fig_size[0] * fig.dpi)
            fig_h = size_disp / (fig_size[1] * fig.dpi)
            fig_xy = trans_inv.transform(disp_xy)
            left_ = fig_xy[0] - fig_w / 2
            bottom_ = fig_xy[1] - fig_h / 2

            inset = fig.add_axes([left_, bottom_, fig_w, fig_h], zorder=zord)
            inset.set_aspect("equal")
            filtered = [(s, c) for s, c in zip(ratios, adopt_colors) if s > 0]
            if filtered:
                s_vals, c_vals = zip(*filtered)
            else:
                s_vals, c_vals = [1], ["#cccccc"]
            inset.pie(s_vals, colors=c_vals, startangle=90, counterclock=False,
                      wedgeprops=dict(edgecolor=ec, linewidth=elw, alpha=alpha))
            inset.set_frame_on(False)

        # Primary from penalised pie for label color
        pen_ratios = [row.get(f"pct_{ck}_{pen_adopt_prefix}", 0) for ck in cat_keys]
        primary = adopt_cats[np.argmax(pen_ratios)]
        label_data.append((sub, eq, n, row[pen_readiness_col], row[raw_readiness_col], primary))

    # Labels — point to midpoint between pen and raw
    for sub, eq, n, x_pen, x_raw, primary in sorted(label_data, key=lambda x: -x[1]):
        label = f"{sub}\n({eq:.1f}Q, n={n})"
        mid_x = (x_pen + x_raw) / 2
        if mid_x < 50:
            tx, ha = min(x_raw + 8, 98), "left"
        else:
            tx, ha = max(x_pen - 8, 2), "right"
        ax.annotate(label, xy=(mid_x, eq),
                    xytext=(tx, eq),
                    fontsize=6, fontweight="bold", ha=ha, va="center",
                    color="#222", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white",
                              ec=color_map_are[primary], alpha=0.85, lw=1),
                    arrowprops=dict(arrowstyle="-|>", color=color_map_are[primary],
                                    alpha=0.5, lw=0.8, shrinkA=2, shrinkB=2))

    ax.set_xlabel("Mean Readiness %", fontsize=10, fontweight="bold")
    ax.set_ylabel("Energy Consumption (Quad Btu)", fontsize=10, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold", pad=8)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(
        lambda v, _: f"{v:.1f}" if v < 1 else f"{v:.0f}"))
    ax.set_yticks([0.2, 0.5, 1, 2, 5, 10, 20])
    ax.set_xticks(range(0, 101, 10))
    ax.set_xticklabels([f"{v}%" for v in range(0, 101, 10)], fontsize=7)
    ax.grid(True, ls=":", alpha=0.4, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def fig09_energy_scatter(task_df, all_fits):
    """
    Energy scatter: readiness vs energy consumption by subsector.
    Two panels: Observed (left), Eloundou (right).
    Each panel shows penalised (solid pie) and raw (hollow ring) readiness.
    Uses US National data.
    """
    geo = "US"
    if geo not in all_fits:
        print("Skipping fig09: US not in fits")
        return

    g = task_df[task_df["geo"] == geo].copy()
    g = add_subsector_column(g)
    is_enable = (g["ARE_demand"] == "Enable").values

    # Load energy data — use US national, fix placeholder values
    energy_csv = GRAD_DATA / "geo_energy_subsectors.csv"
    edf = pd.read_csv(energy_csv)
    edf_us = edf[edf["geo"] == geo]
    energy_map = dict(zip(edf_us["Energy_Subsector"], edf_us["energy_quads"]))
    # Override placeholder values (0.01Q) with proxies matching original fig07
    proxies = {"Healthcare (Specialized)": 2.0,
               "Process heating": 3.0,
               "Construction/Agriculture (Heavy Eq)": 4.0}
    for sub, val in proxies.items():
        if energy_map.get(sub, 0) < 0.05:
            energy_map[sub] = val

    # Compute readiness per task for both regimes × pen/raw
    dur = g["duration_min_median"].values
    d = np.maximum(dur, 1e-3)
    P_raw = 1.0 / (1.0 + (d / METR_H50) ** HILL_K)
    r_raw = np.minimum(P_raw * 100.0, 100.0)

    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        M = penalty_multiplier(g["digi"].values, g["reg"].values,
                               g["judgment"].values,
                               p["w_phys"], p["w_fric"], p["w_judg"])
        r_pen = r_raw * M
        g[f"readiness_{regime_key}_pen"] = r_pen
        g[f"readiness_{regime_key}_raw"] = r_raw
        # Adoptability classification
        g[f"adopt_{regime_key}_pen"] = classify_adoptability(
            r_pen, g["ARE_demand"].values,
            T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)
        g[f"adopt_{regime_key}_raw"] = classify_adoptability(
            r_raw, g["ARE_demand"].values,
            T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)

    # Aggregate by subsector — adoptability percentages for all 4 cases
    adopt_cats = ["Enable", "Avoid", "Rebound", "Non-adoptable"]
    cat_keys = ["enable", "avoid", "rebound", "nonadoptable"]

    sub_rows = []
    for sub, grp in g.groupby("Energy_Subsector"):
        row = {"Energy_Subsector": sub, "n_tasks": len(grp)}
        row["readiness_observed_pen"] = grp["readiness_observed_pen"].mean()
        row["readiness_observed_raw"] = grp["readiness_observed_raw"].mean()
        row["readiness_eloundou_pen"] = grp["readiness_eloundou_pen"].mean()
        row["readiness_eloundou_raw"] = grp["readiness_eloundou_raw"].mean()
        for case_key in ["observed_pen", "observed_raw", "eloundou_pen", "eloundou_raw"]:
            counts = grp[f"adopt_{case_key}"].value_counts()
            for cat, ck in zip(adopt_cats, cat_keys):
                row[f"pct_{ck}_{case_key}"] = counts.get(cat, 0) / len(grp) * 100
        sub_rows.append(row)
    sub_agg = pd.DataFrame(sub_rows)

    # Save subsector data
    sub_agg_out = sub_agg.copy()
    sub_agg_out["energy_quads"] = sub_agg_out["Energy_Subsector"].map(energy_map).fillna(1.0)
    sub_agg_out.to_csv(GRAD_DATA / "energy_subsector_readiness.csv", index=False)
    print("Saved energy_subsector_readiness.csv")

    # Plot — 1×2: Observed (left), Eloundou (right)
    # Each panel: dark-border pie = Penalised, orange-border pie = Raw
    fig, axes = plt.subplots(1, 2, figsize=(24, 11))

    _draw_energy_dual_panel(
        axes[0], sub_agg, energy_map,
        "Observed: Penalised (dark border) vs Raw (purple border)",
        "readiness_observed_pen", "readiness_observed_raw",
        "observed_pen", "observed_raw", COLOR_MAP)

    _draw_energy_dual_panel(
        axes[1], sub_agg, energy_map,
        "Eloundou: Penalised (dark border) vs Raw (purple border)",
        "readiness_eloundou_pen", "readiness_eloundou_raw",
        "eloundou_pen", "eloundou_raw", COLOR_MAP)

    # Shared legend
    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_MAP[c],
               markeredgecolor="#333", markersize=10, label=c)
        for c in ["Enable", "Avoid", "Rebound", "Non-adoptable"]
    ] + [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#ccc",
               markeredgecolor="#333333", markersize=10, markeredgewidth=1.5,
               label="Dark border = Penalised"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#ccc",
               markeredgecolor="#8b5cf6", markersize=10, markeredgewidth=1.5,
               label="Purple border = Raw"),
    ]
    fig.legend(handles=legend_handles, loc="lower center", ncol=6, fontsize=9,
               bbox_to_anchor=(0.5, -0.04), frameon=True, fancybox=True, edgecolor="#ccc")

    fig.suptitle("Horizon Readiness vs Energy Consumption by Subsector — Adoptability\n"
                 f"US National | METR-anchored (k={HILL_K:.3f}) | "
                 f"T_enable={T_ENABLE_DEFAULT}%, T_avoid={T_AVOID_DEFAULT}%, T_rebound={T_REBOUND_DEFAULT}%",
                 fontsize=14, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_09_energy_scatter.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig10_energy_scatter_adoptability(task_df, all_fits):
    """
    Energy scatter: single panel with Observed Penalised (dark border)
    vs Eloundou Penalised (purple border) on same axes.
    Pie shows adoptability (Enable/Avoid/Rebound/Non-adoptable).
    """
    geo = "US"
    if geo not in all_fits:
        print("Skipping fig10: US not in fits")
        return

    g = task_df[task_df["geo"] == geo].copy()
    g = add_subsector_column(g)

    # Load energy data
    energy_csv = GRAD_DATA / "geo_energy_subsectors.csv"
    edf = pd.read_csv(energy_csv)
    edf_us = edf[edf["geo"] == geo]
    energy_map = dict(zip(edf_us["Energy_Subsector"], edf_us["energy_quads"]))
    proxies = {"Healthcare (Specialized)": 2.0,
               "Process heating": 3.0,
               "Construction/Agriculture (Heavy Eq)": 4.0}
    for sub, val in proxies.items():
        if energy_map.get(sub, 0) < 0.05:
            energy_map[sub] = val

    dur = g["duration_min_median"].values
    d = np.maximum(dur, 1e-3)
    P_raw = 1.0 / (1.0 + (d / METR_H50) ** HILL_K)
    r_raw = np.minimum(P_raw * 100.0, 100.0)

    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        M = penalty_multiplier(g["digi"].values, g["reg"].values,
                               g["judgment"].values,
                               p["w_phys"], p["w_fric"], p["w_judg"])
        r_pen = r_raw * M
        g[f"readiness_{regime_key}_pen"] = r_pen
        g[f"adopt_{regime_key}_pen"] = classify_adoptability(
            r_pen, g["ARE_demand"].values,
            T_ENABLE_DEFAULT, T_AVOID_DEFAULT, T_REBOUND_DEFAULT)

    # Aggregate
    adopt_cats = ["Enable", "Avoid", "Rebound", "Non-adoptable"]
    cat_keys = ["enable", "avoid", "rebound", "nonadoptable"]

    sub_rows = []
    for sub, grp in g.groupby("Energy_Subsector"):
        row = {"Energy_Subsector": sub, "n_tasks": len(grp)}
        row["readiness_observed_pen"] = grp["readiness_observed_pen"].mean()
        row["readiness_eloundou_pen"] = grp["readiness_eloundou_pen"].mean()
        for case_key in ["observed_pen", "eloundou_pen"]:
            counts = grp[f"adopt_{case_key}"].value_counts()
            for cat, ck in zip(adopt_cats, cat_keys):
                row[f"pct_{ck}_{case_key}"] = counts.get(cat, 0) / len(grp) * 100
        sub_rows.append(row)
    sub_agg = pd.DataFrame(sub_rows)

    fig, ax = plt.subplots(1, 1, figsize=(14, 10))

    _draw_energy_dual_panel(
        ax, sub_agg, energy_map,
        "Observed Penalised (dark border) vs Eloundou Penalised (purple border)",
        "readiness_observed_pen", "readiness_eloundou_pen",
        "observed_pen", "eloundou_pen", COLOR_MAP)

    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_MAP[c],
               markeredgecolor="#333", markersize=10, label=c)
        for c in adopt_cats
    ] + [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#ccc",
               markeredgecolor="#333333", markersize=10, markeredgewidth=1.5,
               label="Dark = Observed"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#ccc",
               markeredgecolor="#8b5cf6", markersize=10, markeredgewidth=1.5,
               label="Purple = Eloundou"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", ncol=3, fontsize=8,
              frameon=True, fancybox=True, edgecolor="#ccc")

    fig.suptitle("Energy Subsector: Observed vs Eloundou Penalised Adoptability\n"
                 f"US National | METR-anchored (k={HILL_K:.3f}) | "
                 f"T_enable={T_ENABLE_DEFAULT}%, T_avoid={T_AVOID_DEFAULT}%, "
                 f"T_rebound={T_REBOUND_DEFAULT}%",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_10_energy_adoptability.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


NON_DESK_DOMAINS = {
    'Healthcare Physical Support', 'Protective Service', 'Food Preparation and Serving',
    'Building and Grounds Cleaning', 'Personal Care and Service',
    'Farming, Fishing, and Forestry', 'Construction and Extraction',
    'Installation, Maintenance, and Repair', 'Production',
    'Transportation and Material Moving',
}


def fig11_validation_and_sensitivity(task_df, all_fits, all_dom):
    """
    Combined validation + feature sensitivity figure.

    Layout: 2 rows × 2 cols
      Left column:  Validation scatter (raw=hollow → pen=solid per domain)
                    Top = Observed, Bottom = Eloundou
      Right column: Feature sensitivity tornado
                    Top = Observed, Bottom = Eloundou

    Scatter X-axis = readiness, Y-axis = target share (normalised to %).
    Tornado shows R² change when zeroing each penalty channel.
    """
    from scipy import stats

    geo = "US"
    if geo not in all_fits or geo not in all_dom:
        print("Skipping fig11: US not in fits/dom")
        return

    dom = all_dom[geo].copy()
    g = task_df[task_df["geo"] == geo].copy()

    # Compute per-domain readiness (raw and pen) for both regimes
    dur = g["duration_min_median"].values
    d = np.maximum(dur, 1e-3)
    P = 1.0 / (1.0 + (d / METR_H50) ** HILL_K)
    r_raw_task = np.minimum(P * 100.0, 100.0)

    for regime_key in ["observed", "eloundou"]:
        p = all_fits[geo][regime_key]["params"]
        M = penalty_multiplier(g["digi"].values, g["reg"].values,
                               g["judgment"].values,
                               p["w_phys"], p["w_fric"], p["w_judg"])
        g[f"r_pen_{regime_key}"] = r_raw_task * M
        g[f"r_raw_{regime_key}"] = r_raw_task

        # Per-channel sensitivity: zero each channel
        for ch_name, ch_args in [
            ("no_phys", (0.0, p["w_fric"], p["w_judg"])),
            ("no_fric", (p["w_phys"], 0.0, p["w_judg"])),
            ("no_judg", (p["w_phys"], p["w_fric"], 0.0)),
        ]:
            M_ch = penalty_multiplier(g["digi"].values, g["reg"].values,
                                      g["judgment"].values,
                                      *ch_args)
            g[f"r_{ch_name}_{regime_key}"] = r_raw_task * M_ch

        # Duration sensitivity: halve and double durations
        for dur_label, dur_factor in [("dur_half", 0.5), ("dur_double", 2.0)]:
            d_s = np.maximum(dur * dur_factor, 1e-3)
            P_s = 1.0 / (1.0 + (d_s / METR_H50) ** HILL_K)
            r_raw_s = np.minimum(P_s * 100.0, 100.0)
            g[f"r_{dur_label}_{regime_key}"] = r_raw_s * M

    # Aggregate to domain level
    agg_cols = {}
    for regime_key in ["observed", "eloundou"]:
        for col in [f"r_pen_{regime_key}", f"r_raw_{regime_key}",
                    f"r_no_phys_{regime_key}", f"r_no_fric_{regime_key}",
                    f"r_no_judg_{regime_key}",
                    f"r_dur_half_{regime_key}", f"r_dur_double_{regime_key}"]:
            agg_cols[col] = (col, "mean")
    agg_cols["n_tasks_check"] = ("Task", "count")

    dom_readiness = g.groupby("Domain").agg(**agg_cols).reset_index()

    # Merge with domain target shares
    dom = dom.merge(dom_readiness, on="Domain", how="left")
    dom["is_physical"] = dom["Domain"].isin(NON_DESK_DOMAINS)
    dom = dom.sort_values("Domain").reset_index(drop=True)
    dom["label_num"] = range(1, len(dom) + 1)

    desk_color = '#2ca02c'
    phys_color = '#ff8c00'
    pred_color = '#1f77b4'  # blue for theoretical/predicted

    fig, axes = plt.subplots(2, 2, figsize=(26, 20))

    panel_labels = [("a", "b"), ("c", "d")]

    for row_idx, (regime_key, target_col, y_label, y_scale_mode) in enumerate([
        ("observed", "target_obs", "Observed Usage Share (%)", "log"),
        ("eloundou", "target_eloundou", "Eloundou Exposure (%)", "logit"),
    ]):
        pl_left, pl_right = panel_labels[row_idx]

        # Get predicted values from fitting
        # observed: relative distribution (sums to 1) → ×100 for %
        # eloundou: absolute exposure (0–1), plotted as proportion for logit
        pred_vals = all_fits[geo][regime_key]["pred"]
        dom[f"pred_{regime_key}"] = pred_vals

        # For logit scale, Y values stay as proportions (0–1)
        # For log scale, Y values are in % (×100)
        use_logit = (y_scale_mode == "logit")
        y_multiplier = 1.0 if use_logit else 100.0

        # ── Left: Validation scatter ──
        ax = axes[row_idx, 0]
        x_pen_all, x_raw_all, y_obs_all, y_pred_all = [], [], [], []

        for idx, (_, r) in enumerate(dom.iterrows()):
            x_raw = r.get(f"r_raw_{regime_key}", 0)
            x_pen = r.get(f"r_pen_{regime_key}", 0)
            y_obs = r[target_col] * y_multiplier
            y_pred = pred_vals[idx] * y_multiplier

            if y_obs <= 0 and y_pred <= 0:
                continue
            color = phys_color if r["is_physical"] else desk_color
            num = r["label_num"]

            # ── Observed (actual) row: solid circle at penalised x ──
            if y_obs > 0:
                ax.scatter(x_pen, y_obs, s=550, color=color, edgecolors='white',
                           linewidth=1.5, alpha=0.85, zorder=5)
                ax.text(x_pen, y_obs, str(num), fontsize=11, fontweight='bold',
                        color='white', ha='center', va='center', zorder=6)

            # ── Theoretical (predicted) row: diamond at penalised x ──
            if y_pred > 0:
                ax.scatter(x_pen, y_pred, s=350, color=pred_color, edgecolors='white',
                           linewidth=1.2, alpha=0.75, zorder=4, marker='D')
                ax.text(x_pen, y_pred, str(num), fontsize=8, fontweight='bold',
                        color='white', ha='center', va='center', zorder=5)

            # Vertical line connecting observed → predicted
            if y_obs > 0 and y_pred > 0:
                ax.plot([x_pen, x_pen], [y_obs, y_pred], color=color,
                        alpha=0.25, lw=1.2, ls='-', zorder=3)

            # ── Raw readiness: hollow circle at raw x, observed y ──
            if y_obs > 0:
                ax.scatter(x_raw, y_obs, s=400, facecolors='none', edgecolors=color,
                           linewidth=2.2, alpha=0.5, zorder=3)
                ax.text(x_raw, y_obs, str(num), fontsize=9, fontweight='bold',
                        color=color, ha='center', va='center', alpha=0.5, zorder=3)

                # Horizontal arrow from raw to penalised
                if abs(x_raw - x_pen) > 1:
                    ax.annotate("", xy=(x_pen, y_obs), xytext=(x_raw, y_obs),
                                arrowprops=dict(arrowstyle="->", color=color,
                                                alpha=0.25, lw=1.2), zorder=2)

            x_pen_all.append(x_pen)
            x_raw_all.append(x_raw)
            y_obs_all.append(max(y_obs, 1e-3))
            y_pred_all.append(max(y_pred, 1e-3))

        # R² stats
        x_arr = np.array(x_pen_all)
        y_obs_arr = np.array(y_obs_all)
        y_pred_arr = np.array(y_pred_all)
        mask = ~(np.isnan(x_arr) | np.isnan(y_obs_arr))
        r2_text_parts = []
        if mask.sum() > 2:
            # Correlation: penalised readiness vs observed
            _, _, r_val, _, _ = stats.linregress(x_arr[mask], y_obs_arr[mask])
            r2_text_parts.append(f"Readiness↔Obs R²={r_val**2:.3f}")
            # Correlation: predicted vs observed (model fit quality)
            mask2 = mask & ~np.isnan(y_pred_arr)
            if mask2.sum() > 2:
                _, _, r_fit, _, _ = stats.linregress(y_pred_arr[mask2], y_obs_arr[mask2])
                r2_text_parts.append(f"Pred↔Obs R²={r_fit**2:.3f}")

        # Y-axis scale
        if use_logit:
            ax.set_yscale("logit")
            # Custom tick formatting: show as percentages
            from matplotlib.ticker import FuncFormatter
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v*100:.0f}%"))
            ax.set_ylim(0.08, 0.99)
        else:
            ax.set_yscale("log")

        # Legend entries
        ax.scatter([], [], s=160, color='gray', edgecolors='white',
                   label='Observed (actual)')
        ax.scatter([], [], s=120, color=pred_color, edgecolors='white',
                   marker='D', label='Theoretical (predicted)')
        ax.scatter([], [], s=160, facecolors='none', edgecolors='gray',
                   linewidth=2, label='Raw readiness')
        ax.scatter([], [], s=100, color=desk_color, edgecolors='white', label='Desk/Digital')
        ax.scatter([], [], s=100, color=phys_color, edgecolors='white', label='Physical')

        regime_label = "Observed" if regime_key == "observed" else "Eloundou"
        ax.set_xlabel("Penalised Readiness %", fontsize=13, fontweight="bold")
        ax.set_ylabel(y_label, fontsize=13, fontweight="bold")
        r2_str = "  |  ".join(r2_text_parts) if r2_text_parts else ""
        ax.set_title(f"({pl_left}) {regime_label}: Observed vs Theoretical\n{r2_str}",
                     fontsize=14, fontweight="bold")
        ax.set_xlim(0, max(max(x_raw_all), max(x_pen_all)) * 1.1 + 5)
        ax.legend(fontsize=11, loc="upper left", framealpha=0.9)
        ax.tick_params(axis='both', labelsize=11)
        ax.grid(True, ls=":", alpha=0.4)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # ── Right: Feature sensitivity tornado ──
        ax_t = axes[row_idx, 1]
        p = all_fits[geo][regime_key]["params"]

        # Compute mean readiness across domains for each scenario
        base_pen = dom[f"r_pen_{regime_key}"].mean()
        scenarios = {
            "Duration ×0.5": dom[f"r_dur_half_{regime_key}"].mean(),
            "Duration ×2.0": dom[f"r_dur_double_{regime_key}"].mean(),
            f"w_phys=0 (was {p['w_phys']:.2f})": dom[f"r_no_phys_{regime_key}"].mean(),
            f"w_fric=0 (was {p['w_fric']:.2f})": dom[f"r_no_fric_{regime_key}"].mean(),
            f"w_judg=0 (was {p['w_judg']:.2f})": dom[f"r_no_judg_{regime_key}"].mean(),
            "Raw (all w=0)": dom[f"r_raw_{regime_key}"].mean(),
        }

        labels = list(scenarios.keys())
        deltas = [scenarios[k] - base_pen for k in labels]
        colors_t = ["#e377c2", "#e377c2", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]

        # Sort by absolute impact
        order = np.argsort(np.abs(deltas))[::-1]
        labels = [labels[i] for i in order]
        deltas = [deltas[i] for i in order]
        colors_t = [colors_t[i] for i in order]

        y_pos = range(len(labels))
        bars = ax_t.barh(y_pos, deltas, color=colors_t, edgecolor="#333",
                         linewidth=0.5, alpha=0.85, height=0.6)
        ax_t.set_yticks(y_pos)
        ax_t.set_yticklabels(labels, fontsize=11)
        ax_t.axvline(0, color="k", lw=0.8)

        # Annotate values
        for i, (d, bar) in enumerate(zip(deltas, bars)):
            x_pos = d + (0.4 if d >= 0 else -0.4)
            ha = "left" if d >= 0 else "right"
            ax_t.text(x_pos, i, f"{d:+.1f}%", fontsize=11, va="center", ha=ha,
                      fontweight="bold")

        ax_t.set_xlabel("Δ Mean Readiness (% points)", fontsize=13, fontweight="bold")
        ax_t.set_title(f"({pl_right}) {regime_label}: Feature Sensitivity\n(base penalised = {base_pen:.1f}%)",
                       fontsize=14, fontweight="bold")
        ax_t.tick_params(axis='both', labelsize=11)
        ax_t.grid(True, axis="x", ls=":", alpha=0.3)
        ax_t.spines["top"].set_visible(False)
        ax_t.spines["right"].set_visible(False)

    # Domain legend panel — number → name mapping
    dom_legend_text = "\n".join(
        f"{r['label_num']:>2d}. {r['Domain']}" for _, r in dom.iterrows())
    fig.text(0.99, 0.5, dom_legend_text, fontsize=9, va="center", ha="right",
             fontfamily="monospace",
             bbox=dict(fc="white", ec="#ccc", boxstyle="round,pad=0.5", alpha=0.9))

    fig.suptitle("Validation & Feature Sensitivity: Raw → Penalised Readiness\n"
                 f"US National | METR-anchored (k={HILL_K:.3f})",
                 fontsize=16, fontweight="bold", y=1.01)
    plt.tight_layout(rect=[0, 0, 0.86, 0.97])
    out = GRAD_FIGS / "fig_unified_11_validation_sensitivity.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig12_task_readiness_diversity(task_df):
    """Within-domain task readiness diversity — horizontal box plots with jittered dots.

    2×2 layout, one panel per geography.
    Domains sorted by median penalised readiness (ascending).
    Green = desk/digital, orange = physical/non-desk.
    """
    from matplotlib.patches import Patch

    desk_c = '#66bb6a'
    phys_c = '#ffa726'

    fig, axes = plt.subplots(2, 2, figsize=(24, 28))

    for ax, geo in zip(axes.flat, GEOS):
        g = task_df[task_df["geo"] == geo].copy()
        # Sort domains by median readiness
        med = g.groupby("Domain")["horizon_readiness_score_penalized"].median()
        dom_order = med.sort_values().index.tolist()

        bp_data = [g[g["Domain"] == d]["horizon_readiness_score_penalized"].values
                    for d in dom_order]
        bp = ax.boxplot(bp_data, vert=False, patch_artist=True, widths=0.6,
                        showfliers=False,
                        medianprops=dict(color='black', linewidth=2),
                        whiskerprops=dict(color='#555', linewidth=1),
                        capprops=dict(color='#555', linewidth=1))

        for i, d in enumerate(dom_order):
            is_phys = d in NON_DESK_DOMAINS
            color = phys_c if is_phys else desk_c
            bp['boxes'][i].set_facecolor(color)
            bp['boxes'][i].set_alpha(0.5)
            bp['boxes'][i].set_edgecolor(color)

            # Jittered individual task dots
            vals = g[g["Domain"] == d]["horizon_readiness_score_penalized"].values
            jitter = np.random.default_rng(42).uniform(-0.25, 0.25, size=len(vals))
            is_desk_arr = g[g["Domain"] == d]["is_desk"].values
            dot_colors = [desk_c if desk else phys_c for desk in is_desk_arr]
            ax.scatter(vals, i + 1 + jitter, s=6, c=dot_colors, alpha=0.4,
                       edgecolors='none', zorder=2)

        n_dom = len(dom_order)
        ax.set_yticks(range(1, n_dom + 1))
        ax.set_yticklabels(dom_order, fontsize=9)
        ax.set_xlabel("Task-Level Penalised Readiness Score (%)", fontsize=12,
                       fontweight="bold")
        ax.set_title(GEO_LABELS[geo], fontsize=14, fontweight="bold")
        ax.set_xlim(0, 100)
        ax.grid(True, axis='x', ls=':', alpha=0.4)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.legend(handles=[
            Patch(facecolor=desk_c, alpha=0.5, edgecolor=desk_c, label='Desk / Digital'),
            Patch(facecolor=phys_c, alpha=0.5, edgecolor=phys_c, label='Physical / Non-Desk'),
        ], loc='lower right', fontsize=10, framealpha=0.95)

    fig.suptitle("Within-Domain Task Readiness Diversity\n"
                 "(Box = IQR, Whiskers = 1.5×IQR, Dots = Individual Tasks)",
                 fontsize=16, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_unified_12_readiness_diversity.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig13_duration_penalties(task_df, all_fits):
    """Task-level duration and penalty sub-factor distributions by domain.

    4-panel layout: (a) duration box plots (log-x), (b) physical %,
    (c) regulation %, (d) judgment %.  US National data.
    Domains sorted by median duration.
    Mean penalty multiplier annotated on each bar panel.
    """
    from matplotlib.patches import Patch

    desk_c = '#66bb6a'
    phys_c = '#ffa726'
    geo = "US"
    g = task_df[task_df["geo"] == geo].copy()

    # Sort domains by median duration
    med_dur = g.groupby("Domain")["duration_min_median"].median()
    dur_order = med_dur.sort_values().index.tolist()
    n_dom = len(dur_order)

    # Get fitted penalty weights for observed regime
    p = all_fits[geo]["observed"]["params"]

    fig, axes = plt.subplots(1, 4, figsize=(28, max(14, n_dom * 0.55)),
                              gridspec_kw={'width_ratios': [3.5, 1.3, 1.3, 1.3]})
    ax_dur, ax_phy, ax_reg, ax_jud = axes

    # ── (a) Duration box plots ──
    bp_data = [g[g["Domain"] == d]["duration_min_median"].values for d in dur_order]
    bp = ax_dur.boxplot(bp_data, vert=False, patch_artist=True, widths=0.6,
                        showfliers=False,
                        medianprops=dict(color='black', linewidth=2),
                        whiskerprops=dict(color='#555', linewidth=1),
                        capprops=dict(color='#555', linewidth=1))

    for i, d in enumerate(dur_order):
        is_phys = d in NON_DESK_DOMAINS
        color = phys_c if is_phys else desk_c
        bp['boxes'][i].set_facecolor(color)
        bp['boxes'][i].set_alpha(0.5)
        bp['boxes'][i].set_edgecolor(color)

    ax_dur.set_xscale('log')
    ax_dur.set_yticks(range(1, n_dom + 1))
    ax_dur.set_yticklabels(dur_order, fontsize=10)
    ax_dur.set_xlabel('Estimated Task Duration (minutes, log scale)', fontsize=12,
                       fontweight='bold')
    ax_dur.set_title('(a) Task Duration Distribution by Domain',
                     fontsize=13, fontweight='bold', pad=14)
    ax_dur.grid(True, axis='x', ls=':', alpha=0.4, which='both')

    for mins, label in [(10, '10 min'), (60, '1 hr'), (480, '8 hrs')]:
        ax_dur.axvline(mins, color='#999', ls='--', alpha=0.5, lw=1)
        ax_dur.text(mins, n_dom + 0.8, label, fontsize=9, ha='center',
                    color='#666', fontstyle='italic')

    ax_dur.legend(handles=[
        Patch(facecolor=desk_c, alpha=0.5, edgecolor=desk_c, label='Desk / Digital'),
        Patch(facecolor=phys_c, alpha=0.5, edgecolor=phys_c, label='Physical / Non-Desk'),
    ], loc='lower right', fontsize=10, framealpha=0.95)

    # ── (b–d) Penalty sub-factor stacked bars ──
    # Compute penalty multiplier per channel from fitted weights
    # M_phys = 1 - (1 - digi/2 + 0.1) * w_phys → per-task
    # For display, show proportion of tasks at each level and mean multiplier

    penalty_configs = [
        {
            'col': 'digi', 'ax': ax_phy,
            'title': f'(b) Physical\n(w={p["w_phys"]:.2f})',
            'colors': ['#d4e6f1', '#5dade2', '#1a5276'],
            'labels': ['Low (0)', 'Medium (1)', 'High (2)'],
        },
        {
            'col': 'reg', 'ax': ax_reg,
            'title': f'(c) Regulation\n(w={p["w_fric"]:.2f})',
            'colors': ['#fadbd8', '#e74c3c', '#78281f'],
            'labels': ['Low (0)', 'Medium (1)', 'High (2)'],
        },
        {
            'col': 'judgment', 'ax': ax_jud,
            'title': f'(d) Judgment\n(w={p["w_judg"]:.2f})',
            'colors': ['#fdebd0', '#f39c12', '#7e5109'],
            'labels': ['Low (0)', 'Medium (1)', 'High (2)'],
        },
    ]

    y_pos = np.arange(1, n_dom + 1)
    bar_h = 0.55

    for cfg in penalty_configs:
        ax = cfg['ax']
        col = cfg['col']

        for i, d in enumerate(dur_order):
            dom_data = g[g["Domain"] == d]
            n_total = len(dom_data)
            if n_total == 0:
                continue

            left = 0
            for lvl in [0, 1, 2]:
                pct = (dom_data[col] == lvl).sum() / n_total * 100
                ax.barh(y_pos[i], pct, height=bar_h, left=left,
                        color=cfg['colors'][lvl], edgecolor='white', linewidth=0.3)
                left += pct

            # Annotate mean value
            mean_val = dom_data[col].mean()
            ax.text(102, y_pos[i], f'{mean_val:.2f}', fontsize=9,
                    va='center', ha='left', fontweight='bold', color='#333')

        ax.set_xlim(0, 118)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(['' for _ in dur_order])
        ax.set_xlabel('% of tasks', fontsize=11, fontweight='bold')
        ax.set_title(cfg['title'], fontsize=13, fontweight='bold', pad=10)
        ax.axvline(50, color='#bbb', ls=':', alpha=0.5, lw=0.8)
        ax.axvline(100, color='#bbb', ls='-', alpha=0.3, lw=0.8)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xticklabels(['0', '25', '50', '75', '100'], fontsize=9)
        ax.grid(True, axis='x', ls=':', alpha=0.2)

        legend_handles = [Patch(facecolor=cfg['colors'][lvl], edgecolor='#999',
                                label=cfg['labels'][lvl]) for lvl in [0, 1, 2]]
        ax.legend(handles=legend_handles, loc='lower right', fontsize=8,
                  framealpha=0.95, handlelength=1.0)

    fig.suptitle('Task-Level Duration and Penalty Sub-Factor Distributions by Domain\n'
                 f'US National | Observed regime weights',
                 fontsize=16, fontweight='bold', y=1.01)
    fig.tight_layout(pad=2.0)
    out = GRAD_FIGS / "fig_unified_13_duration_penalties.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def save_results(all_fits, task_df):
    """Save fitted params and updated task data."""
    # Params YAML
    output = {
        "model": "P(D; cap, h, beta) * M(digi, reg, judg; w) — METR-locked",
        "metr_fixed": {"h50": float(METR_H50), "h80": float(METR_H80),
                       "cap_enable": CAP_ENABLE, "cap_avoid": CAP_AVOID},
        "thresholds": {"T_enable": T_ENABLE_DEFAULT, "T_avoid": T_AVOID_DEFAULT,
                       "T_rebound": T_REBOUND_DEFAULT},
        "regimes": {},
    }
    for geo in GEOS:
        if geo not in all_fits:
            continue
        output["regimes"][geo] = {}
        for rk in ["observed", "eloundou"]:
            output["regimes"][geo][rk] = {
                "params": {k: round(float(v), 4) for k, v in all_fits[geo][rk]["params"].items()},
                "kl": round(float(all_fits[geo][rk]["kl"]), 6),
                "spearman_rho": round(float(all_fits[geo][rk]["rho"]), 4),
            }

    with open(GRAD_DATA / "unified_fitted_params.yaml", "w") as f:
        yaml.dump(output, f, default_flow_style=False, sort_keys=False)
    print("Saved unified_fitted_params.yaml")

    # Task data with new ARE
    task_df.to_csv(GRAD_DATA / "geo_task_readiness_v2.csv", index=False)
    print(f"Saved geo_task_readiness_v2.csv ({len(task_df)} rows)")


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    print("Loading data...")
    task_df = rebuild_geo_task_data(
        GRAD_DATA / "geo_task_readiness.csv",
        GRAD_DATA / "task_demand_features.csv")
    print(f"  {len(task_df)} task rows with demand features")

    eloundou_map = build_eloundou_domain_map(PROJ_DATA / "onet_tasks_scored_with_durations.csv")
    print(f"  Eloundou gamma mapped to {len(eloundou_map)} domains "
          f"(range: {min(eloundou_map.values()):.3f}–{max(eloundou_map.values()):.3f})")

    # ── Fit both regimes per geo ──────────────────────────────────
    print(f"\nFitting (METR-locked: h50={METR_H50:.1f}min, h80={METR_H80:.1f}min)")
    all_fits = {}
    all_dom = {}

    for geo in GEOS:
        dom = prepare_domain_data(task_df, eloundou_map, geo)
        all_dom[geo] = dom

        print(f"\n  {GEO_LABELS[geo]}:")
        for regime_name, target_col, fit_mode in [
            ("observed",  "target_obs",      "relative"),
            ("eloundou",  "target_eloundou", "absolute"),
        ]:
            params, metric, rho, pred = fit_regime(dom, target_col, mode=fit_mode)
            metric_label = "MSE" if fit_mode == "absolute" else "KL"
            print(f"    {regime_name:10s}: β={params['beta']:.3f} "
                  f"w_p={params['w_phys']:.3f} w_f={params['w_fric']:.3f} "
                  f"w_j={params['w_judg']:.3f}  {metric_label}={metric:.5f} ρ={rho:.3f}")
            all_fits.setdefault(geo, {})[regime_name] = {
                "params": params, "kl": metric, "rho": rho, "pred": pred,
                "fit_mode": fit_mode}

    save_results(all_fits, task_df)

    # ── Figures ───────────────────────────────────────────────────
    print("\n--- Generating figures ---")
    fig00_success_probability_curves()
    fig01_are_distribution(task_df)
    fig02_fitted_params(all_fits)
    fig03_predicted_vs_actual(all_fits, all_dom)
    fig04_adoptability_comparison(task_df, all_fits)
    fig05_sensitivity_sweep(task_df, all_fits)
    fig06_regime_gap(task_df, all_fits)
    fig07_demand_feature_scatter(task_df)
    fig08_capability_scenarios(task_df, all_fits)
    fig09_energy_scatter(task_df, all_fits)
    fig10_energy_scatter_adoptability(task_df, all_fits)
    fig11_validation_and_sensitivity(task_df, all_fits, all_dom)
    fig12_task_readiness_diversity(task_df)
    fig13_duration_penalties(task_df, all_fits)

    print("\nDone.")


if __name__ == "__main__":
    main()
