"""Map every table onto the reference district boundary set and log each change."""

from __future__ import annotations

import pandas as pd

from chargegap.utils.logger import get_logger

log = get_logger("chargegap.harmonize")


def mapping_dict(mapping: dict) -> dict[str, str]:
    return {str(c["old"]).zfill(5): str(c["new"]).zfill(5) for c in mapping.get("changes", [])}


def remap_codes(df: pd.DataFrame, mapping: dict, table: str, col: str = "district_id") -> tuple[pd.DataFrame, list[dict]]:
    """Replace old codes with current ones. Returns the table and a change log."""
    m = mapping_dict(mapping)
    df = df.copy()
    hits = df[col].isin(m.keys())
    changes = []
    if hits.any():
        for old, n in df.loc[hits, col].value_counts().items():
            changes.append({"table": table, "old": old, "new": m[old], "rows": int(n)})
            log.info("%-14s remapped %5d rows %s -> %s", table, n, old, m[old])
        df.loc[hits, col] = df.loc[hits, col].map(m)
    return df, changes


def aggregate_after_merge(df: pd.DataFrame, keys: list[str], sum_cols: list[str],
                          wmean_cols: list[str] | None = None, weight: str | None = None,
                          first_cols: list[str] | None = None) -> pd.DataFrame:
    """After remapping, sum counts and population-weight shares so keys are unique again."""
    wmean_cols = wmean_cols or []
    first_cols = first_cols or []
    tmp = df.copy()
    if wmean_cols:
        for c in wmean_cols:
            tmp[f"__w_{c}"] = tmp[c] * tmp[weight]
    agg = {c: "sum" for c in sum_cols + [f"__w_{c}" for c in wmean_cols]}
    agg.update({c: "max" for c in first_cols})
    out = tmp.groupby(keys, as_index=False).agg(agg)
    for c in wmean_cols:
        out[c] = out.pop(f"__w_{c}") / out[weight]
    return out
