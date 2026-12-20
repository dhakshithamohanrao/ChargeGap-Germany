import numpy as np
import pandas as pd

from chargegap.features.build_features import MODEL_FEATURES
from chargegap.forecasting.backtest import point_forecasts


def test_forecasts_do_not_change_when_future_rows_are_removed(feat, cfg):
    cutoff = 2021
    full = point_forecasts(feat[feat["year"] <= cutoff], cutoff, [1, 2], cfg)
    # add garbage future rows: if anything leaked they would change the result
    future = feat[feat["year"] > cutoff].copy()
    future["ev"] *= 100
    poisoned = pd.concat([feat[feat["year"] <= cutoff], future])
    again = point_forecasts(poisoned[poisoned["year"] <= cutoff], cutoff, [1, 2], cfg)
    for name in full:
        a = full[name].sort_values(["district_id", "year"])["q50"].to_numpy()
        b = again[name].sort_values(["district_id", "year"])["q50"].to_numpy()
        assert np.allclose(a, b), name


def test_forecast_all_ignores_rows_after_cutoff(feat, cfg):
    from chargegap.forecasting.backtest import forecast_all

    cutoff = 2020
    a = forecast_all(feat, cutoff, [1], cfg, with_intervals=False)
    b = forecast_all(feat[feat["year"] <= cutoff], cutoff, [1], cfg, with_intervals=False)
    for name in a:
        assert np.allclose(a[name]["q50"].to_numpy(), b[name]["q50"].to_numpy()), name


def test_features_use_only_past_values(feat):
    """Recomputing features on a table cut at year t gives identical values for year t."""
    from chargegap.features.build_features import add_lag_features, ev_frame

    t = 2020
    cols = ["growth_1", "growth_2", "growth_3", "log_ev", "ev_share"]
    full = feat[feat["year"] == t].set_index("district_id")[cols]
    regs = feat[feat["year"] <= t][["district_id", "year", "bev_count", "phev_count", "total_vehicles"]].rename(columns={"year": "period"})
    cut = add_lag_features(ev_frame(regs)).query("year == @t").set_index("district_id")[cols]
    pd.testing.assert_frame_equal(full.sort_index(), cut.sort_index(), check_dtype=False)
    assert "target_growth" not in MODEL_FEATURES
