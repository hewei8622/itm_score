#!/usr/bin/env python3
"""
31_build_itm_v3_bundle.py

Builds ITM Profiler v3 bundle by combining:
  - v2 domain/task/adjacency bundle
  - demand-derived task-domain mapping
  - O*NET occupation + task statements

Outputs:
  - data/itm_v3/occupation_profiles.json
  - data/itm_v3/occupation_archetypes.json
  - data/itm_v3/build_stats.json
  - data/itm_v3/itm_v3_bundle.js
  - ../itm_v3_bundle.js (copy for the web app)
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = ROOT.parent
DATA = ROOT / "data"
OUT = DATA / "itm_v3"
OUT.mkdir(parents=True, exist_ok=True)

V2_BUNDLE_PATH = PROJECT_ROOT / "itm_v2_bundle.js"
ONET_JS_PATH = PROJECT_ROOT / "onet_data.js"
TASK_FEATURES_PATH = DATA / "task_demand_features.csv"

# Archetype coverage target for quick-start cards.
ARCHETYPE_TOTAL = 24
ARCHETYPE_HEAVY_RATIO = 0.70
ARCHETYPE_MIN_TASKS = 8


def load_v2_bundle(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").strip()
    prefix = "window.ITM_V2_DATA = "
    if text.startswith(prefix):
        text = text[len(prefix):]
    if text.endswith(";"):
        text = text[:-1]
    return json.loads(text)


def load_onet(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    first_brace = text.find("{")
    if first_brace < 0:
        raise ValueError("onet_data.js does not contain a JSON object")
    payload = text[first_brace:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def parse_tsv(text: str) -> list[dict]:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    reader = csv.DictReader(lines, delimiter="\t")
    return list(reader)


def normalize_task_text(task: str) -> str:
    t = (task or "").strip().lower()
    t = re.sub(r"\s+", " ", t)
    t = t.rstrip(".")
    return t


def load_task_domain_map(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mapping[normalize_task_text(row["Task"])] = row["Domain"]
    return mapping


def weighted_are_mix(domain_shares: dict[str, float], domains: dict[str, dict]) -> dict[str, float]:
    avoid = 0.0
    enable = 0.0
    rebound = 0.0
    readiness = 0.0
    for name, share in domain_shares.items():
        d = domains.get(name)
        if not d:
            continue
        avoid += share * (float(d.get("pct_avoid", 0.0)) / 100.0)
        enable += share * (float(d.get("pct_enable", 0.0)) / 100.0)
        rebound += share * (float(d.get("pct_rebound", 0.0)) / 100.0)
        readiness += share * (float(d.get("weighted_readiness", 0.0)) / 100.0)
    return {
        "pct_avoid": round(avoid * 100, 1),
        "pct_enable": round(enable * 100, 1),
        "pct_rebound": round(rebound * 100, 1),
        "readiness": round(readiness * 100, 1),
    }


def build_occupation_profiles(
    onet_data: dict,
    task_domain_map: dict[str, str],
    domains: dict[str, dict],
) -> list[dict]:
    occ_rows = parse_tsv(onet_data.get("Occupation Data.txt", ""))
    task_rows = parse_tsv(onet_data.get("Task Statements.txt", ""))

    title_by_code: dict[str, str] = {}
    for row in occ_rows:
        code = (row.get("O*NET-SOC Code") or "").strip()
        title = (row.get("Title") or "").strip()
        if code and title:
            title_by_code[code] = title

    domain_counts_by_occ: dict[str, Counter] = defaultdict(Counter)
    for row in task_rows:
        code = (row.get("O*NET-SOC Code") or "").strip()
        task = (row.get("Task") or "").strip()
        if not code or not task:
            continue
        domain = task_domain_map.get(normalize_task_text(task))
        if not domain:
            continue
        domain_counts_by_occ[code][domain] += 1

    heavy_domains = {name for name, d in domains.items() if int(d.get("tier", 2)) == 1}
    profiles: list[dict] = []
    for code, counts in domain_counts_by_occ.items():
        task_count = sum(counts.values())
        if task_count < ARCHETYPE_MIN_TASKS:
            continue
        title = title_by_code.get(code, code)
        shares = {name: c / task_count for name, c in counts.items()}
        top_domains = sorted(shares.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        dominant_domain = top_domains[0][0]
        heavy_share = sum(share for name, share in shares.items() if name in heavy_domains)
        are_mix = weighted_are_mix(shares, domains)
        profiles.append(
            {
                "code": code,
                "title": title,
                "task_count": int(task_count),
                "dominant_domain": dominant_domain,
                "bucket": "heavy" if dominant_domain in heavy_domains else "light",
                "heavy_share": round(heavy_share, 3),
                "top_domains": [
                    {"name": name, "share": round(share, 3)}
                    for name, share in top_domains
                ],
                "are_mix": {
                    "avoid": are_mix["pct_avoid"],
                    "enable": are_mix["pct_enable"],
                    "rebound": are_mix["pct_rebound"],
                },
                "readiness": are_mix["readiness"],
            }
        )

    profiles.sort(key=lambda x: (-x["task_count"], x["title"]))
    return profiles


def round_robin_pick(candidates: list[dict], n_pick: int) -> list[dict]:
    """Promote dominant-domain diversity before pure ranking."""
    by_domain: dict[str, deque] = {}
    for profile in sorted(candidates, key=lambda x: (-x["task_count"], x["title"])):
        by_domain.setdefault(profile["dominant_domain"], deque()).append(profile)

    ordered_domains = deque(sorted(by_domain.keys()))
    selected: list[dict] = []
    used = set()

    while ordered_domains and len(selected) < n_pick:
        domain = ordered_domains.popleft()
        q = by_domain[domain]
        while q and q[0]["code"] in used:
            q.popleft()
        if q:
            item = q.popleft()
            selected.append(item)
            used.add(item["code"])
        if q:
            ordered_domains.append(domain)

    if len(selected) < n_pick:
        for item in sorted(candidates, key=lambda x: (-x["task_count"], x["title"])):
            if item["code"] in used:
                continue
            selected.append(item)
            used.add(item["code"])
            if len(selected) >= n_pick:
                break

    return selected[:n_pick]


def build_archetypes(profiles: list[dict]) -> list[dict]:
    heavy = [p for p in profiles if p["bucket"] == "heavy"]
    light = [p for p in profiles if p["bucket"] == "light"]

    n_heavy = round(ARCHETYPE_TOTAL * ARCHETYPE_HEAVY_RATIO)
    n_light = ARCHETYPE_TOTAL - n_heavy

    selected = round_robin_pick(heavy, n_heavy) + round_robin_pick(light, n_light)
    selected.sort(key=lambda x: (x["bucket"], -x["task_count"], x["title"]))
    return selected


def build_question_bank() -> dict:
    are_items = [
        {
            "key": "avoid_standardize",
            "dimension": "avoid",
            "name": "A larger share of my work can now be standardized into repeatable steps.",
            "desc": "Signals efficiency substitution (Avoid dynamics).",
        },
        {
            "key": "avoid_qa",
            "dimension": "avoid",
            "name": "I spend more time validating AI output than producing first drafts from scratch.",
            "desc": "Captures shift from execution to quality control.",
        },
        {
            "key": "avoid_margin",
            "dimension": "avoid",
            "name": "In my current role, speed gains mostly reduce effort rather than change outcomes.",
            "desc": "Higher agreement implies stronger Avoid profile.",
        },
        {
            "key": "rebound_volume",
            "dimension": "rebound",
            "name": "When AI makes tasks faster, my team handles noticeably more total volume.",
            "desc": "Classic demand elasticity / scale effect.",
        },
        {
            "key": "rebound_scope",
            "dimension": "rebound",
            "name": "Lower effort per task lets us serve more requests, users, or stakeholders.",
            "desc": "Captures throughput expansion in bounded workflows.",
        },
        {
            "key": "rebound_queue",
            "dimension": "rebound",
            "name": "AI reduced backlog, but the saved capacity quickly filled with new demand.",
            "desc": "Rebound pressure indicator.",
        },
        {
            "key": "enable_newwork",
            "dimension": "enable",
            "name": "AI lets me deliver outputs that were previously out of reach for my role.",
            "desc": "Capability expansion (Enable).",
        },
        {
            "key": "enable_creative",
            "dimension": "enable",
            "name": "I use AI to explore substantially more concepts, options, or designs than before.",
            "desc": "Creative search-space expansion.",
        },
        {
            "key": "enable_crossdomain",
            "dimension": "enable",
            "name": "AI helps me combine methods from different domains into new solutions.",
            "desc": "Cross-domain enabling behavior.",
        },
    ]

    skill_items = [
        {
            "key": "s_critical",
            "name": "Critical Thinking",
            "signal": "judgment",
            "desc": "Questioning claims, testing assumptions, and spotting weak reasoning.",
        },
        {
            "key": "s_judgment",
            "name": "Judgment and Decision Making",
            "signal": "judgment",
            "desc": "Choosing under uncertainty where consequences matter.",
        },
        {
            "key": "wa_decisions",
            "name": "Making Decisions and Solving Problems",
            "signal": "judgment",
            "desc": "Owning real calls, not only first-pass analysis.",
        },
        {
            "key": "s_systems",
            "name": "Systems Analysis",
            "signal": "integration",
            "desc": "Seeing how components interact and where trade-offs land.",
        },
        {
            "key": "s_complex",
            "name": "Complex Problem Solving",
            "signal": "integration",
            "desc": "Resolving multi-constraint problems with competing goals.",
        },
        {
            "key": "wa_strategy",
            "name": "Developing Objectives and Strategies",
            "signal": "integration",
            "desc": "Shaping direction across teams and time horizons.",
        },
        {
            "key": "s_speaking",
            "name": "Speaking",
            "signal": "translation",
            "desc": "Explaining complex ideas across different audiences.",
        },
        {
            "key": "s_writing",
            "name": "Writing",
            "signal": "translation",
            "desc": "Converting complexity into precise and usable language.",
        },
        {
            "key": "wa_external",
            "name": "Communicating Outside the Organization",
            "signal": "translation",
            "desc": "Translating priorities across organizational boundaries.",
        },
        {
            "key": "s_active",
            "name": "Active Learning",
            "signal": "breadth",
            "desc": "Absorbing adjacent knowledge quickly and applying it in practice.",
        },
    ]

    return {
        "readiness_scale_labels": ["None", "Aware", "Do it", "Own it", "Expert"],
        "agreement_scale_labels": ["Disagree", "Slightly", "Neutral", "Agree", "Strongly"],
        "are_items": are_items,
        "skill_items": skill_items,
    }


def main() -> None:
    v2_bundle = load_v2_bundle(V2_BUNDLE_PATH)
    domains = v2_bundle["domains"]
    tasks = v2_bundle["tasks"]
    adjacency = v2_bundle["adjacency"]

    task_domain_map = load_task_domain_map(TASK_FEATURES_PATH)
    onet_data = load_onet(ONET_JS_PATH)

    occupation_profiles = build_occupation_profiles(onet_data, task_domain_map, domains)
    archetypes = build_archetypes(occupation_profiles)
    question_bank = build_question_bank()

    heavy_count = sum(1 for o in occupation_profiles if o["bucket"] == "heavy")
    light_count = sum(1 for o in occupation_profiles if o["bucket"] == "light")
    arch_heavy = sum(1 for o in archetypes if o["bucket"] == "heavy")
    arch_light = sum(1 for o in archetypes if o["bucket"] == "light")

    stats = {
        "total_domains": len(domains),
        "total_task_probes": sum(len(v) for v in tasks.values()),
        "occupation_profiles": len(occupation_profiles),
        "occupation_heavy": heavy_count,
        "occupation_light": light_count,
        "archetype_total": len(archetypes),
        "archetype_heavy": arch_heavy,
        "archetype_light": arch_light,
        "archetype_heavy_ratio": round(arch_heavy / max(1, len(archetypes)), 3),
        "archetype_light_ratio": round(arch_light / max(1, len(archetypes)), 3),
    }

    bundle = {
        "version": "v3",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mix_target": {"heavy": ARCHETYPE_HEAVY_RATIO, "light": round(1 - ARCHETYPE_HEAVY_RATIO, 2)},
        "domains": domains,
        "tasks": tasks,
        "adjacency": adjacency,
        "occupations": occupation_profiles,
        "occupation_archetypes": [o["code"] for o in archetypes],
        "question_bank": question_bank,
        "coverage_stats": stats,
    }

    (OUT / "occupation_profiles.json").write_text(
        json.dumps(occupation_profiles, indent=2), encoding="utf-8"
    )
    (OUT / "occupation_archetypes.json").write_text(
        json.dumps(archetypes, indent=2), encoding="utf-8"
    )
    (OUT / "build_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    compact = json.dumps(bundle, separators=(",", ":"))
    js = f"window.ITM_V3_DATA = {compact};\n"
    (OUT / "itm_v3_bundle.js").write_text(js, encoding="utf-8")
    (PROJECT_ROOT / "itm_v3_bundle.js").write_text(js, encoding="utf-8")

    print("Built ITM v3 bundle")
    print(json.dumps(stats, indent=2))
    print(f"Bundle size: {len(js) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
