# Geographic Readiness & ARE Case Study

**Extends the horizon readiness framework to US states (NY, CA) and country level (UK)
using granular Claude AI usage data, with consistent desk/non-desk domain classification
and energy subsector mapping inherited from the main project.**

---

## 1. Purpose

The main project computes horizon readiness for 17,714 O\*NET tasks treating every task
equally. This case study asks: **what happens when we weight tasks by how people in
different regions actually use AI?**

Core questions:
1. How does the ARE (Avoid/Rebound/Enable) mix differ between NY, CA, UK, and US baseline?
2. Does usage-weighted readiness differ from uniform readiness?
3. How do desk vs non-desk domain usage patterns vary geographically?
4. How do readiness scores overlay onto region-specific energy consumption footprints?
5. What do the coverage gaps (incomplete O\*NET mapping, partial join) tell us?

---

## 2. Data Sources

### 2.1 Anthropic AEI Data (Input)

One weekly snapshot of Claude AI usage telemetry (Nov 2025 focus):

| File | Period | Rows | Geography Format |
|------|--------|------|-----------------|
| `aei_raw_claude_ai_2025-11-13_to_2025-11-20.csv` | Nov 13-20, 2025 | 458,778 | `country-state` / `US-NY`, `country` / `GB` |

Key facet: **`onet_task`** — each row contains:
- `cluster_name`: O\*NET task statement text (lowercased)
- `onet_task_count`: Number of Claude conversations mapped to this task in that geo
- `onet_task_pct`: Percentage of conversations mapped to this task in that geo

**Important: these percentages do NOT sum to 100%.** The AEI O\*NET mapping is itself
partial — it only covers conversations that could be mapped to an O\*NET task. The
`onet_task_pct` values represent % of *mappable* conversations, not all conversations.

### 2.2 Main Project Data (Inherited)

| File | Content | Rows |
|------|---------|------|
| `task_horizon_readiness.csv` | Tasks with ARE_Category, readiness scores, Domain, penalties | 17,714 |
| `us_energy_sector_breakdowns_with_energy.csv` | US national energy by subsector | 46 |

### 2.3 External Energy Data

**US States (REAL, EIA SEDS 2020, TBtu):**

| Geo | Residential | Commercial | Industrial | Transportation | Total |
|-----|-------------|------------|------------|----------------|-------|
| NY | 990.2 | 911.2 | 333.4 | 906.7 | 3,141.5 |
| CA | 1,259.7 | 1,124.3 | 1,605.6 | 2,353.2 | 6,342.8 |

**UK (REAL, ECUK 2020, converted from mtoe × 39.0):**

| Sector | mtoe | TBtu |
|--------|------|------|
| Domestic | 38.3 | 1,493 |
| Services | 16.5 | 644 |
| Industry | 24.9 | 971 |
| Transport | 35.6 | 1,388 |

---

## 3. Mapping Pipeline — Step by Step

### 3.1 Coverage: What the AEI Data Does NOT Cover

Before the join, it is important to understand two levels of incomplete coverage:

**Level 1: AEI O\*NET mapping coverage.**
Not all Claude AI conversations can be mapped to an O\*NET task. The AEI data only
contains tasks that were successfully mapped. We do not know what fraction of total
conversations this represents — only that the `onet_task_pct` values reflect shares
within the mapped subset.

**Level 2: AEI → Project join coverage.**
Of the AEI clusters that *are* present, not all match our project's 17,714 tasks.

| Geography | AEI Clusters | Matched | Match Rate | Usage Coverage |
|-----------|-------------|---------|------------|----------------|
| New York | 259 | 213 | 82.2% | 65.4% |
| California | 398 | 328 | 82.4% | 56.9% |
| United Kingdom | 327 | 268 | 82.0% | 54.6% |
| US National | 1,452 | 1,209 | 83.3% | 70.8% |

**Match rate** = fraction of AEI clusters that find at least one project row.
**Usage coverage** = fraction of AEI `onet_task_pct` that is successfully joined.
The gap (usage coverage < match rate) means that unmatched clusters tend to have
higher-than-average usage — likely common tasks with minor text differences.

The ~18% unmatched AEI clusters are tasks where the text differs from the project's
O\*NET text by punctuation (e.g. missing trailing period, slight rewording).
These are visualised in `fig_cmp_04_coverage.png`.

### 3.2 Task Text Join (`01_build_geo_task_usage.py`)

