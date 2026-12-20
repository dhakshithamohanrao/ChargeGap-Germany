"""Public-charging demand estimate and required capacity (kW), AC and DC separately."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Method:
    """Which adjustments are switched on. Method 3 (all on) is the main method."""

    housing: bool = True
    commuting: bool = True
    corridor: bool = True
    split: bool = True  # score AC and DC separately

    @property
    def name(self) -> str:
        return {
            (False, False, False, True): "method1_raw_ev",
            (True, False, False, True): "method2_housing",
            (True, True, True, True): "method3_main",
            (False, True, True, True): "ablation_no_housing",
            (True, False, True, True): "ablation_no_commuting",
            (True, True, False, True): "ablation_no_corridor",
            (True, True, True, False): "ablation_no_ac_dc_split",
        }.get((self.housing, self.commuting, self.corridor, self.split), "custom")


MAIN = Method()
METHOD1 = Method(False, False, False, True)
METHOD2 = Method(True, False, False, True)


def public_demand(df: pd.DataFrame, weights: dict, demand_cfg: dict, method: Method = MAIN) -> pd.DataFrame:
    """Add public_share, public_kwh, req_ac_kw and req_dc_kw.

    Needs columns: ev, equiv_ratio, apartment_share, net_commuter_ratio, corridor_index.
    """
    w = weights["public_demand"]
    out = df.copy()
    apt = out["apartment_share"] if method.housing else out["apartment_share"].mean()
    out["public_share"] = np.clip(w["base_public_share"] + w["apartment_uplift"] * apt, 0.05, 0.95)
    cf = 1 + w["commuter_weight"] * out["net_commuter_ratio"] if method.commuting else 1.0
    out["commuter_factor"] = np.clip(cf, 0.5, 2.0)
    out["public_kwh"] = (out["ev"] * out["equiv_ratio"] * demand_cfg["kwh_per_ev_year"]
                         * out["public_share"] * out["commuter_factor"])
    ac_share = demand_cfg["ac_share"]
    out["req_ac_kw"] = out["public_kwh"] * ac_share / demand_cfg["ac_kwh_per_kw_year"]
    corr = 1 + w["corridor_dc_uplift"] * out["corridor_index"] if method.corridor else 1.0
    out["req_dc_kw"] = out["public_kwh"] * (1 - ac_share) / demand_cfg["dc_kwh_per_kw_year"] * corr
    return out
