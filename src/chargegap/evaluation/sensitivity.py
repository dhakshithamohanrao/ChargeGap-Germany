"""How much do rankings depend on the weights and assumptions?"""

from __future__ import annotations

import copy
import itertools

import pandas as pd
from scipy.stats import spearmanr

from chargegap.scoring.gap_score import gap_scores

GAP_KEYS = {"w_ac", "w_relative"}


def weight_grid(weights: dict) -> list[dict]:
    keys = list(weights["ranges"].keys())
    combos = []
    for vals in itertools.product(*(weights["ranges"][k] for k in keys)):
        w = copy.deepcopy(weights)
        for k, v in zip(keys, vals, strict=False):
            if k in GAP_KEYS:
                w["gap"][k] = v
                other = {"w_ac": "w_dc", "w_relative": "w_absolute"}[k]
                w["gap"][other] = round(1 - v, 6)
            else:
                w["public_demand"][k] = v
        combos.append(w)
    return combos


def sensitivity(base: pd.DataFrame, weights: dict, demand_cfg: dict, top_n: int) -> tuple[pd.DataFrame, dict]:
    ref = gap_scores(base, weights, demand_cfg).set_index("district_id")["rank"]
    in_top = pd.Series(0.0, index=ref.index)
    rhos, overlaps = [], []
    grid = weight_grid(weights)
    for w in grid:
        r = gap_scores(base, w, demand_cfg).set_index("district_id")["rank"].reindex(ref.index)
        in_top += r <= top_n
        rhos.append(spearmanr(ref, r).statistic)
        overlaps.append(len(set(ref[ref <= top_n].index) & set(r[r <= top_n].index)) / top_n)
    per = (in_top / len(grid)).rename("weight_stability").reset_index()
    summary = {
        "settings": len(grid),
        "spearman_min": float(min(rhos)),
        "spearman_median": float(pd.Series(rhos).median()),
        "top_overlap_min": float(min(overlaps)),
        "top_overlap_median": float(pd.Series(overlaps).median()),
    }
    return per, summary