**Normalisation:** Both AEI `cluster_name` and project `Task` are normalised:
`lowercase → strip whitespace → strip trailing period`, then inner-joined on this key.

**1:many deduplication:** A single AEI cluster may match multiple project rows when the
same O\*NET task statement appears under different Domains. For example, "Advise students
on academic and vocational curricula and on career issues" exists under Academic research,
Data analysis and BI, and Education and tutoring.

When this happens:
- `usage_pct` is **split equally** across the N matching project rows
  (`split_usage_pct = original_usage_pct / N`)
- `usage_count` is similarly split
- Each resulting row carries its own Domain, ARE_Category, and readiness score
- The column `n_domain_matches` records N for transparency

| Geography | Tasks with Multi-Domain | Total Joined Rows |
|-----------|------------------------|-------------------|
| New York | 12 | 227 |
| California | 16 | 347 |
| United Kingdom | 16 | 287 |
| US National | 46 | 1,267 |

After joining, `usage_pct_norm` re-normalises all usage percentages to sum to 100%
within each geo, so downstream weighted averages are well-defined.

### 3.3 ARE Classification (Inherited, Not Re-Computed)

Every task's `ARE_Category` comes from the parent project's `task_horizon_readiness.csv`.
The classification uses `are_classification.py`:

1. **Keyword-first:** Match task text against Enable/Rebound/Avoid regex keyword banks
2. **Count tiebreak:** If multiple categories match, highest keyword-hit count wins
3. **Domain fallback:** If no keywords match:
   - Enable domains: Software engineering, Academic research, Data analysis and BI, etc.
   - Rebound domains: Transportation, Production, Construction, Farming, etc.
   - All others → Avoid

**The same task has the same ARE category everywhere.** Geographic variation in ARE mix
comes from *different usage weights*, not different classifications.

### 3.4 Domain → Desk/Non-Desk Classification (Inherited)

From `subsector_mapping.DESK_DOMAINS`, 16 domains are classified as desk:
> Cybersecurity, Finance and accounting, Legal, Academic research,
> Arts/Media/Entertainment, Customer service, Data analysis and BI,
> Document and presentation creation, Education and tutoring,
> Gaming and interactive media, Marketing and copywriting, Sales and CRM,
> Back-office automation, Business Operations and Management,
> E-commerce operations, Software engineering, Travel and logistics

Everything else (Production, Construction, Healthcare Physical Support,
Transportation, etc.) is non-desk. Applied as `is_desk = 1 if Domain in DESK_DOMAINS`.

### 3.5 Domain → Energy Subsector Mapping (Inherited)

From `subsector_mapping.py`, every task maps to one of **16 energy subsectors**:

**Desk domains → "Computing and Digital"** (automatic, no keyword check).

**Non-desk domains → keyword-matched** against 15 regex patterns:

| Subsector | Sample Keywords | Major Sector |
|-----------|----------------|-------------|
| Truck (tractor-trailer) | truck, freight, deliver, haul | Transportation |
| Light-duty vehicles | drive, patrol, car, vehicle | Transportation |
| Air | fly, pilot, aircraft | Transportation |
| Rail freight | train, rail, locomotive | Transportation |
| Water | ship, boat, marine | Transportation |
| Machine drive | machine, operate, weld, assemble | Industrial |
| Process heating | furnace, smelt, kiln | Industrial |
| Construction/Agriculture | excavate, tractor, harvest, mine | Industrial |
| Space heating | heat, indoor, desk, classroom | Residential |
| Water heating | wash, laundry, sanitize | Residential |
| Lighting | light, illuminate, inspect, patrol | Commercial |
| Cooling | cool, air conditioning, ventilation | Commercial |
| Cooking | cook, bake, kitchen, food | Commercial |
| Refrigeration | refrigerate, freeze, cold storage | Commercial |
| Healthcare (Specialized) | surgery, patient, diagnose | Commercial |

**Fallback chain** (no keywords match): Health domains → Healthcare;
Manual domains → Machine drive; Transport → Light-duty vehicles;
Protective Service → Light-duty vehicles; Food Prep → Cooking;
Building/Grounds → Lighting; else → Machine drive.

### 3.6 Energy Subsector → Major Sector Mapping

Each of the 16 subsectors maps to one of 4 major sectors:

