#!/usr/bin/env python3
"""
30_build_itm_task_bank.py

Builds the curated data bundle for ITM Profiler v2:
  1. domain_profiles.json  — 29 domains with readiness, ARE mix, tier, descriptions
  2. task_bank.json        — ~5 discriminative tasks per domain, scored & ranked
  3. domain_adjacency.json — domain similarity map based on ARE profile distance

Inputs:
  - data/geo_domain_summary.csv        (US national domain-level readiness + ARE)
  - data/task_demand_features.csv      (17K tasks with ARE labels)
  - aei_raw_claude_ai_2025-11-13_to_2025-11-20.csv  (per-task AI autonomy + time)

Outputs written to: ../data/itm_v2/
"""

import csv
import json
import math
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AEI_FILE = ROOT / "aei_raw_claude_ai_2025-11-13_to_2025-11-20.csv"
OUT = DATA / "itm_v2"
OUT.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Load sources
# ---------------------------------------------------------------------------

def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


domain_summary_all = load_csv(DATA / "geo_domain_summary.csv")
task_demand = load_csv(DATA / "task_demand_features.csv")
aei_raw = load_csv(AEI_FILE)

# Filter domain summary to US national
domain_summary = [r for r in domain_summary_all if r["geo"] == "US"]

# ---------------------------------------------------------------------------
# 2. Build per-task AEI enrichment (lowercase key)
# ---------------------------------------------------------------------------

aei_autonomy = {}   # task_lower -> mean autonomy (1-5)
aei_ho_time = {}    # task_lower -> human-only time (min)
aei_ha_time = {}    # task_lower -> human-with-AI time (min)
aei_auto_count = {} # task_lower -> sample size for autonomy

for r in aei_raw:
    cn = (r["cluster_name"] or "").lower().strip()
    if not cn:
        continue
    facet = r["facet"]
    var = r["variable"]
    val = r["value"]
    try:
        val = float(val)
    except (ValueError, TypeError):
        continue

    if facet == "onet_task::ai_autonomy":
        if var == "onet_task_ai_autonomy_mean":
            aei_autonomy[cn] = val
        elif var == "onet_task_ai_autonomy_count":
            aei_auto_count[cn] = val
    elif facet == "onet_task::human_only_time" and var == "onet_task_human_only_time_mean":
        aei_ho_time[cn] = val
    elif facet == "onet_task::human_with_ai_time" and var == "onet_task_human_with_ai_time_mean":
        aei_ha_time[cn] = val

# US-level usage counts per task
aei_usage = {}
for r in aei_raw:
    if (r["geo_id"] == "US" and r["facet"] == "onet_task"
            and r["variable"] == "onet_task_count" and r["cluster_name"]):
        try:
            aei_usage[r["cluster_name"].lower().strip()] = float(r["value"])
        except (ValueError, TypeError):
            pass

print(f"AEI enrichment loaded: {len(aei_autonomy)} autonomy, "
      f"{len(aei_ho_time)} ho_time, {len(aei_usage)} usage counts")


# ---------------------------------------------------------------------------
# 3. Build domain profiles
# ---------------------------------------------------------------------------

# Tier 1: AI-heavy domains (>=2% Claude usage)
TIER1_THRESHOLD = 2.0

domain_profiles = {}
for r in domain_summary:
    name = r["Domain"]
    usage = float(r["total_usage_pct"])
    tier = 1 if usage >= TIER1_THRESHOLD else 2
    domain_profiles[name] = {
        "name": name,
        "tier": tier,
        "is_desk": r["is_desk"] == "1",
        "n_tasks": int(r["n_tasks"]),
        "usage_pct": round(usage, 2),
        "weighted_readiness": round(float(r["weighted_readiness"]), 1),
        "uniform_readiness": round(float(r["uniform_readiness"]), 1),
        "pct_avoid": round(float(r["pct_avoid"]), 1),
        "pct_enable": round(float(r["pct_enable"]), 1),
        "pct_rebound": round(float(r["pct_rebound"]), 1),
        "primary_impact": r["Primary Impact"],
    }

tier1 = [d for d in domain_profiles.values() if d["tier"] == 1]
tier2 = [d for d in domain_profiles.values() if d["tier"] == 2]
print(f"Domain profiles: {len(tier1)} Tier 1, {len(tier2)} Tier 2")


# ---------------------------------------------------------------------------
# 4. Domain descriptions (short, user-facing)
# ---------------------------------------------------------------------------

