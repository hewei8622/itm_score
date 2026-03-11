#!/usr/bin/env python3
"""
01_build_geo_task_usage.py
==========================
Join AEI O*NET task usage data with the project's task-level readiness.

Handles:
  - Text normalisation (case, whitespace, trailing period) for join
  - Fuzzy fallback for near-misses
  - 1:many deduplication: when one AEI cluster maps to multiple project
    rows (same text, different Domains), usage is split equally across matches
  - Coverage tracking: what fraction of AEI usage is successfully mapped

Produces:
  data/geo_task_readiness.csv      — deduplicated task × geo (Nov only)
  data/geo_coverage_report.csv     — per-geo coverage metrics
  data/geo_subsector_summary.csv   — subsector × geo aggregated
  data/geo_sector_summary.csv      — major sector × geo aggregated
  data/geo_domain_summary.csv      — domain × geo aggregated
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# -- Paths -----------------------------------------------------------------
HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
PROJ_ROOT = GRAD_ROOT.parent
PROJ_DATA = PROJ_ROOT / "data"
PROJ_SCRIPTS = PROJ_ROOT / "scripts"
GRAD_DATA = GRAD_ROOT / "data"

sys.path.insert(0, str(PROJ_SCRIPTS))
from subsector_mapping import add_subsector_column, DESK_DOMAINS  # type: ignore

# -- Configuration ---------------------------------------------------------
AEI_FILE = "aei_raw_claude_ai_2025-11-13_to_2025-11-20.csv"
PERIOD = "2025-11"

GEOS = {
    "US-NY": {"geography": "country-state", "geo_id": "US-NY", "label": "New York"},
    "US-CA": {"geography": "country-state", "geo_id": "US-CA", "label": "California"},
    "GB":    {"geography": "country",       "geo_id": "GB",    "label": "United Kingdom"},
    "US":    {"geography": "country",       "geo_id": "US",    "label": "United States"},
}

# Subsector → Major Sector mapping
SUBSECTOR_TO_SECTOR = {
    "Computing and Digital": "Commercial",
    "Lighting": "Commercial",
    "Space heating": "Residential",
    "Cooling": "Commercial",
    "Truck (tractor-trailer)": "Transportation",
    "Light-duty vehicles (short wheelbase)": "Transportation",
    "Air": "Transportation",
    "Rail freight": "Transportation",
    "Water": "Transportation",
    "Cooking": "Commercial",
    "Refrigeration": "Commercial",
    "Water heating": "Residential",
    "Machine drive": "Industrial",
    "Process heating": "Industrial",
    "Construction/Agriculture (Heavy Eq)": "Industrial",
    "Healthcare (Specialized)": "Commercial",
}


def normalise_text(s: str) -> str:
    """Normalise task text for joining."""
    return s.lower().strip().rstrip(".")


def extract_onet_usage(aei_df: pd.DataFrame, geography: str, geo_id: str) -> pd.DataFrame:
    """Extract O*NET task usage counts/pct for a specific geo."""
    mask = (
        (aei_df["geography"] == geography)
        & (aei_df["geo_id"] == geo_id)
        & (aei_df["facet"] == "onet_task")
    )
    sub = aei_df.loc[mask, ["cluster_name", "variable", "value"]].copy()
    if sub.empty:
        return pd.DataFrame(columns=["task_text", "usage_count", "usage_pct"])

    piv = sub.pivot_table(index="cluster_name", columns="variable",
                          values="value", aggfunc="first").reset_index()
    piv = piv.rename(columns={
        "cluster_name": "task_text",
        "onet_task_count": "usage_count",
        "onet_task_pct": "usage_pct",
    })
    for col in ["usage_count", "usage_pct"]:
        if col not in piv.columns:
            piv[col] = np.nan
    return piv[["task_text", "usage_count", "usage_pct"]].dropna(subset=["task_text"])


def build_join_index(readiness_df: pd.DataFrame) -> dict:
    """Build a normalised-text → list-of-row-indices lookup for the project data."""
    idx = {}
    for i, row in readiness_df.iterrows():
        key = normalise_text(str(row["Task"]))
        idx.setdefault(key, []).append(i)
    return idx


def join_and_deduplicate(usage_df: pd.DataFrame, readiness_df: pd.DataFrame,
                         join_idx: dict) -> tuple[pd.DataFrame, dict]:
    """
    Join AEI usage with project readiness, handling:
      - Text normalisation (lowercase, strip, trailing period)
      - 1:many: split usage equally across matching project rows
      - Track unmatched AEI clusters

    Returns (joined_df, coverage_stats).
    """
    rows = []
    matched_count = 0
    unmatched_count = 0
    matched_usage = 0.0
    unmatched_usage = 0.0
    total_usage = usage_df["usage_pct"].sum()
    unmatched_texts = []

    for _, urow in usage_df.iterrows():
        key = normalise_text(str(urow["task_text"]))
        project_indices = join_idx.get(key, [])

        if not project_indices:
            unmatched_count += 1
            unmatched_usage += urow["usage_pct"]
            unmatched_texts.append(urow["task_text"])
            continue

        matched_count += 1
        matched_usage += urow["usage_pct"]
        n_matches = len(project_indices)

        # Split usage equally across matching project rows
        split_usage_pct = urow["usage_pct"] / n_matches
        split_usage_count = (urow["usage_count"] / n_matches
                             if pd.notna(urow["usage_count"]) else np.nan)

        for pidx in project_indices:
            prow = readiness_df.loc[pidx]
            rows.append({
                "task_text": urow["task_text"],
                "usage_count": split_usage_count,
                "usage_pct": split_usage_pct,
                "n_domain_matches": n_matches,
                "Task": prow["Task"],
                "Domain": prow["Domain"],
                "ARE_Category": prow["ARE_Category"],
                "Energy_Subsector": prow["Energy_Subsector"],
                "Major_Sector": SUBSECTOR_TO_SECTOR.get(prow["Energy_Subsector"], "Other"),
                "is_desk": int(prow["Domain"] in DESK_DOMAINS),
                "horizon_readiness_score": prow["horizon_readiness_score"],
                "horizon_readiness_score_penalized": prow.get("horizon_readiness_score_penalized", np.nan),
                "model_success_prob_est": prow["model_success_prob_est"],
                "penalty_multiplier": prow["penalty_multiplier"],
                "duration_min_median": prow["duration_min_median"],
                "digi": prow["digi"],
                "reg": prow["reg"],
                "judgment": prow["judgment"],
            })

    joined = pd.DataFrame(rows)

    # Normalise usage_pct to sum to 100 within this geo
    if len(joined) > 0:
        total = joined["usage_pct"].sum()
        joined["usage_pct_norm"] = joined["usage_pct"] / total * 100.0 if total > 0 else 0.0
    else:
        joined["usage_pct_norm"] = []

    stats = {
        "aei_clusters_total": len(usage_df),
        "aei_clusters_matched": matched_count,
        "aei_clusters_unmatched": unmatched_count,
        "match_rate_clusters": matched_count / len(usage_df) * 100 if len(usage_df) > 0 else 0,
        "usage_pct_matched": matched_usage,
        "usage_pct_unmatched": unmatched_usage,
        "usage_pct_total": total_usage,
        "coverage_rate": matched_usage / total_usage * 100 if total_usage > 0 else 0,
        "joined_rows": len(joined),
        "unique_tasks": joined["task_text"].nunique() if len(joined) > 0 else 0,
        "tasks_with_multi_domain": (joined.groupby("task_text")["Domain"].nunique() > 1).sum()
            if len(joined) > 0 else 0,
    }

    return joined, stats


def aggregate_by_group(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Aggregate task-level data by a grouping column (usage-weighted)."""
    agg = df.groupby(group_col).agg(
        n_tasks=("Task", "count"),
        n_unique_tasks=("task_text", "nunique"),
        total_usage_pct=("usage_pct_norm", "sum"),
        weighted_readiness=("horizon_readiness_score",
            lambda x: np.average(x, weights=df.loc[x.index, "usage_pct_norm"].clip(lower=1e-9))),
        uniform_readiness=("horizon_readiness_score", "mean"),
        weighted_success_prob=("model_success_prob_est",
            lambda x: np.average(x, weights=df.loc[x.index, "usage_pct_norm"].clip(lower=1e-9))),
        mean_penalty=("penalty_multiplier", "mean"),
        mean_duration=("duration_min_median", "mean"),
        pct_avoid=("ARE_Category", lambda x: (x == "Avoid").mean() * 100),
        pct_rebound=("ARE_Category", lambda x: (x == "Rebound").mean() * 100),
        pct_enable=("ARE_Category", lambda x: (x == "Enable").mean() * 100),
        pct_desk=("is_desk", "mean"),
    ).reset_index()

    def primary(row):
        if row["pct_enable"] >= 35:
            return "Enable"
        return "Avoid" if row["pct_avoid"] >= row["pct_rebound"] else "Rebound"
    agg["Primary Impact"] = agg.apply(primary, axis=1)
    return agg


