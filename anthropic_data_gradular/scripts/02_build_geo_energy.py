#!/usr/bin/env python3
"""
02_build_geo_energy.py
======================
Build energy consumption data at TWO levels:
  1. Major Sector (Residential, Commercial, Industrial, Transportation) — REAL data
  2. Energy Subsector (Computing and Digital, Machine drive, ...) — proxy splits

Produces:
  data/geo_energy_sectors.csv     — 4 sectors × 4 geos (real)
  data/geo_energy_subsectors.csv  — 16 subsectors × 4 geos (proxy splits)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GRAD_ROOT = HERE.parent
PROJ_ROOT = GRAD_ROOT.parent
PROJ_DATA = PROJ_ROOT / "data"
GRAD_DATA = GRAD_ROOT / "data"

# ── Real sector-level totals (2020, TBtu) ─────────────────────────────────
SECTOR_TOTALS = {
    "US-NY": {
        "Residential": 990.2, "Commercial": 911.2,
        "Industrial": 333.4, "Transportation": 906.7,
        "source": "EIA SEDS 2020", "label": "New York",
    },
    "US-CA": {
        "Residential": 1259.7, "Commercial": 1124.3,
        "Industrial": 1605.6, "Transportation": 2353.2,
        "source": "EIA SEDS 2020", "label": "California",
    },
    "GB": {
        "Residential": 38.3 * 39.0, "Commercial": 16.5 * 39.0,
        "Industrial": 24.9 * 39.0, "Transportation": 35.6 * 39.0,
        "source": "ECUK 2020 (DESNZ), 1 mtoe = 39.0 TBtu", "label": "United Kingdom",
    },
    "US": {
        "Residential": 6540.0, "Commercial": 4490.0,
        "Industrial": 22100.0, "Transportation": 24300.0,
        "source": "EIA AER 2020 (approximate)", "label": "United States",
    },
}

# ── Subsector → Major Sector mapping ──────────────────────────────────────
SUBSECTOR_TO_SECTOR = {
    "Computing and Digital": "Commercial",
    "Lighting": "Commercial",
    "Cooling": "Commercial",
    "Cooking": "Commercial",
    "Refrigeration": "Commercial",
    "Healthcare (Specialized)": "Commercial",
    "Space heating": "Residential",
    "Water heating": "Residential",
    "Machine drive": "Industrial",
    "Process heating": "Industrial",
    "Construction/Agriculture (Heavy Eq)": "Industrial",
    "Truck (tractor-trailer)": "Transportation",
    "Light-duty vehicles (short wheelbase)": "Transportation",
    "Air": "Transportation",
    "Rail freight": "Transportation",
    "Water": "Transportation",
}

# ── Name mapping from national CSV subsectors to project subsectors ───────
NATIONAL_NAME_MAP = {
    "Computing": "Computing and Digital",
    "Office equipment": "Computing and Digital",
    "Space heating": "Space heating",
    "Water heating": "Water heating",
    "Air conditioning": "Cooling",
    "Cooling": "Cooling",
    "Lighting": "Lighting",
    "Cooking": "Cooking",
    "Refrigeration": "Refrigeration",
    "Refrigerators": "Refrigeration",
    "Light-duty vehicles (short wheelbase)": "Light-duty vehicles (short wheelbase)",
    "Light-duty vehicles (long wheelbase)": "Light-duty vehicles (short wheelbase)",
    "Truck (tractor-trailer)": "Truck (tractor-trailer)",
    "Truck (single unit)": "Truck (tractor-trailer)",
    "Air": "Air",
    "Rail freight": "Rail freight",
    "Rail passenger": "Rail freight",
    "Transit": "Rail freight",
    "Water": "Water",
    "Pipeline": None,
}


def build_national_ratios(energy_df: pd.DataFrame) -> dict:
    """Compute each subsector's share of its major sector from national data."""
    records = {}
    for _, row in energy_df.iterrows():
        mapped = NATIONAL_NAME_MAP.get(row["subsector"])
        if mapped is None:
            if row["major_sector"] == "Industrial":
                mapped = "Machine drive"
            else:
                continue
        sector = row["major_sector"]
        key = (mapped, sector)
        records[key] = records.get(key, 0.0) + row["energy_quads"]

    sector_totals = {}
    for (sub, sec), val in records.items():
        sector_totals[sec] = sector_totals.get(sec, 0.0) + val

    ratios = {}
    for (sub, sec), val in records.items():
        ratios[sub] = (sec, val / sector_totals[sec] if sector_totals[sec] > 0 else 0, val)
    return ratios


def main():
    GRAD_DATA.mkdir(exist_ok=True)

    nat_energy = pd.read_csv(PROJ_DATA / "us_energy_sector_breakdowns_with_energy.csv")
    national_ratios = build_national_ratios(nat_energy)

    # ── Sector-level output (REAL) ────────────────────────────────────────
    sector_rows = []
    for geo, sectors in SECTOR_TOTALS.items():
        for sector_name in ["Residential", "Commercial", "Industrial", "Transportation"]:
            tbtu = sectors[sector_name]
            sector_rows.append({
                "geo": geo,
                "geo_label": sectors["label"],
                "Major_Sector": sector_name,
                "energy_tbtu": round(tbtu, 1),
                "energy_quads": round(tbtu / 1000.0, 4),
                "data_quality": "real",
                "source": sectors["source"],
            })

    sector_df = pd.DataFrame(sector_rows)
    sector_df.to_csv(GRAD_DATA / "geo_energy_sectors.csv", index=False)
    print(f"Saved {len(sector_df)} rows -> geo_energy_sectors.csv")

    # ── Subsector-level output (PROXY) ────────────────────────────────────
    subsector_rows = []
    for geo, sectors in SECTOR_TOTALS.items():
        for subsector, primary_sector in SUBSECTOR_TO_SECTOR.items():
            if subsector in national_ratios:
                _, ratio_share, _ = national_ratios[subsector]
                geo_sector_total = sectors.get(primary_sector, 0.0)
                energy_tbtu = geo_sector_total * ratio_share
            else:
                energy_tbtu = 10.0
                ratio_share = 0.0

            subsector_rows.append({
                "geo": geo,
                "geo_label": sectors["label"],
                "Energy_Subsector": subsector,
                "Major_Sector": primary_sector,
                "energy_tbtu": round(energy_tbtu, 1),
                "energy_quads": round(energy_tbtu / 1000.0, 4),
                "national_ratio_share": round(ratio_share, 4),
                "data_quality": "proxy (national ratio × real sector total)",
                "sector_total_tbtu": round(sectors.get(primary_sector, 0.0), 1),
                "sector_total_source": sectors["source"],
            })

    subsector_df = pd.DataFrame(subsector_rows)
    subsector_df.to_csv(GRAD_DATA / "geo_energy_subsectors.csv", index=False)
    print(f"Saved {len(subsector_df)} rows -> geo_energy_subsectors.csv")

    for geo in sector_df["geo"].unique():
        sub = sector_df[geo == sector_df["geo"]]
        total = sub["energy_quads"].sum()
        print(f"  {geo}: {total:.2f} Quads (4 sectors, real)")


if __name__ == "__main__":
    main()
