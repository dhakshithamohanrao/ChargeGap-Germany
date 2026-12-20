import pandas as pd

from chargegap.harmonize.boundaries import aggregate_after_merge, remap_codes
from chargegap.utils.config import load_districts_mapping


def test_merger_codes_are_remapped_and_summed():
    mapping = load_districts_mapping()
    df = pd.DataFrame(
        {
            "district_id": ["03152", "03156", "09162"],
            "period": [2015] * 3,
            "bev_count": [10, 5, 7],
            "phev_count": [1, 1, 1],
            "total_vehicles": [100, 50, 70],
        }
    )
    out, changes = remap_codes(df, mapping, "registrations")
    out = aggregate_after_merge(out, ["district_id", "period"], ["bev_count", "phev_count", "total_vehicles"])
    row = out.set_index("district_id").loc["03159"]
    assert row["bev_count"] == 15 and row["total_vehicles"] == 150
    assert {c["old"] for c in changes} == {"03152", "03156"}


def test_population_weighted_shares():
    df = pd.DataFrame(
        {
            "district_id": ["a", "a"],
            "year": [2015, 2015],
            "population": [300, 100],
            "apartment_share": [0.2, 0.6],
            "income": [20000.0, 30000.0],
        }
    )
    out = aggregate_after_merge(df, ["district_id", "year"], ["population"], ["apartment_share", "income"], "population")
    assert abs(out["apartment_share"].iloc[0] - 0.3) < 1e-9
    assert abs(out["income"].iloc[0] - 22500) < 1e-9


def test_no_old_codes_after_harmonization(tables):
    for name in ("chargers", "registrations", "demographics"):
        assert not tables[name]["district_id"].isin(["03152", "03156"]).any()