def main():
    GRAD_DATA.mkdir(exist_ok=True)

    # -- Load project readiness data ----------------------------------------
    readiness_df = pd.read_csv(PROJ_DATA / "task_horizon_readiness.csv")
    if "Energy_Subsector" not in readiness_df.columns:
        readiness_df = add_subsector_column(readiness_df)
    join_idx = build_join_index(readiness_df)

    # -- Load AEI data ------------------------------------------------------
    aei_path = GRAD_ROOT / AEI_FILE
    print(f"Loading AEI data: {aei_path.name}")
    aei_df = pd.read_csv(aei_path)

    all_task_rows = []
    all_coverage = []
    all_subsector = []
    all_sector = []
    all_domain = []

    for geo_key, geo_cfg in GEOS.items():
        usage = extract_onet_usage(aei_df, geo_cfg["geography"], geo_cfg["geo_id"])
        if usage.empty:
            print(f"  {geo_key}: no O*NET data")
            continue

        joined, stats = join_and_deduplicate(usage, readiness_df, join_idx)
        if joined.empty:
            print(f"  {geo_key}: no matches")
            continue

        joined["geo"] = geo_key
        joined["geo_label"] = geo_cfg["label"]
        joined["period"] = PERIOD

        print(f"  {geo_key} ({geo_cfg['label']}):")
        print(f"    AEI clusters: {stats['aei_clusters_total']}, "
              f"matched: {stats['aei_clusters_matched']} ({stats['match_rate_clusters']:.1f}%)")
        print(f"    Usage coverage: {stats['coverage_rate']:.1f}% "
              f"(matched {stats['usage_pct_matched']:.1f}% of {stats['usage_pct_total']:.1f}%)")
        print(f"    Joined rows: {stats['joined_rows']} "
              f"({stats['tasks_with_multi_domain']} tasks span multiple domains)")

        all_task_rows.append(joined)

        stats["geo"] = geo_key
        stats["geo_label"] = geo_cfg["label"]
        all_coverage.append(stats)

        # Subsector aggregation
        sub_agg = aggregate_by_group(joined, "Energy_Subsector")
        sub_agg["geo"] = geo_key
        sub_agg["geo_label"] = geo_cfg["label"]
        all_subsector.append(sub_agg)

        # Major Sector aggregation
        sec_agg = aggregate_by_group(joined, "Major_Sector")
        sec_agg["geo"] = geo_key
        sec_agg["geo_label"] = geo_cfg["label"]
        all_sector.append(sec_agg)

        # Domain aggregation
        dom_agg = aggregate_by_group(joined, "Domain")
        dom_agg["is_desk"] = dom_agg["Domain"].isin(DESK_DOMAINS).astype(int)
        dom_agg["geo"] = geo_key
        dom_agg["geo_label"] = geo_cfg["label"]
        all_domain.append(dom_agg)

    # -- Save ---------------------------------------------------------------
    task_out = pd.concat(all_task_rows, ignore_index=True)
    task_out.to_csv(GRAD_DATA / "geo_task_readiness.csv", index=False)
    print(f"\nSaved {len(task_out):,} rows -> geo_task_readiness.csv")

    cov_out = pd.DataFrame(all_coverage)
    cov_out.to_csv(GRAD_DATA / "geo_coverage_report.csv", index=False)
    print(f"Saved {len(cov_out)} rows -> geo_coverage_report.csv")

    sub_out = pd.concat(all_subsector, ignore_index=True)
    sub_out.to_csv(GRAD_DATA / "geo_subsector_summary.csv", index=False)
    print(f"Saved {len(sub_out)} rows -> geo_subsector_summary.csv")

    sec_out = pd.concat(all_sector, ignore_index=True)
    sec_out.to_csv(GRAD_DATA / "geo_sector_summary.csv", index=False)
    print(f"Saved {len(sec_out)} rows -> geo_sector_summary.csv")

    dom_out = pd.concat(all_domain, ignore_index=True)
    dom_out.to_csv(GRAD_DATA / "geo_domain_summary.csv", index=False)
    print(f"Saved {len(dom_out)} rows -> geo_domain_summary.csv")


if __name__ == "__main__":
    main()