| Major Sector | Subsectors |
|-------------|------------|
| **Commercial** | Computing and Digital, Lighting, Cooling, Cooking, Refrigeration, Healthcare (Specialized) |
| **Residential** | Space heating, Water heating |
| **Industrial** | Machine drive, Process heating, Construction/Agriculture (Heavy Eq) |
| **Transportation** | Truck (tractor-trailer), Light-duty vehicles, Air, Rail freight, Water |

This mapping enables **sector-level analysis using real energy data** (no proxy needed),
while subsector-level analysis uses proxy splits.

### 3.7 Energy Data Construction (`02_build_geo_energy.py`)

**Sector level (REAL):** Directly from EIA SEDS (NY/CA) and ECUK (UK).
Output: `geo_energy_sectors.csv` — 4 sectors × 4 geos, `data_quality = "real"`.

**Subsector level (PROXY):**
```
subsector_energy(geo) = sector_total(geo) × national_ratio(subsector / sector)
```
The national ratio is computed from the project's `us_energy_sector_breakdowns_with_energy.csv`
with many-to-one consolidation:

| National CSV Name(s) | → Project Subsector |
|----------------------|---------------------|
| Computing + Office equipment | Computing and Digital |
| Air conditioning + Cooling | Cooling |
| Refrigeration + Refrigerators | Refrigeration |
| Light-duty (short + long wheelbase) | Light-duty vehicles |
| Truck (tractor-trailer + single unit) | Truck (tractor-trailer) |
| Rail freight + Rail passenger + Transit | Rail freight |
| All Industrial NAICS 3-digit rows | Machine drive |

Output: `geo_energy_subsectors.csv` — 16 subsectors × 4 geos,
`data_quality = "proxy (national ratio × real sector total)"`.

---

## 4. Aggregation Formulas

### 4.1 Usage-Weighted Readiness

```
weighted_readiness = Σ(readiness_i × usage_pct_norm_i) / Σ(usage_pct_norm_i)
```

This reflects what users in that region actually do. A task used 50% of the time
contributes 50× more than one used 1%.

`uniform_readiness` is the simple arithmetic mean for comparison.

### 4.2 ARE Percentages

Per grouping per geo (task-count-based, not usage-weighted, for consistency
with the main project):
```
pct_avoid = count(ARE == "Avoid") / n_tasks × 100
```

### 4.3 Primary Impact

```
if pct_enable >= 35% → "Enable"
else → max(Avoid, Rebound) by percentage
```

---

## 5. Output Inventory

### 5.1 Data Files (7)

| File | Rows | Grain | Key Columns |
|------|------|-------|-------------|
| `geo_task_readiness.csv` | 2,128 | task × geo | task_text, Task, Domain, ARE_Category, Energy_Subsector, Major_Sector, is_desk, usage_pct, usage_pct_norm, n_domain_matches, horizon_readiness_score |
| `geo_coverage_report.csv` | 4 | geo | aei_clusters_total/matched, match_rate, coverage_rate, tasks_with_multi_domain |
| `geo_subsector_summary.csv` | 36 | subsector × geo | weighted/uniform readiness, ARE%, Primary Impact |
| `geo_sector_summary.csv` | 16 | sector × geo | weighted/uniform readiness, ARE% |
| `geo_domain_summary.csv` | 105 | domain × geo | weighted/uniform readiness, is_desk, ARE% |
| `geo_energy_sectors.csv` | 16 | sector × geo | energy_tbtu, energy_quads, data_quality="real" |
| `geo_energy_subsectors.csv` | 64 | subsector × geo | energy_tbtu, energy_quads, national_ratio_share, data_quality="proxy" |

### 5.2 Figures (24 total)

**Main project style (per-geo):**

| Figure | Style Source | Description |
|--------|-------------|-------------|
| `fig01_are_framework_geo.png` | fig01 | 2×2 ARE framework scatter (readiness vs energy, coloured zones) |
| `fig02_are_breakdown_{geo}.png` (×4) | fig02 | Two-panel stacked bar: domains [D]/[N] + subsectors |
| `fig02_are_sector_comparison.png` | fig02 | Sector-level ARE by geo (real energy sectors) |
| `fig05_readiness_diversity_{geo}.png` (×4) | fig05 | Box-whisker readiness by domain, desk=green/non-desk=orange |
| `fig05_readiness_diversity_combined.png` | fig05 | 2×2 combined panel |
| `fig07_readiness_energy_{geo}.png` (×4) | fig07 | Pie-bubble scatter (subsector, proxy energy) |
| `fig07_readiness_energy_sector_{geo}.png` (×4) | fig07 | Pie-bubble scatter (sector, REAL energy) |

