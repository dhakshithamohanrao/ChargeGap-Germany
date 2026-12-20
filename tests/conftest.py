import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "pipelines"))
sys.path.insert(0, str(ROOT))

from chargegap.features.build_features import build_features  # noqa: E402
from chargegap.harmonize.boundaries import aggregate_after_merge, remap_codes  # noqa: E402
from chargegap.ingestion.load_chargers import load_chargers  # noqa: E402
from chargegap.ingestion.load_demographics import load_commuting, load_demographics, load_districts, load_traffic  # noqa: E402
from chargegap.ingestion.load_registrations import load_registrations  # noqa: E402
from chargegap.utils.config import load_config, load_districts_mapping, load_weights  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    c = load_config()
    c["mlflow"]["enabled"] = False
    c["forecasting"]["n_draws"] = 100
    return c


@pytest.fixture(scope="session")
def weights():
    return load_weights()


@pytest.fixture(scope="session")
def tables(cfg):
    """Master tables built from the committed sample data (no pipeline run needed)."""
    from run_ingestion import supply_by_year

    mapping = load_districts_mapping()
    districts = load_districts(cfg)
    ch, _ = load_chargers(cfg)
    ch, _ = remap_codes(ch, mapping, "chargers")
    regs, _ = remap_codes(load_registrations(cfg), mapping, "registrations")
    regs = aggregate_after_merge(regs, ["district_id", "period"], ["bev_count", "phev_count", "total_vehicles"])
    demo, _ = remap_codes(load_demographics(cfg), mapping, "demographics")
    demo = aggregate_after_merge(demo, ["district_id", "year"], ["population"], ["income", "apartment_share"], "population")
    com, _ = remap_codes(load_commuting(cfg), mapping, "commuting")
    com = aggregate_after_merge(com, ["district_id", "year"], ["in_commuters", "out_commuters"])
    tr, _ = remap_codes(load_traffic(cfg), mapping, "traffic")
    tr = aggregate_after_merge(tr, ["district_id", "year"], [], first_cols=["motorway_km", "avg_daily_traffic"])
    years = list(range(cfg["years"]["first"], cfg["years"]["last_observed"] + 1))
    supply = supply_by_year(ch, districts, years)
    return {
        "districts": districts,
        "chargers": ch,
        "registrations": regs,
        "demographics": demo,
        "commuting": com,
        "traffic": tr,
        "supply": supply,
    }


@pytest.fixture(scope="session")
def feat(tables) -> pd.DataFrame:
    t = tables
    return build_features(t["registrations"], t["demographics"], t["commuting"], t["traffic"], t["supply"], 0.5, t["districts"])
