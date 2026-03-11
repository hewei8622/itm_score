#!/usr/bin/env python3
"""
20_score_demand_features.py — Score demand-side features for all O*NET tasks
=============================================================================
Scores two demand-side features per task using keyword heuristics:

  demand_bound:      "open" or "bounded"
    Open = demand volume has no natural ceiling, scales with cost reduction.
    Bounded = demand volume capped by external constraints.

  demand_elasticity: "elastic" or "inelastic"
    Elastic = cheaper/faster execution leads to more volume.
    Inelastic = same volume regardless of cost/speed.

These features, combined with deployment-side features (digi, reg, judgment,
duration), drive the unified ARE classification:
  open                    → Enable
  bounded + inelastic     → Avoid
  bounded + elastic       → Rebound

Inputs:  data/onet_tasks_scored_with_durations.csv  (project-level)
Outputs: data/task_demand_features.csv              (gradular data/)
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
GRAD_DATA = GRAD_ROOT / "data"
PROJ_ROOT = GRAD_ROOT.parent
PROJ_DATA = PROJ_ROOT / "data"


# ═══════════════════════════════════════════════════════════════════════
# Keyword Banks — Demand Side
# ═══════════════════════════════════════════════════════════════════════

# OPEN demand: task output has no natural volume ceiling.
# Creative, generative, analytical, exploratory work — more is always possible.
OPEN_KEYWORDS = re.compile(
    r'\b('
    # Creative / generative
    r'create|generate|write|author|draft|compose|design|develop'
    r'|illustrate|choreograph|direct|produce|animate|render'
    r'|brainstorm|ideate|conceptualize|envision|imagine'
    # Research / exploratory
    r'|research|experiment|explore|investigate|discover|analyze'
    r'|study|synthesize|theorize|hypothesize|formulate|model'
    # Software / code
    r'|code|program|build|architect|engineer|implement|refactor|debug'
    r'|integrate|configure|customize|automate|script|deploy'
    # Content / communication
    r'|publish|present|campaign|pitch|promote|advertise|market'
    r'|content|media|blog|article|report|document|proposal|plan'
    r'|strategy|forecast|simulate|optimize|improve|enhance|innovate'
    # Data / analysis (open-ended exploration)
    r'|mine.*data|explore.*data|discover.*pattern|identify.*trend'
    r'|predict|recommend|personalize|curate|suggest'
    r')\b', re.IGNORECASE
)

# BOUNDED demand: task output capped by external constraints.
# Fixed processes, compliance, maintenance, defined service loads.
BOUNDED_KEYWORDS = re.compile(
    r'\b('
    # Compliance / regulatory (bounded by # of regulations, filings)
    r'comply|certify|authorize|license|permit|file|register|renew'
    r'|audit|verify|validate|reconcile|attest|notarize'
    # Scheduled / periodic tasks (bounded by calendar)
    r'|schedule|roster|payroll|inventory|stocktake|count|tally'
    r'|annual|monthly|weekly|quarterly|periodic|routine'
    # Maintenance / inspection (bounded by # of assets/facilities)
    r'|inspect|maintain|service|repair|replace|calibrate|overhaul'
    r'|clean|sanitize|sterilize|disinfect'
    # Patient / client caseload (bounded by population)
    r'|diagnose|treat|prescribe|triage|nurse|medicate|immunize'
    r'|counsel|therapy|rehabilitate'
    # Education (bounded by enrollment)
    r'|teach|instruct|tutor|grade|enroll|admit|graduate'
    # Fixed operations (bounded by physical throughput)
    r'|operate.*(?:machine|equipment|vehicle|plant)'
    r'|load|unload|transport|deliver|ship|receive'
    r'|assemble|manufacture|fabricate|process.*(?:order|claim|application)'
    # Security / safety (bounded by # of sites/shifts)
    r'|guard|patrol|secure|monitor.*(?:camera|alarm|system)'
    r'|dispatch.*(?:emergency|officer|crew)'
    # Record-keeping (bounded by # of transactions)
    r'|record|log|archive|catalog|index|classify|sort|file'
    r'|transcribe|enter.*data|update.*record'
    r')\b', re.IGNORECASE
)

# ELASTIC demand: cheaper execution → more volume.
# Tasks where reduced cost/time directly drives more activity.
ELASTIC_KEYWORDS = re.compile(
    r'\b('
    # Content at scale (more content when cheaper)
    r'generate|create.*content|produce.*(?:report|article|post|video|graphic)'
    r'|write.*(?:copy|email|message|response|summary|brief)'
    # Outreach / communication (more outreach when cheaper)
    r'|contact|reach|engage|solicit|prospect|follow.up|outreach'
    r'|respond.*(?:inquiry|question|request|complaint|ticket)'
    r'|email|message|notify|alert|remind|communicate'
    # Analysis at scale (more analysis when cheaper)
    r'|analyze|screen|scan|review.*(?:document|application|resume|case)'
    r'|search|query|filter|rank|score|evaluate.*(?:candidate|option|proposal)'
    # Sales / marketing (more activity when cheaper)
    r'|sell|market|advertise|promote|pitch|demo|present.*(?:product|service)'
    r'|customize|personalize|recommend|suggest|upsell|cross.sell'
    # Data processing at scale
    r'|process|batch|convert|transform|extract|parse|scrape|crawl'
    r'|translate|transcribe|digitize|annotate|label|tag|categorize'
    # Testing / QA (more testing when cheaper)
    r'|test|check|validate|verify|qa|quality'
    r')\b', re.IGNORECASE
)

# INELASTIC demand: same volume regardless of cost.
# Tasks where volume is externally determined, not cost-driven.
INELASTIC_KEYWORDS = re.compile(
    r'\b('
    # Fixed regulatory / compliance (must do exactly N filings)
    r'comply|certify|file.*(?:tax|report|claim|return)'
    r'|audit|attest|notarize|license|permit|register'
    r'|annual.*(?:report|review|filing|inspection)'
    # Fixed medical (patient volume set by population health)
    r'|diagnose|treat|prescribe|surgery|operate.*patient'
    r'|triage|emergency|acute|chronic|routine.*(?:exam|checkup|physical)'
    # Fixed infrastructure (# assets determines volume)
    r'|maintain|repair|replace|service.*(?:equipment|facility|vehicle|system)'
    r'|inspect.*(?:building|bridge|facility|equipment|site|plant)'
    r'|calibrate|overhaul|refurbish'
    # Fixed enrollment / caseload
    r'|enroll|admit|graduate|assign.*(?:case|student|patient)'
    r'|payroll|benefits|reimburse|compensate'
    # Fixed operations (throughput-limited)
    r'|operate.*(?:machine|plant|reactor|boiler|furnace|turbine)'
    r'|pilot|navigate|steer|drive.*(?:bus|truck|train|vehicle)'
    r'|guard|patrol|secure|dispatch'
    # Fixed legal (case-driven)
    r'|adjudicate|arbitrate|sentence|arraign|indict|depose'
    r')\b', re.IGNORECASE
)


# ═══════════════════════════════════════════════════════════════════════
# Domain-level defaults (fallback when keywords are ambiguous)
# ═══════════════════════════════════════════════════════════════════════

# Domains that are predominantly open-demand
OPEN_DOMAINS = {
    'Software engineering', 'Academic research', 'Data analysis and BI',
    'Arts, Media, and Entertainment', 'Gaming and interactive media',
    'Document and presentation creation', 'Marketing and copywriting',
}

# Domains that are predominantly bounded + elastic (rebound-prone)
BOUNDED_ELASTIC_DOMAINS = {
    'Sales and CRM', 'E-commerce operations', 'Customer service',
    'Back-office automation',
}

# Domains that are predominantly bounded + inelastic (avoid)
BOUNDED_INELASTIC_DOMAINS = {
    'Medicine and healthcare', 'Healthcare Physical Support',
    'Legal', 'Protective Service', 'Education and tutoring',
    'Construction and Extraction', 'Transportation and Material Moving',
    'Installation, Maintenance, and Repair', 'Building and Grounds Cleaning',
    'Production', 'Farming, Fishing, and Forestry',
    'Food Preparation and Serving', 'Personal Care and Service',
}


# ═══════════════════════════════════════════════════════════════════════
# Scoring Functions
# ═══════════════════════════════════════════════════════════════════════

def score_demand_bound(task_text: str, domain: str) -> str:
    """Classify demand as 'open' or 'bounded'."""
    text = str(task_text).lower()

    open_hits = len(OPEN_KEYWORDS.findall(text))
    bounded_hits = len(BOUNDED_KEYWORDS.findall(text))

    if open_hits > 0 and bounded_hits == 0:
        return "open"
    if bounded_hits > 0 and open_hits == 0:
        return "bounded"
    if open_hits > 0 and bounded_hits > 0:
        return "open" if open_hits > bounded_hits else "bounded"

    # Fallback to domain
    if domain in OPEN_DOMAINS:
        return "open"
    return "bounded"


def score_demand_elasticity(task_text: str, domain: str) -> str:
    """Classify demand as 'elastic' or 'inelastic'."""
    text = str(task_text).lower()

    elastic_hits = len(ELASTIC_KEYWORDS.findall(text))
    inelastic_hits = len(INELASTIC_KEYWORDS.findall(text))

    if elastic_hits > 0 and inelastic_hits == 0:
        return "elastic"
    if inelastic_hits > 0 and elastic_hits == 0:
        return "inelastic"
    if elastic_hits > 0 and inelastic_hits > 0:
        return "elastic" if elastic_hits > inelastic_hits else "inelastic"

    # Fallback to domain
    if domain in BOUNDED_ELASTIC_DOMAINS:
        return "elastic"
    if domain in OPEN_DOMAINS:
        return "elastic"  # open domains tend to be elastic
    return "inelastic"


def classify_are_demand(demand_bound: str, demand_elasticity: str) -> str:
    """
    Derive ARE category purely from demand-side features.
    open                   → Enable
    bounded + inelastic    → Avoid
    bounded + elastic      → Rebound
    """
    if demand_bound == "open":
        return "Enable"
    if demand_elasticity == "inelastic":
        return "Avoid"
    return "Rebound"


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    GRAD_DATA.mkdir(exist_ok=True)

    # Load scored tasks
    task_path = PROJ_DATA / "onet_tasks_scored_with_durations.csv"
    df = pd.read_csv(task_path)
    print(f"Loaded {len(df):,} tasks from {task_path.name}")

    # Score demand features
    df["demand_bound"] = [score_demand_bound(t, d) for t, d in zip(df["Task"], df["Domain"])]
    df["demand_elasticity"] = [score_demand_elasticity(t, d) for t, d in zip(df["Task"], df["Domain"])]
    df["ARE_demand"] = [classify_are_demand(b, e) for b, e in zip(df["demand_bound"], df["demand_elasticity"])]

    # Summary
    print(f"\nDemand Bound:      {df['demand_bound'].value_counts().to_dict()}")
    print(f"Demand Elasticity: {df['demand_elasticity'].value_counts().to_dict()}")
    print(f"\nARE (demand-derived):")
    for cat in ["Enable", "Avoid", "Rebound"]:
        n = (df["ARE_demand"] == cat).sum()
        print(f"  {cat:10s}: {n:5d} ({n/len(df)*100:.1f}%)")

    # Compare with old keyword-based ARE
    import sys
    sys.path.insert(0, str(PROJ_ROOT / "scripts"))
    from are_classification import classify_are_task
    df["ARE_keyword"] = [classify_are_task(t, d) for t, d in zip(df["Task"], df["Domain"])]

    agree = (df["ARE_demand"] == df["ARE_keyword"]).sum()
    print(f"\nAgreement with keyword ARE: {agree}/{len(df)} ({agree/len(df)*100:.1f}%)")

    # Cross-tab
    ct = pd.crosstab(df["ARE_keyword"], df["ARE_demand"], margins=True)
    print(f"\nCross-tab (rows=keyword, cols=demand):")
    print(ct)

    # Per-domain breakdown
    print(f"\nPer-domain ARE distribution (demand-derived):")
    dom = df.groupby("Domain")["ARE_demand"].value_counts().unstack(fill_value=0)
    dom["total"] = dom.sum(axis=1)
    for cat in ["Enable", "Avoid", "Rebound"]:
        if cat in dom.columns:
            dom[f"pct_{cat}"] = (dom[cat] / dom["total"] * 100).round(1)
    print(dom.to_string())

    # Save
    out_cols = ["Domain", "Task", "demand_bound", "demand_elasticity", "ARE_demand"]
    out_path = GRAD_DATA / "task_demand_features.csv"
    df[out_cols].to_csv(out_path, index=False)
    print(f"\nSaved {len(df)} rows → {out_path.name}")

    # Also save full task data with demand features for downstream
    full_out = GRAD_DATA / "tasks_scored_full.csv"
    df.to_csv(full_out, index=False)
    print(f"Saved {len(df)} rows → {full_out.name}")


if __name__ == "__main__":
    main()
