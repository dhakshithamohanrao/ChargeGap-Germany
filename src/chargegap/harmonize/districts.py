"""District master table helpers."""

from __future__ import annotations

import pandas as pd


def check_coverage(table: pd.DataFrame, districts: pd.DataFrame, name: str, year_col: str) -> list[str]:
    """Return problems: unknown codes, or districts missing in some year."""
    problems = []
    known = set(districts["district_id"])
    unknown = sorted(set(table["district_id"]) - known)
    if unknown:
        problems.append(f"{name}: unknown district codes {unknown[:10]}")
    if year_col:
        counts = table.groupby(year_col)["district_id"].nunique()
        short = counts[counts < len(known)]
        if len(short):
            problems.append(f"{name}: years with missing districts {short.to_dict()}")
    return problems
