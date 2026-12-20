"""Pooled LightGBM model of next-year log growth, rolled forward for multi-year forecasts."""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

from chargegap.features.build_features import MODEL_FEATURES


def train_gbm(feat: pd.DataFrame, cutoff: int, params: dict, seed: int, features: list[str] = MODEL_FEATURES) -> lgb.LGBMRegressor:
    """Train on rows whose target year is <= cutoff (feature year <= cutoff - 1)."""
    train = feat[(feat["year"] <= cutoff - 1) & feat["target_growth"].notna()].dropna(subset=["growth_1"])
    model = lgb.LGBMRegressor(random_state=seed, **params)
    model.fit(train[features], train["target_growth"])
    model.feature_list_ = list(features)
    return model


def roll_forward(model, feat: pd.DataFrame, cutoff: int, max_h: int) -> pd.DataFrame:
    """Recursive forecast. Context features (income, housing, commuting, corridor, supply)
    are frozen at their cutoff value: no future information is used."""
    state = feat[feat["year"] <= cutoff].sort_values(["district_id", "year"]).groupby("district_id").tail(1).copy()
    state = state.dropna(subset=["growth_1"])
    out = []
    for h in range(1, max_h + 1):
        X = state[getattr(model, "feature_list_", MODEL_FEATURES)].copy()
        g = model.predict(X)
        new_ev = state["ev"].to_numpy() * np.exp(g)
        out.append(pd.DataFrame({"district_id": state["district_id"].to_numpy(), "year": cutoff + h,
                                 "q50": new_ev, "pred_growth": g}))
        # update the dynamic features
        state["growth_3"] = state["growth_2"]
        state["growth_2"] = state["growth_1"]
        state["growth_1"] = g
        state["ev_share"] = state["ev_share"] * new_ev / state["ev"]
        state["chargers_per_1k_ev"] = state["chargers_per_1k_ev"] * state["ev"] / new_ev
        state["ev"] = new_ev
        state["log_ev"] = np.log1p(new_ev)
        state["years_since_first"] = state["years_since_first"] + 1
        if "spatial_growth_1" in state:  # neighbours' growth: use the neighbours' own predicted mean
            state["spatial_growth_1"] = float(np.mean(g))
    return pd.concat(out, ignore_index=True)


def gbm_forecast(feat: pd.DataFrame, cutoff: int, horizons: list[int], params: dict, seed: int,
                 features: list[str] = MODEL_FEATURES):
    model = train_gbm(feat, cutoff, params, seed, features)
    fc = roll_forward(model, feat, cutoff, max(horizons))
    return fc[fc["year"].isin([cutoff + h for h in horizons])].reset_index(drop=True), model
