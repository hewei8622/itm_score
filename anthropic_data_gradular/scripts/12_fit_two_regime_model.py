#!/usr/bin/env python3
"""
12_fit_two_regime_model.py — Fit METR Model to Two Adoption Regimes
====================================================================
Fits the same METR model structure to two target distributions:

  Observed regime: Penalty weights + horizons that best predict
    actual Claude AI usage (AEI Nov 2025 data).
  Theoretical regime: Penalty weights + horizons that best predict
    GenOE 10yr expert exposure forecasts.

Model: predicted_share ∝ P(D; cap, h, β) × M(digi, reg, judg; w) × n_tasks
  P = two-curve success probability (Enable vs Avoid/Rebound caps)
  M = combined penalty multiplier from 3 constraint channels

Fitted parameters: [w_phys, w_fric, w_judg, beta, log10(h50), log10(h80)]

The gap between the two parameter sets reveals:
  - Which constraints bind today vs in the future
  - How capability horizons translate to adoption
  - The path from current to future readiness

Produces: fig_fit_01 through fig_fit_05 + fitted parameter YAML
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
from scipy.optimize import differential_evolution
from scipy.stats import spearmanr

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

PARAM_NAMES = ["w_phys", "w_fric", "w_judg", "beta", "h50", "h80"]
PARAM_LABELS = ["Physicality\nPenalty", "Regulatory\nPenalty",
                "Judgment\nPenalty", "Decay\nExponent β",
                "h50 Horizon\n(minutes)", "h80 Horizon\n(minutes)"]

# Hand-tuned baseline from horizon_policy.yaml
HAND_TUNED = {
    "w_phys": 0.34, "w_fric": 1.86, "w_judg": 2.00,
    "beta": 1.0, "h50": 59.76, "h80": 9.79,
}

# Fitting bounds
BOUNDS = [
    (0.0, 2.0),   # w_phys
    (0.0, 3.0),   # w_fric
    (0.0, 3.0),   # w_judg
    (0.2, 2.5),   # beta
    (0.5, 3.5),   # log10(h50): 3 to 3162 min
    (-1.0, 2.5),  # log10(h80): 0.1 to 316 min
]


# ═══════════════════════════════════════════════════════════════════════
# Model & Fitting
# ═══════════════════════════════════════════════════════════════════════

def model_predict(params, dur, digi, reg, judg, is_enable, n_tasks):
    """
    Compute predicted usage share from model parameters.
    params = [w_phys, w_fric, w_judg, beta, log10_h50, log10_h80]
    """
    w_p, w_f, w_j, beta, log_h50, log_h80 = params
    h50 = 10 ** log_h50
    h80 = 10 ** log_h80

    # Two-curve success probability
    cap = np.where(is_enable, 0.5, 0.8)
    h = np.where(is_enable, h50, h80)
    d = np.maximum(dur, 1e-3)
    prob = cap * np.minimum(1.0, (h / d) ** beta)

    # Penalty multiplier
    m_p = 1.0 - (1.0 - np.clip(digi / 2.0 + 0.1, 0, 1)) * w_p
    m_r = 1.0 - 0.25 * (reg / 2.0) * w_f
    m_j = 1.0 - 0.3 * (judg / 2.0) * w_j
    M = np.clip(m_p * m_r * m_j, 0.01, 1.0)

    scores = prob * M * n_tasks
    return scores / scores.sum()


def kl_divergence(pred, target):
    """KL(target || pred)"""
    pred = np.clip(pred, 1e-10, None)
    target = np.clip(target, 1e-10, None)
    return np.sum(target * np.log(target / pred))


def prepare_domain_data(task_df, genoe_map, geo):
    """Aggregate task data to domain level for fitting."""
    g = task_df[task_df["geo"] == geo].copy()
    g["genoe_10yr"] = g["Domain"].map(genoe_map).fillna(0.30)

    dom = g.groupby("Domain").agg(
        usage_share=("usage_pct_norm", "sum"),
        mean_duration=("duration_min_median", "mean"),
        mean_digi=("digi", "mean"),
        mean_reg=("reg", "mean"),
        mean_judg=("judgment", "mean"),
        mean_prob=("model_success_prob_est", "mean"),
        genoe=("genoe_10yr", "first"),
        n_tasks=("Task", "count"),
        pct_enable=("ARE_Category", lambda x: (x == "Enable").mean()),
        pct_avoid=("ARE_Category", lambda x: (x == "Avoid").mean()),
        pct_rebound=("ARE_Category", lambda x: (x == "Rebound").mean()),
    ).reset_index()

    dom["is_enable"] = dom["pct_enable"] > 0.5

    # Target distributions
    dom["target_obs"] = dom["usage_share"] / dom["usage_share"].sum()
    genoe_weighted = dom["genoe"] * dom["n_tasks"]
    dom["target_genoe"] = genoe_weighted / genoe_weighted.sum()

    return dom


def fit_regime(dom, target_col, seed=42):
    """Fit model parameters to a target distribution."""
    dur = dom["mean_duration"].values
    digi = dom["mean_digi"].values
    reg = dom["mean_reg"].values
    judg = dom["mean_judg"].values
    is_enable = dom["is_enable"].values
    n_tasks = dom["n_tasks"].values
    target = dom[target_col].values

    def objective(params):
        pred = model_predict(params, dur, digi, reg, judg, is_enable, n_tasks)
        return kl_divergence(pred, target)

    result = differential_evolution(objective, BOUNDS, seed=seed,
                                     maxiter=2000, tol=1e-12, polish=True)

    pred = model_predict(result.x, dur, digi, reg, judg, is_enable, n_tasks)
    rho, pval = spearmanr(pred, target)

    params_dict = {
        "w_phys": result.x[0],
        "w_fric": result.x[1],
        "w_judg": result.x[2],
        "beta": result.x[3],
        "h50": 10 ** result.x[4],
        "h80": 10 ** result.x[5],
    }
    return params_dict, result.fun, rho, pred


# ═══════════════════════════════════════════════════════════════════════
# Visualizations
# ═══════════════════════════════════════════════════════════════════════

def fig01_parameter_comparison(all_fits):
    """Bar chart comparing fitted parameters across regimes and geos."""
    fig, axes = plt.subplots(2, 3, figsize=(18, 11))

    for ax, (pname, plabel) in zip(axes.flat, zip(PARAM_NAMES, PARAM_LABELS)):
        x_positions = []
        x_labels = []
        colors = []
        values = []
        pos = 0

        # Hand-tuned baseline
        x_positions.append(pos)
        x_labels.append("Hand-\ntuned")
        colors.append("#888888")
        values.append(HAND_TUNED[pname])
        pos += 1.5

        for geo in GEOS:
            if geo not in all_fits:
                continue
            # Observed
            x_positions.append(pos)
            x_labels.append(f"{GEO_LABELS[geo][:6]}\nObs")
            colors.append(GEO_COLORS[geo])
            values.append(all_fits[geo]["observed"]["params"][pname])
            pos += 0.7

            # GenOE
            x_positions.append(pos)
            x_labels.append(f"{GEO_LABELS[geo][:6]}\nGenOE")
            colors.append(GEO_COLORS[geo])
            values.append(all_fits[geo]["genoe"]["params"][pname])
            pos += 1.3

        bars = ax.bar(x_positions, values, width=0.6, color=colors,
                       edgecolor="#333", linewidth=0.5, alpha=0.85)

        # Hatch for GenOE bars
        for i, (xp, xl) in enumerate(zip(x_positions, x_labels)):
            if "GenOE" in xl:
                bars[i].set_hatch("//")
                bars[i].set_alpha(0.6)

        if pname in ("h50", "h80"):
            ax.set_yscale("log")

        ax.set_xticks(x_positions)
        ax.set_xticklabels(x_labels, fontsize=6.5, rotation=0)
        ax.set_title(plabel, fontsize=10, fontweight="bold")
        ax.grid(True, axis="y", ls=":", alpha=0.3)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Legend
    handles = [
        plt.Rectangle((0, 0), 1, 1, fc="#888", ec="#333", label="Hand-tuned"),
        plt.Rectangle((0, 0), 1, 1, fc="#1f77b4", ec="#333", label="Observed (solid)"),
        plt.Rectangle((0, 0), 1, 1, fc="#1f77b4", ec="#333", hatch="//",
                       alpha=0.6, label="GenOE future (hatched)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=10,
               bbox_to_anchor=(0.5, -0.03))

    fig.suptitle("Two-Regime Fitted Parameters: Observed (Today) vs GenOE (Future)\n"
                 "Same METR model structure, different fitted constraints per regime",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_fit_01_parameter_comparison.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig02_predicted_vs_actual(all_fits, all_dom_data):
    """Log-log scatter: predicted vs actual share for both regimes, per geo."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 14))

    for ax, geo in zip(axes.flat, GEOS):
        if geo not in all_fits:
            continue
        dom = all_dom_data[geo]

        ax.set_xscale("log")
        ax.set_yscale("log")

        # Observed
        pred_obs = all_fits[geo]["observed"]["pred"]
        target_obs = dom["target_obs"].values
        ax.scatter(target_obs, pred_obs, s=dom["n_tasks"] * 1.5,
                   c=GEO_COLORS[geo], alpha=0.7, edgecolors="#333",
                   linewidths=0.5, label=f"Observed (ρ={all_fits[geo]['observed']['rho']:.2f})",
                   zorder=3)

        # GenOE
        pred_gen = all_fits[geo]["genoe"]["pred"]
        target_gen = dom["target_genoe"].values
        ax.scatter(target_gen, pred_gen, s=dom["n_tasks"] * 1.5,
                   c=GEO_COLORS[geo], alpha=0.4, edgecolors="#333",
                   linewidths=0.5, marker="D",
                   label=f"GenOE (ρ={all_fits[geo]['genoe']['rho']:.2f})", zorder=3)

        # Domain labels for observed
        for i, row in dom.iterrows():
            if row["target_obs"] > 0.03 or row["n_tasks"] > 50:
                name = row["Domain"]
                if len(name) > 20:
                    name = name[:17] + "..."
                ax.annotate(name, xy=(target_obs[i], pred_obs[i]),
                            fontsize=5.5, xytext=(4, 3),
                            textcoords="offset points", alpha=0.7)

        lims = [5e-4, 0.5]
        ax.plot(lims, lims, "k--", alpha=0.3, lw=1)
        ax.set_xlim(lims)
        ax.set_ylim(lims)
        ax.set_xlabel("Target Share (log)", fontsize=9)
        ax.set_ylabel("Predicted Share (log)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]}", fontsize=11, fontweight="bold")
        ax.legend(fontsize=8, loc="upper left")
        ax.grid(True, ls=":", alpha=0.3, which="both")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle("Model Fit Quality: Predicted vs Target Share (Domain Level)\n"
                 "Circles = Observed regime, Diamonds = GenOE regime",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_fit_02_predicted_vs_actual.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig03_penalty_surface(all_fits):
    """
    Show how the penalty multiplier surface differs between regimes.
    2D heatmaps: reg vs judg with digi fixed at mean.
    """
    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    reg_range = np.linspace(0, 2, 50)
    judg_range = np.linspace(0, 2, 50)
    REG, JUDG = np.meshgrid(reg_range, judg_range)
    mean_digi = 1.5  # typical desk domain

    configs = [
        ("Hand-tuned", HAND_TUNED),
        ("Observed (US)", all_fits.get("US", {}).get("observed", {}).get("params", HAND_TUNED)),
        ("GenOE Future (US)", all_fits.get("US", {}).get("genoe", {}).get("params", HAND_TUNED)),
    ]

    for ax, (label, params) in zip(axes, configs):
        w_p = params["w_phys"]
        w_f = params["w_fric"]
        w_j = params["w_judg"]

        m_p = 1.0 - (1.0 - np.clip(mean_digi / 2.0 + 0.1, 0, 1)) * w_p
        m_r = 1.0 - 0.25 * (REG / 2.0) * w_f
        m_j = 1.0 - 0.3 * (JUDG / 2.0) * w_j
        M = np.clip(m_p * m_r * m_j, 0, 1)

        im = ax.contourf(REG, JUDG, M, levels=20, cmap="RdYlGn", vmin=0, vmax=1)
        ax.contour(REG, JUDG, M, levels=[0.3, 0.5, 0.7], colors="k",
                   linewidths=0.8, alpha=0.5)
        plt.colorbar(im, ax=ax, label="Penalty M", shrink=0.8)

        ax.set_xlabel("Regulatory Score", fontsize=10)
        ax.set_ylabel("Judgment Score", fontsize=10)
        ax.set_title(f"{label}\nw_p={params['w_phys']:.2f} w_f={params['w_fric']:.2f} "
                     f"w_j={params['w_judg']:.2f}",
                     fontsize=10, fontweight="bold")

    fig.suptitle("Penalty Multiplier Surface: Hand-tuned vs Fitted Regimes\n"
                 f"Fixed digi={mean_digi:.1f} (typical desk domain) | "
                 "Green=low penalty, Red=high penalty",
                 fontsize=13, fontweight="bold", y=1.05)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_fit_03_penalty_surface.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig04_scenario_interpolation(all_fits, all_dom_data, task_df, genoe_map):
    """
    Interpolate between observed and GenOE parameter sets.
    Show how domain shares and ARE composition change along the path.
    """
    geo = "US"
    if geo not in all_fits:
        return

    dom = all_dom_data[geo]
    dur = dom["mean_duration"].values
    digi = dom["mean_digi"].values
    reg = dom["mean_reg"].values
    judg = dom["mean_judg"].values
    is_enable = dom["is_enable"].values
    n_tasks = dom["n_tasks"].values

    obs_raw = all_fits[geo]["observed"]["params"]
    gen_raw = all_fits[geo]["genoe"]["params"]

    # Convert to raw param vectors (with log h50/h80)
    def to_vec(p):
        return np.array([p["w_phys"], p["w_fric"], p["w_judg"],
                         p["beta"], np.log10(p["h50"]), np.log10(p["h80"])])

    obs_vec = to_vec(obs_raw)
    gen_vec = to_vec(gen_raw)

    alphas = np.linspace(0, 1, 51)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 13), height_ratios=[1.2, 1])

    # Panel A: Top domain trajectories
    domain_traces = {d: [] for d in dom["Domain"]}
    for a in alphas:
        params_a = (1 - a) * obs_vec + a * gen_vec
        pred = model_predict(params_a, dur, digi, reg, judg, is_enable, n_tasks)
        for i, d in enumerate(dom["Domain"]):
            domain_traces[d].append(pred[i] * 100)

    ax1.set_yscale("log")
    # Plot all, highlight top 8
    top_domains = dom.nlargest(8, "usage_share")["Domain"].tolist()

    for d in dom["Domain"]:
        vals = domain_traces[d]
        if d in top_domains:
            # Determine ARE color
            row = dom[dom["Domain"] == d].iloc[0]
            if row["pct_enable"] > 0.5:
                color = COLOR_MAP["Enable"]
            elif row["pct_avoid"] > row["pct_rebound"]:
                color = COLOR_MAP["Avoid"]
            else:
                color = COLOR_MAP["Rebound"]
            ax1.plot(alphas, vals, color=color, lw=2, alpha=0.85)
            label = d[:25] + "..." if len(d) > 25 else d
            ax1.text(1.02, vals[-1], label, fontsize=6.5, va="center",
                     color=color, fontweight="bold", clip_on=False)
        else:
            ax1.plot(alphas, vals, color="#ccc", lw=0.5, alpha=0.4)

    ax1.set_xlabel("Interpolation α (0=Observed params → 1=GenOE params)", fontsize=10)
    ax1.set_ylabel("Predicted Domain Share % (log)", fontsize=10)
    ax1.set_title("Panel A: Domain Share Trajectories Under Parameter Interpolation (US)",
                   fontsize=11, fontweight="bold")
    ax1.set_xlim(0, 1)
    ax1.grid(True, ls=":", alpha=0.3, which="both")
    ax1.axvline(0, color="#d62728", lw=0.8, alpha=0.3)
    ax1.axvline(1, color="#1f77b4", lw=0.8, alpha=0.3)
    ylims = ax1.get_ylim()
    ax1.text(0.02, ylims[1] * 0.7, "Today\n(Obs. fit)", fontsize=8,
             color="#d62728", va="top", fontstyle="italic")
    ax1.text(0.95, ylims[1] * 0.7, "Future\n(GenOE fit)", fontsize=8,
             color="#1f77b4", va="top", ha="right", fontstyle="italic")

    # Panel B: ARE composition along interpolation path
    # Weight by predicted share × ARE fractions
    avoid_ts, rebound_ts, enable_ts = [], [], []
    for a in alphas:
        params_a = (1 - a) * obs_vec + a * gen_vec
        pred = model_predict(params_a, dur, digi, reg, judg, is_enable, n_tasks)
        total = pred.sum()
        a_pct = np.sum(pred * dom["pct_avoid"].values) / total
        r_pct = np.sum(pred * dom["pct_rebound"].values) / total
        e_pct = np.sum(pred * dom["pct_enable"].values) / total
        avoid_ts.append(a_pct * 100)
        rebound_ts.append(r_pct * 100)
        enable_ts.append(e_pct * 100)

    ax2.stackplot(alphas,
                  avoid_ts, rebound_ts, enable_ts,
                  labels=["Avoid", "Rebound", "Enable"],
                  colors=[COLOR_MAP["Avoid"], COLOR_MAP["Rebound"],
                          COLOR_MAP["Enable"]],
                  alpha=0.8)

    ax2.set_xlabel("Parameter Interpolation α (0=Observed → 1=GenOE Future)",
                    fontsize=10)
    ax2.set_ylabel("ARE Composition %", fontsize=10)
    ax2.set_title("Panel B: ARE Composition Shift Under Fitted Parameter Interpolation (US)",
                   fontsize=11, fontweight="bold")
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 100)
    ax2.legend(loc="center right", fontsize=9)
    ax2.grid(True, ls=":", alpha=0.2)

    # Annotate endpoints
    ax2.text(0.03, 0.97,
             f"Today: A={avoid_ts[0]:.1f}%  R={rebound_ts[0]:.1f}%  E={enable_ts[0]:.1f}%",
             transform=ax2.transAxes, fontsize=8, va="top", color="white",
             fontweight="bold",
             bbox=dict(fc="#333", alpha=0.7, boxstyle="round,pad=0.3"))
    ax2.text(0.97, 0.97,
             f"Future: A={avoid_ts[-1]:.1f}%  R={rebound_ts[-1]:.1f}%  E={enable_ts[-1]:.1f}%",
             transform=ax2.transAxes, fontsize=8, va="top", ha="right",
             color="white", fontweight="bold",
             bbox=dict(fc="#333", alpha=0.7, boxstyle="round,pad=0.3"))

    fig.suptitle("Fitted Two-Regime Model: Parameter Interpolation (Observed → GenOE)\n"
                 "Penalty weights and horizons smoothly transition between regimes",
                 fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_fit_04_interpolation.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def fig05_residual_analysis(all_fits, all_dom_data):
    """
    Residual analysis: which domains are over/under-predicted?
    Reveals model blind spots and domain-specific factors.
    """
    fig, axes = plt.subplots(2, 2, figsize=(18, 14))

    for ax, geo in zip(axes.flat, GEOS):
        if geo not in all_fits:
            continue
        dom = all_dom_data[geo]
        pred_obs = all_fits[geo]["observed"]["pred"]
        target_obs = dom["target_obs"].values

        # Residual: log ratio
        residuals = np.log2(pred_obs / np.clip(target_obs, 1e-10, None))

        # Sort by residual magnitude
        order = np.argsort(residuals)
        sorted_domains = dom["Domain"].values[order]
        sorted_resid = residuals[order]

        # Determine ARE colors
        colors = []
        for _, row in dom.iloc[order].iterrows():
            if row["pct_enable"] > 0.5:
                colors.append(COLOR_MAP["Enable"])
            elif row["pct_avoid"] > row["pct_rebound"]:
                colors.append(COLOR_MAP["Avoid"])
            else:
                colors.append(COLOR_MAP["Rebound"])

        short_names = [d[:22] + "..." if len(d) > 22 else d for d in sorted_domains]
        bars = ax.barh(range(len(sorted_resid)), sorted_resid, color=colors,
                       edgecolor="#333", linewidth=0.4, alpha=0.8)

        ax.axvline(0, color="k", lw=1, alpha=0.5)
        ax.set_yticks(range(len(short_names)))
        ax.set_yticklabels(short_names, fontsize=6)
        ax.set_xlabel("Residual: log₂(Predicted/Observed)", fontsize=9)
        ax.set_title(f"{GEO_LABELS[geo]} — Observed Regime Residuals",
                     fontsize=10, fontweight="bold")

        # Annotate
        ax.text(0.02, 0.02, "← Model under-predicts\n   (more used than expected)",
                transform=ax.transAxes, fontsize=7, color="#666", va="bottom")
        ax.text(0.98, 0.02, "Model over-predicts →\n(less used than expected)",
                transform=ax.transAxes, fontsize=7, color="#666",
                va="bottom", ha="right")

        ax.grid(True, axis="x", ls=":", alpha=0.3)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle("Residual Analysis: Which Domains the Model Gets Wrong\n"
                 "Negative = under-predicted (adoption exceeds model), "
                 "Positive = over-predicted",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = GRAD_FIGS / "fig_fit_05_residuals.png"
    plt.savefig(out, dpi=250, bbox_inches="tight")
    plt.close()
    print(f"Saved {out.name}")


def save_fitted_params(all_fits):
    """Save fitted parameters as YAML for downstream use."""
    output = {
        "description": "Two-regime fitted METR model parameters",
        "model": "P(D; cap, h, beta) * M(digi, reg, judg; w_phys, w_fric, w_judg) * n_tasks",
        "regimes": {},
    }
    for geo in GEOS:
        if geo not in all_fits:
            continue
        output["regimes"][geo] = {
            "observed": {
                "params": {k: round(float(v), 4) for k, v in all_fits[geo]["observed"]["params"].items()},
                "kl_divergence": round(float(all_fits[geo]["observed"]["kl"]), 6),
                "spearman_rho": round(float(all_fits[geo]["observed"]["rho"]), 4),
            },
            "genoe_future": {
                "params": {k: round(float(v), 4) for k, v in all_fits[geo]["genoe"]["params"].items()},
                "kl_divergence": round(float(all_fits[geo]["genoe"]["kl"]), 6),
                "spearman_rho": round(float(all_fits[geo]["genoe"]["rho"]), 4),
            },
        }
    output["hand_tuned_baseline"] = {k: float(v) for k, v in HAND_TUNED.items()}

    out_path = GRAD_DATA / "two_regime_fitted_params.yaml"
    with open(out_path, "w") as f:
        yaml.dump(output, f, default_flow_style=False, sort_keys=False)
    print(f"Saved {out_path.name}")


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    os.makedirs(GRAD_FIGS, exist_ok=True)

    print("Loading data...")
    task_df = pd.read_csv(GRAD_DATA / "geo_task_readiness.csv")
    genoe_df = pd.read_csv(PROJ_DATA / "domain_validation_metrics_joined.csv")
    genoe_map = genoe_df.set_index("domain")["genoe_exposure_10yr"].dropna().to_dict()

    all_fits = {}
    all_dom_data = {}

    for geo in GEOS:
        print(f"\n{'='*60}")
        print(f"Fitting {GEO_LABELS[geo]} ({geo})")
        print("=" * 60)

        dom = prepare_domain_data(task_df, genoe_map, geo)
        all_dom_data[geo] = dom

        # Fit observed regime
        print("  Fitting OBSERVED regime...")
        obs_params, obs_kl, obs_rho, obs_pred = fit_regime(dom, "target_obs", seed=42)
        print(f"    w_phys={obs_params['w_phys']:.3f}  w_fric={obs_params['w_fric']:.3f}  "
              f"w_judg={obs_params['w_judg']:.3f}")
        print(f"    beta={obs_params['beta']:.3f}  h50={obs_params['h50']:.1f}min  "
              f"h80={obs_params['h80']:.1f}min")
        print(f"    KL={obs_kl:.6f}  Spearman={obs_rho:.4f}")

        # Fit GenOE regime
        print("  Fitting GenOE THEORETICAL regime...")
        gen_params, gen_kl, gen_rho, gen_pred = fit_regime(dom, "target_genoe", seed=42)
        print(f"    w_phys={gen_params['w_phys']:.3f}  w_fric={gen_params['w_fric']:.3f}  "
              f"w_judg={gen_params['w_judg']:.3f}")
        print(f"    beta={gen_params['beta']:.3f}  h50={gen_params['h50']:.1f}min  "
              f"h80={gen_params['h80']:.1f}min")
        print(f"    KL={gen_kl:.6f}  Spearman={gen_rho:.4f}")

        all_fits[geo] = {
            "observed": {"params": obs_params, "kl": obs_kl, "rho": obs_rho, "pred": obs_pred},
            "genoe": {"params": gen_params, "kl": gen_kl, "rho": gen_rho, "pred": gen_pred},
        }

    save_fitted_params(all_fits)

    print("\n--- Generating figures ---")
    fig01_parameter_comparison(all_fits)
    fig02_predicted_vs_actual(all_fits, all_dom_data)
    fig03_penalty_surface(all_fits)
    fig04_scenario_interpolation(all_fits, all_dom_data, task_df, genoe_map)
    fig05_residual_analysis(all_fits, all_dom_data)

    print("\nDone.")


if __name__ == "__main__":
    main()
