# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Static web app (no build system, no package manager) that assesses whether a user is I-shaped, T-shaped, or M-shaped in the AI era. Uses O*NET occupational data for knowledge, skills, and work activity descriptors. Two versions exist: v1 (original) and v2 (ARE-informed, adaptive).

## Running the App

Open `index.html` in a browser (landing page). No server required — everything runs client-side. A simple HTTP server works if needed:

```bash
python3 -m http.server 8000
```

There are no build steps, linters, or test frameworks configured.

## Architecture

### V1 (Original) — `test.html` + `app_check.js`

- **`test.html`** — Assessment UI with inline CSS. Loads `onet_data.js` then `app_check.js`.
- **`app_check.js`** — All v1 logic: 12 O*NET knowledge domain items, 14 capability items, 8 depth/AI items, scoring engine, rendering, file upload/parsing, report export.
- **`onet_data.js`** — ~25MB bundled O*NET database. Sets `window.ONET_DATA` as filename→TSV-string map.

V1 scoring: 12 knowledge areas → HHI concentration, breadth, judgment, translation, integration → I/T/M indices (0-100). See `SCORING_METHOD.md` for formulas.

### V2 (ARE-informed) — `assessment_v2.html` + `app_v2.js` + `itm_v2_bundle.js`

- **`assessment_v2.html`** — Adaptive assessment UI with 3 tiers (Quick/Standard/Comprehensive).
- **`app_v2.js`** — V2 engine: adaptive probe selection, ARE-informed scoring, domain scan + task probes + skills + AI/ARE items.
- **`itm_v2_bundle.js`** — ~72KB data bundle. Sets `window.ITM_V2_DATA` containing:
  - `domains` — 29 functional domains with readiness, ARE mix (Avoid/Rebound/Enable), tier, desk flag
  - `tasks` — 173 curated task probes (5-7 per domain) with AI autonomy scores from AEI telemetry
  - `adjacency` — domain similarity map based on ARE + readiness + desk type

### V2 Scoring Model (in `app_v2.js`)

Input stages:
1. **Domain scan** — 29 ARM functional domains rated 0-3 (None/Familiar/Regular/Core)
2. **Adaptive task probes** — selected at runtime based on claimed domains (Tier 1 gets more probes)
3. **Cross-cutting skills** — 6 items (quick) or 14 items (standard/comprehensive)
4. **AI collaboration** — 6 items (standard+ only)
5. **ARE awareness** — 4 items (standard+ only)
6. **Growth direction** — 4 goal options

New metrics beyond v1:
- `aiReadiness` — usage-weighted readiness across claimed domains
- `avoidShare` / `enableShare` / `reboundShare` — personal ARE portfolio
- `areSpan` — entropy of ARE distribution (0=one category, 100=balanced)
- `automationExposure` — % of work in high-readiness + Avoid domains
- `creativityUpside` — % in Enable + high-readiness domains

Shape indices incorporate ARE terms: I penalizes high automation exposure, T rewards ARE span, M rewards cross-ARE bridging.

### Data Pipeline — `anthropic_data_gradular/`

Research data and scripts that feed v2:
- `scripts/30_build_itm_task_bank.py` — builds `itm_v2_bundle.js` from ARM data + AEI telemetry
- `data/task_demand_features.csv` — 17,714 tasks × 29 domains with ARE labels (open/bounded × elastic/inelastic)
- `data/geo_domain_summary.csv` — per-domain readiness scores, ARE mix, usage from Claude AI telemetry
- `aei_raw_claude_ai_2025-11-13_to_2025-11-20.csv` — raw AEI data with per-task AI autonomy, time savings

To rebuild the v2 bundle:
```bash
cd anthropic_data_gradular && python3 scripts/30_build_itm_task_bank.py
cp data/itm_v2/itm_v2_bundle.js ../itm_v2_bundle.js
```

### Domain Tiering

Tier 1 (14 domains, 93% Claude AI usage): Software engineering, Education, Back-office automation, Academic research, Data analysis, Marketing, Gaming, Finance, Medicine, Arts/Media, Sales, Business Ops, Document creation, Cybersecurity.

Tier 2 (15 domains, 7% usage): Customer service, E-commerce, Legal, Healthcare Physical, Production, Personal Care, Installation/Repair, Food Service, Transportation, Construction, Protective Service, Building/Grounds, Farming, Travel, Other Non-Desk.

### State Management

- V1: `localStorage` key `itm_onet_profile_v1`
- V2: `localStorage` key `itm_v2_profile`
- No framework — vanilla JS with `qs()`/`qsa()` DOM helpers
- V2 exposes `window.ITM_V2` for testing: `{ computeMetrics, selectProbes, state, DOMAINS, TASK_BANK }`

### Other Files

- **`index.html`** — Landing page, links to `assessment_v2.html`
- **`db_30_2_text/`** — Raw O*NET 30.2 text files (TSV). Gitignored.
- **`SCORING_METHOD.md`** — V1 scoring formulas and methodology
- **`ATTRIBUTION.txt`** — O*NET attribution notice

## Conventions

- All CSS is inline within the HTML files (no external stylesheets)
- No modules or bundler — plain `<script>` tags
- HTML output uses `escapeHtml()` for user/data-derived content
- Scores: `normalize5()` (1-5 → 0-1), `pct01()` (0-1 → 0-100)
- ARE = Avoid (efficiency, bounded+inelastic) / Rebound (scale, bounded+elastic) / Enable (creativity, open demand)
