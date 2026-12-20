"""Drift checks on new downloads (P4.1): schema, volume and value ranges against a reference profile.

`profile()` summarises a table; `check()` compares a new table's profile with the stored reference
and returns a list of problems. run_ingestion fails when a check fails and drift.fail_on_drift is on.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def profile(df: pd.DataFrame) -> dict:
    num = df.select_dtypes("number")
    return {
        "columns": sorted(map(str, df.columns)),
        "rows": int(len(df)),
        "numeric": {
            c: {
                "min": float(num[c].min()),
                "max": float(num[c].max()),
                "mean": float(num[c].mean()),
                "null_share": float(num[c].isna().mean()),
            }
            for c in num.columns
        },
    }


def check(new: dict, ref: dict, volume_tolerance: float = 0.5, range_tolerance: float = 3.0) -> list[str]:
    problems = []
    missing = set(ref["columns"]) - set(new["columns"])
    if missing:
        problems.append(f"missing columns {sorted(missing)}")
    if ref["rows"] and abs(new["rows"] - ref["rows"]) / ref["rows"] > volume_tolerance:
        problems.append(f"row count {new['rows']} vs reference {ref['rows']} (> {volume_tolerance:.0%} change)")
    for c, r in ref["numeric"].items():
        n = new["numeric"].get(c)
        if n is None:
            continue
        span = max(r["max"] - r["min"], 1e-9)
        if n["max"] > r["max"] + range_tolerance * span or n["min"] < r["min"] - range_tolerance * span:
            problems.append(f"{c}: range [{n['min']:.3g}, {n['max']:.3g}] far outside reference [{r['min']:.3g}, {r['max']:.3g}]")
        if n["null_share"] > r["null_share"] + 0.2:
            problems.append(f"{c}: null share jumped to {n['null_share']:.0%}")
    return problems


def run_drift(tables: dict[str, pd.DataFrame], ref_path: Path, update: bool = False) -> dict[str, list[str]]:
    """Compare every table with the reference profile; write the reference if missing or update=True."""
    profiles = {k: profile(v) for k, v in tables.items()}
    if update or not ref_path.exists():
        ref_path.write_text(json.dumps(profiles, indent=2), encoding="utf-8")
        return {k: [] for k in tables}
    ref = json.loads(ref_path.read_text(encoding="utf-8"))
    return {k: check(profiles[k], ref[k]) if k in ref else [] for k in tables}