**Cross-geography comparison:**

| Figure | Description |
|--------|-------------|
| `fig_cmp_01_are_overview.png` | Stacked bar: overall ARE mix, 4 geos side-by-side |
| `fig_cmp_02_weighted_vs_uniform.png` | Paired bar: usage-weighted vs uniform readiness gap |
| `fig_cmp_03_desk_nondesk.png` | 2-panel: desk/non-desk usage share + readiness |
| `fig_cmp_04_coverage.png` | 2-panel: match rate + task counts (data quality) |
| `fig_cmp_05_duration_distribution.png` | 2×2 box-whisker: task durations by domain (fig03 style) |
| `fig_cmp_06_penalty_comparison.png` | 3-panel: digi/reg/judgment penalty distributions |

---

## 6. Key Results

### ARE Distribution
| Geography | Avoid % | Rebound % | Enable % | Weighted Readiness |
|-----------|---------|-----------|----------|--------------------|
| New York | 48.0 | 7.9 | 44.1 | 45.1 |
| California | 50.1 | 9.8 | 40.1 | 38.8 |
| United Kingdom | 50.2 | 7.7 | 42.2 | 40.0 |
| US National | 54.1 | 9.8 | 36.1 | 38.4 |

### Desk vs Non-Desk
| Geography | Desk Usage % | Desk Readiness | Non-Desk Readiness | Gap |
|-----------|-------------|----------------|--------------------|----|
| New York | 97% | 45.7 | 29.0 | +16.7 |
| California | 91% | 40.1 | 26.4 | +13.7 |
| United Kingdom | 92% | 41.3 | 25.9 | +15.3 |
| US National | 89% | 40.1 | 24.1 | +15.9 |

---

## 7. Limitations and Caveats

1. **Double incomplete coverage.** AEI O\*NET mapping doesn't cover all conversations,
   and our join doesn't match all AEI clusters. Usage coverage ranges 55-71%.

2. **1:many join splits usage equally.** When one AEI task maps to 3 domains, each gets
   1/3 of the usage — we have no signal for which domain the user was actually in.

3. **~18% unmatched AEI clusters.** Text normalization catches case and trailing-period
   differences, but minor rewording remains unhandled. Fuzzy matching could recover some.

4. **Subsector energy splits are national-ratio proxies.** NY's residential end-use mix
   (heavy space heating) differs from CA's (minimal heating, more cooling). The national
   ratio doesn't capture this. The sector-level plots use real data.

5. **UK energy uses US national ratios for subsector splits.** The UK's end-use profile
   differs (more gas heating, less cooling). UK subsector energy values should be
   treated as rough estimates.

6. **Single-week snapshot.** Nov 2025 data is one week of usage, not an annual average.

7. **ARE is not re-computed per region.** The same task has the same ARE category everywhere;
   geographic ARE differences come purely from different usage weights.

---

## 8. How to Run

```bash
# From the anthropic_data_gradular/ directory:

python scripts/01_build_geo_task_usage.py      # Join + deduplicate + aggregate
python scripts/02_build_geo_energy.py           # Build energy data (real + proxy)
python scripts/03_plot_are_framework_geo.py     # fig01-style ARE framework (1 fig)
python scripts/04_plot_are_breakdown_geo.py     # fig02-style ARE breakdown (5 figs)
python scripts/05_plot_readiness_diversity_geo.py  # fig05-style box plots (5 figs)
python scripts/06_plot_readiness_energy_geo.py  # fig07-style pie scatter (8 figs)
python scripts/07_plot_geo_comparison.py        # Cross-geo comparison (6 figs)
```

---

## 9. Sources

- **EIA SEDS** (State Energy Data System): https://www.eia.gov/state/seds/
- **UK ECUK** (Energy Consumption in the UK): https://www.gov.uk/government/statistics/energy-consumption-in-the-uk-2025
- **NYSERDA Patterns and Trends**: https://www.nyserda.ny.gov/About/Publications/Energy-Analysis-Reports-and-Studies/Patterns-and-Trends
- **Anthropic AEI**: Internal Claude AI usage telemetry (O\*NET task mapping)
- **O\*NET**: https://www.onetonline.org/
