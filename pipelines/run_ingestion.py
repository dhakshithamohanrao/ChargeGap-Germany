"""Stage 1-2: ingest raw files, validate, harmonize boundaries, write master tables.

python pipelines/run_ingestion.py
"""

from __future__ import annotations

import json

import _bootstrap  # noqa: F401
import pandas as pd

from chargegap.harmonize.boundaries import aggregate_after_merge, remap_codes
from chargegap.harmonize.districts import check_coverage
from chargegap.ingestion.drift import run_drift
from chargegap.ingestion.load_chargers import load_chargers
from chargegap.ingestion.load_demographics import load_commuting, load_demographics, load_districts, load_traffic
from chargegap.ingestion.load_registrations import load_registrations
from chargegap.ingestion.validate import validate
from chargegap.utils.config import load_config, load_districts_mapping
from chargegap.utils.logger import get_logger
from chargegap.utils.paths import path

log = get_logger("pipeline.ingestion")


def supply_by_year(chargers: pd.DataFrame, districts: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    """Cumulative AC/DC capacity per district at the end of each year."""
    c = chargers.assign(year=chargers["commissioned_date"].dt.year)
    added = c.pivot_table(index=["district_id", "year"], columns="type", values="power_kw", aggfunc=["sum", "count"], fill_value=0)
    added.columns = [f"{'kw' if a == 'sum' else 'n'}_{t.lower()}" for a, t in added.columns]
    grid = pd.MultiIndex.from_product([districts["district_id"], years], names=["district_id", "year"])
    added = added.reindex(grid, fill_value=0)
    for col in ("kw_ac", "kw_dc", "n_ac", "n_dc"):
        if col not in added:
            added[col] = 0
    cum = added.groupby(level=0).cumsum().reset_index()
    cum = cum.rename(columns={"kw_ac": "ac_kw", "kw_dc": "dc_kw", "n_ac": "ac_points", "n_dc": "dc_points"})
    return cum[["district_id", "year", "ac_kw", "dc_kw", "ac_points", "dc_points"]]


def main() -> dict:
    cfg = load_config()
    mapping = load_districts_mapping()
    interim = path(cfg, "interim")
    reports = path(cfg, "reports")
    years = list(range(cfg["years"]["first"], cfg["years"]["last_observed"] + 1))
    log.info("data source: %s", cfg["data_source"])

    districts = load_districts(cfg)
    chargers, dropped = load_chargers(cfg)
    regs = load_registrations(cfg)
    demo = load_demographics(cfg)
    com = load_commuting(cfg)
    tr = load_traffic(cfg)

    # --- harmonize to the reference boundary set ---
    changes = []
    chargers, ch = remap_codes(chargers, mapping, "chargers")
    changes += ch
    regs, ch = remap_codes(regs, mapping, "registrations")
    changes += ch
    demo, ch = remap_codes(demo, mapping, "demographics")
    changes += ch
    com, ch = remap_codes(com, mapping, "commuting")
    changes += ch
    tr, ch = remap_codes(tr, mapping, "traffic")
    changes += ch

    regs = aggregate_after_merge(regs, ["district_id", "period"], ["bev_count", "phev_count", "total_vehicles"])
    demo = aggregate_after_merge(demo, ["district_id", "year"], ["population"], ["income", "apartment_share"], "population")
    com = aggregate_after_merge(com, ["district_id", "year"], ["in_commuters", "out_commuters"])
    tr = aggregate_after_merge(tr, ["district_id", "year"], [], first_cols=["motorway_km", "avg_daily_traffic"])
    demo["income"] = demo["income"].astype(float)
    tr["motorway_km"] = tr["motorway_km"].astype(float)
    tr["avg_daily_traffic"] = tr["avg_daily_traffic"].astype("int64")

    # --- validate ---
    tables = {"chargers": chargers, "registrations": regs, "demographics": demo, "commuting": com, "traffic": tr}
    for name in tables:
        tables[name] = validate(name, tables[name])
        log.info("validated %-14s %6d rows  OK", name, len(tables[name]))

    problems = []
    for name, t in tables.items():
        problems += check_coverage(t, districts, name, "period" if name == "registrations" else ("" if name == "chargers" else "year"))
    if problems:
        raise ValueError("Master table problems:\n" + "\n".join(problems))
    assert (tables["chargers"]["commissioned_date"].dt.year <= cfg["years"]["last_observed"]).all(), "future dates"

    supply = supply_by_year(tables["chargers"], districts, years)

    # drift checks against the reference profile (written on the first run)
    drift_cfg = cfg.get("drift", {})
    ref = path(cfg, "labelled") / f"reference_profile_{cfg['data_source']}.json"
    drift = run_drift(tables, ref, update=drift_cfg.get("update_reference", False))
    drift_problems = {k: v for k, v in drift.items() if v}
    if drift_problems:
        msg = "; ".join(f"{k}: {p}" for k, v in drift_problems.items() for p in v)
        if drift_cfg.get("fail_on_drift", True):
            raise ValueError(f"Data drift detected: {msg}. If the change is expected, set drift.update_reference: true once.")
        log.warning("data drift: %s", msg)
    else:
        log.info("drift check passed against %s", ref.name)

    districts.to_parquet(interim / "districts.parquet", index=False)
    for name, t in tables.items():
        t.to_parquet(interim / f"{name}.parquet", index=False)
    supply.to_parquet(interim / "supply.parquet", index=False)

    report = {
        "dropped_rows": dropped,
        "boundary_changes": changes,
        "drift": drift,
        "rows": {k: int(len(v)) for k, v in tables.items()},
        "districts": int(len(districts)),
    }
    (reports / "ingestion_log.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("wrote master tables to %s", interim)
    return report


if __name__ == "__main__":
    main()
