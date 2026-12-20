"""External benchmark (P1.3): compare the ranking with the EU AFIR fleet-based targets.

The EU Alternative Fuels Infrastructure Regulation (Regulation (EU) 2023/1804, Art. 3) asks member
states for at least 1.3 kW of public charging power per registered BEV and 0.8 kW per registered
PHEV. Applied per district, it gives a simple, policy-defined gap to set next to ours.
"""

from __future__ import annotations

import pandas as pd
from scipy.stats import spearmanr

AFIR_KW_PER_BEV = 1.3
AFIR_KW_PER_PHEV = 0.8


def afir_gap(scored: pd.DataFrame) -> pd.DataFrame:
    """Needs ev, equiv_ratio (BEV + 0.5 PHEV over BEV + PHEV), ac_kw, dc_kw."""
    d = scored.copy()
    bev_share = (2 * d["equiv_ratio"] - 1).clip(0, 1)
    bev = d["ev"] * bev_share
    phev = d["ev"] - bev
    d["afir_required_kw"] = AFIR_KW_PER_BEV * bev + AFIR_KW_PER_PHEV * phev
    d["afir_gap_kw"] = d["afir_required_kw"] - (d["ac_kw"] + d["dc_kw"])
    d["afir_gap_rel"] = d["afir_gap_kw"] / d["afir_required_kw"]
    d["afir_rank"] = d["afir_gap_rel"].rank(ascending=False, method="first").astype(int)
    return d


def compare(scored: pd.DataFrame, top_n: int) -> tuple[pd.DataFrame, dict]:
    d = afir_gap(scored)
    rho = spearmanr(d["rank"], d["afir_rank"]).statistic
    ours, theirs = set(d.nsmallest(top_n, "rank")["district_id"]), set(d.nsmallest(top_n, "afir_rank")["district_id"])
    summary = {
        "spearman_rank_correlation": float(rho),
        "top_overlap": len(ours & theirs) / top_n,
        "districts_meeting_afir": int((d["afir_gap_kw"] <= 0).sum()),
        "national_afir_required_mw": float(d["afir_required_kw"].sum() / 1000),
        "national_existing_mw": float((d["ac_kw"] + d["dc_kw"]).sum() / 1000),
        "national_chargegap_required_mw": float((d["req_ac_kw"] + d["req_dc_kw"]).sum() / 1000),
        "only_in_ours": sorted(ours - theirs),
        "only_in_afir": sorted(theirs - ours),
    }
    return d[["district_id", "rank", "afir_rank", "afir_required_kw", "afir_gap_kw", "afir_gap_rel"]], summary