DOMAIN_DESCRIPTIONS = {
    "Software engineering": "Building, testing, and maintaining software systems and code.",
    "Education and tutoring": "Teaching, training, curriculum design, and helping others learn.",
    "Back-office automation": "Administrative processes, HR, compliance, and operational workflows.",
    "Academic research": "Scientific inquiry, data collection, analysis, and scholarly work.",
    "Data analysis and BI": "Working with data, metrics, dashboards, and evidence-based decisions.",
    "Marketing and copywriting": "Creating content, campaigns, messaging, and brand communication.",
    "Gaming and interactive media": "Designing games, interactive experiences, and digital entertainment.",
    "Finance and accounting": "Financial analysis, budgeting, auditing, and accounting processes.",
    "Medicine and healthcare": "Clinical care, diagnosis, treatment, and health services.",
    "Arts, Media, and Entertainment": "Creative production in visual arts, media, music, and performance.",
    "Sales and CRM": "Selling, client relationships, pipeline management, and revenue growth.",
    "Business Operations and Management": "Planning, strategy, resource allocation, and organizational leadership.",
    "Document and presentation creation": "Writing reports, proposals, slides, and structured documents.",
    "Cybersecurity": "Protecting systems, networks, and data from threats and breaches.",
    "Customer service": "Helping customers resolve issues, answering questions, and support.",
    "E-commerce operations": "Online retail, product listings, fulfillment, and digital commerce.",
    "Legal": "Legal analysis, contracts, compliance, and regulatory work.",
    "Healthcare Physical Support": "Hands-on patient care, physical therapy, and medical assistance.",
    "Production": "Manufacturing, assembly, quality control, and production processes.",
    "Personal Care and Service": "Direct personal services like grooming, fitness, and wellness.",
    "Installation, Maintenance, and Repair": "Installing, maintaining, and fixing equipment and systems.",
    "Food Preparation and Serving": "Cooking, food safety, restaurant operations, and food service.",
    "Transportation and Material Moving": "Moving goods and people by vehicle, equipment, or logistics systems.",
    "Construction and Extraction": "Building structures, excavation, and construction trades.",
    "Protective Service": "Law enforcement, firefighting, security, and emergency response.",
    "Building and Grounds Cleaning": "Facility maintenance, janitorial, and grounds keeping.",
    "Farming, Fishing, and Forestry": "Agriculture, fishing, forestry, and natural resource work.",
    "Travel and logistics": "Travel planning, supply chain, shipping, and logistics coordination.",
    "Other Non-Desk": "Hands-on and physical work not covered by other categories.",
}

for name, profile in domain_profiles.items():
    profile["description"] = DOMAIN_DESCRIPTIONS.get(name, "")

# ---------------------------------------------------------------------------
# 5. Build enriched task bank per domain
# ---------------------------------------------------------------------------

# Group tasks by domain
tasks_by_domain = defaultdict(list)
for t in task_demand:
    tasks_by_domain[t["Domain"]].append(t)

# Enrich each task with AEI data
def enrich_task(t):
    key = t["Task"].lower().strip()
    ai_auto = aei_autonomy.get(key)
    ho = aei_ho_time.get(key)
    ha = aei_ha_time.get(key)
    usage = aei_usage.get(key, 0)
    auto_n = aei_auto_count.get(key, 0)

    # Time savings ratio (positive = AI saves time)
    time_savings = None
    if ho and ha and ho > 0:
        time_savings = round((ho - ha) / ho, 3)

    return {
        "task": t["Task"],
        "domain": t["Domain"],
        "are": t["ARE_demand"],
        "demand_bound": t["demand_bound"],
        "demand_elasticity": t["demand_elasticity"],
        "ai_autonomy": round(ai_auto, 2) if ai_auto is not None else None,
        "ai_autonomy_n": int(auto_n) if auto_n else None,
        "ho_time_min": round(ho, 1) if ho is not None else None,
        "ha_time_min": round(ha, 1) if ha is not None else None,
        "time_savings_ratio": time_savings,
        "usage_count": int(usage) if usage else 0,
    }


all_enriched = defaultdict(list)
for domain, tasks in tasks_by_domain.items():
    for t in tasks:
        all_enriched[domain].append(enrich_task(t))

