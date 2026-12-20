import pandas as pd

from chargegap.ingestion.common import norm_code
from chargegap.ingestion.load_chargers import classify_type, clean_chargers
from chargegap.ingestion.validate import validate


def test_norm_code_pads_to_five_digits():
    assert norm_code(pd.Series(["9162", "11000", "1002.0"])).tolist() == ["09162", "11000", "01002"]


def test_classify_ac_dc_from_plug_then_power():
    power = pd.Series([22.0, 150.0, 11.0, 75.0])
    plug = pd.Series(["Typ 2", "CCS", "CHAdeMO", None])
    assert classify_type(power, plug).tolist() == ["AC", "DC", "DC", "DC"]


def test_clean_chargers_drops_bad_rows():
    raw = pd.DataFrame(
        {
            "charger_id": ["a", "a", "b", "c", "d", "e"],
            "district_code": ["9162"] * 6,
            "commissioned_date": ["2020-01-05", "2020-01-05", "not a date", "2031-01-01", "2021-03-03", "2022-04-04"],
            "power_kw": [22, 22, 22, 22, 9999, None],
            "plug_type": ["Typ 2"] * 6,
            "operator": ["x"] * 6,
            "lat": [48.1] * 6,
            "lon": [11.5] * 6,
        }
    )
    out, dropped = clean_chargers(raw, last_year=2024)
    assert out["charger_id"].tolist() == ["a"]
    assert dropped["exact duplicates"] == 1
    assert dropped["unparseable date"] == 1
    assert dropped["date after last observed year"] == 1
    assert out["commissioned_date"].dt.year.max() <= 2024


def test_master_tables_pass_validation(tables):
    for name in ("chargers", "registrations", "demographics", "commuting", "traffic"):
        validate(name, tables[name])


def test_every_district_every_year(tables):
    regs = tables["registrations"]
    assert regs.groupby("period")["district_id"].nunique().eq(len(tables["districts"])).all()
    assert not regs.duplicated(["district_id", "period"]).any()