# Count enrichment
total = sum(len(v) for v in all_enriched.values())
with_auto = sum(1 for v in all_enriched.values() for t in v if t["ai_autonomy"] is not None)
print(f"Enriched tasks: {total} total, {with_auto} with AI autonomy ({with_auto/total*100:.1f}%)")


# ---------------------------------------------------------------------------
# 6. Task selection algorithm
# ---------------------------------------------------------------------------

def score_task_discriminative(task, domain_are_mix):
    """
    Score how discriminative/useful a task is for the questionnaire.

    Criteria (higher = better):
    1. Has AEI data (autonomy + time) — grounds the task in real AI usage
    2. Readability — shorter tasks are easier to understand in a questionnaire
    3. ARE contrast — tasks whose ARE differs from the domain majority are more
       discriminative (they reveal whether the user does the Enable or Avoid part)
    4. Usage frequency — recognizable tasks people actually do with AI
    5. AI autonomy variance signal — tasks with mid-range autonomy (2.5-3.5)
       discriminate between users who maintain judgment vs. delegate
    """
    score = 0.0

    # Has AEI data (big bonus — this task has real AI usage evidence)
    if task["ai_autonomy"] is not None:
        score += 3.0
        # Mid-range autonomy is most discriminative
        auto = task["ai_autonomy"]
        mid_dist = abs(auto - 3.0)
        score += max(0, 1.5 - mid_dist)  # peaks at 3.0

    # Has time savings data
    if task["time_savings_ratio"] is not None:
        score += 1.0

    # Usage frequency (log scale, capped)
    if task["usage_count"] > 0:
        score += min(2.0, math.log1p(task["usage_count"]) / 3.0)

    # Readability: prefer tasks 40-120 chars (not too short, not too long)
    length = len(task["task"])
    if 40 <= length <= 120:
        score += 1.0
    elif length < 40:
        score += 0.3  # too vague
    else:
        score += 0.5  # too long for a questionnaire

    # ARE contrast bonus — moderate, not dominant
    # We want 1 contrasting task but not half the bank to be contrasting
    domain_majority = max(
        [("Avoid", domain_are_mix.get("pct_avoid", 0)),
         ("Enable", domain_are_mix.get("pct_enable", 0)),
         ("Rebound", domain_are_mix.get("pct_rebound", 0))],
        key=lambda x: x[1]
    )[0]
    if task["are"] != domain_majority:
        score += 1.0  # mild bonus — Phase 1 guarantees one per ARE anyway

    # Sample size for autonomy (prefer well-measured tasks)
    if task["ai_autonomy_n"] and task["ai_autonomy_n"] >= 20:
        score += 0.5

    return round(score, 2)


def select_tasks_for_domain(domain_name, tasks, domain_profile, n_tasks=5):
    """
    Select n_tasks per domain ensuring ARE diversity.

    Strategy:
    - Score all tasks by discriminative power
    - Ensure at least 1 task per ARE category present in the domain
    - Fill remaining slots with highest-scored tasks
    - Deduplicate near-identical tasks
    """
    are_mix = {
        "pct_avoid": domain_profile.get("pct_avoid", 0),
        "pct_enable": domain_profile.get("pct_enable", 0),
        "pct_rebound": domain_profile.get("pct_rebound", 0),
    }

    # Score all tasks
    for t in tasks:
        t["_disc_score"] = score_task_discriminative(t, are_mix)

    # Group by ARE
    by_are = defaultdict(list)
    for t in tasks:
        by_are[t["are"]].append(t)

    # Sort each ARE group by discriminative score
    for are_cat in by_are:
        by_are[are_cat].sort(key=lambda x: -x["_disc_score"])

    selected = []
    used_texts = set()

    def add_task(t):
        # Deduplicate by first 50 chars lowercase
        sig = t["task"][:50].lower()
        if sig in used_texts:
            return False
        used_texts.add(sig)
        selected.append(t)
        return True

    # Phase 1: one from each ARE category present
    for are_cat in ["Enable", "Avoid", "Rebound"]:
        candidates = by_are.get(are_cat, [])
        for c in candidates:
            if add_task(c):
                break

    # Phase 2: fill remaining with top-scored across all ARE
    remaining = n_tasks - len(selected)
    all_sorted = sorted(tasks, key=lambda x: -x["_disc_score"])
    for t in all_sorted:
        if remaining <= 0:
            break
        if add_task(t):
            remaining -= 1

    # Clean up internal score
    for t in selected:
        t.pop("_disc_score", None)

    return selected


# ---------------------------------------------------------------------------
# 7. Build the task bank
# ---------------------------------------------------------------------------

task_bank = {}
for domain_name, profile in domain_profiles.items():
    tasks = all_enriched.get(domain_name, [])
    if not tasks:
        print(f"  WARNING: no tasks for {domain_name}")
        continue

    n = 7 if profile["tier"] == 1 else 5
    selected = select_tasks_for_domain(domain_name, tasks, profile, n_tasks=n)
    task_bank[domain_name] = selected

total_selected = sum(len(v) for v in task_bank.values())
with_aei = sum(1 for v in task_bank.values() for t in v if t["ai_autonomy"] is not None)
print(f"\nTask bank: {total_selected} tasks across {len(task_bank)} domains")
print(f"  With AEI data: {with_aei} ({with_aei/total_selected*100:.1f}%)")

# Show summary
for domain_name in sorted(task_bank.keys()):
    tasks = task_bank[domain_name]
    tier = domain_profiles[domain_name]["tier"]
    are_counts = defaultdict(int)
    aei_count = 0
    for t in tasks:
        are_counts[t["are"]] += 1
        if t["ai_autonomy"] is not None:
            aei_count += 1
    are_str = " ".join(f"{k}={v}" for k, v in sorted(are_counts.items()))
    print(f"  T{tier} {domain_name[:35]:<36s} {len(tasks)} tasks | {are_str} | AEI={aei_count}")


# ---------------------------------------------------------------------------
# 8. Build domain adjacency map
# ---------------------------------------------------------------------------

def domain_feature_vector(profile):
    """Multi-dimensional similarity: ARE mix + readiness + desk type."""
    return [
        profile["pct_avoid"] / 100,
        profile["pct_enable"] / 100,
        profile["pct_rebound"] / 100,
        profile["weighted_readiness"] / 100,
        1.0 if profile["is_desk"] else 0.0,
    ]


def euclidean_sim(a, b):
    """1 / (1 + euclidean_distance) — bounded [0, 1]."""
    dist = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
    return 1.0 / (1.0 + dist)


domain_adjacency = {}
names = sorted(domain_profiles.keys())
for name in names:
    vec = domain_feature_vector(domain_profiles[name])
    sims = []
    for other in names:
        if other == name:
            continue
        other_vec = domain_feature_vector(domain_profiles[other])
        sim = euclidean_sim(vec, other_vec)
        sims.append((other, round(sim, 3)))
    sims.sort(key=lambda x: -x[1])
    domain_adjacency[name] = {
        "similar": [s[0] for s in sims[:4]],
        "contrasting": [s[0] for s in sims[-2:]],
    }


# ---------------------------------------------------------------------------
# 9. Write outputs
# ---------------------------------------------------------------------------

# Domain profiles
with open(OUT / "domain_profiles.json", "w") as f:
    json.dump(domain_profiles, f, indent=2)
print(f"\nWrote {OUT / 'domain_profiles.json'}")

# Task bank
with open(OUT / "task_bank.json", "w") as f:
    json.dump(task_bank, f, indent=2)
print(f"Wrote {OUT / 'task_bank.json'}")

# Domain adjacency
with open(OUT / "domain_adjacency.json", "w") as f:
    json.dump(domain_adjacency, f, indent=2)
print(f"Wrote {OUT / 'domain_adjacency.json'}")

# Summary stats
stats = {
    "total_domains": len(domain_profiles),
    "tier1_domains": len(tier1),
    "tier2_domains": len(tier2),
    "total_tasks_selected": total_selected,
    "tasks_with_aei": with_aei,
    "aei_coverage_pct": round(with_aei / total_selected * 100, 1),
    "source_tasks_total": total,
}
with open(OUT / "build_stats.json", "w") as f:
    json.dump(stats, f, indent=2)
print(f"Wrote {OUT / 'build_stats.json'}")

# Compact bundle for browser (single file)
bundle = {
    "domains": domain_profiles,
    "tasks": task_bank,
    "adjacency": domain_adjacency,
}
compact = json.dumps(bundle, separators=(",", ":"))
js_content = f"window.ITM_V2_DATA = {compact};\n"
with open(OUT / "itm_v2_bundle.js", "w") as f:
    f.write(js_content)
size_kb = len(js_content) / 1024
print(f"Wrote {OUT / 'itm_v2_bundle.js'} ({size_kb:.1f} KB)")
