"""Pandera schemas and range rules for every master table."""

from __future__ import annotations

import pandas as pd

try:  # pandera >= 0.24 moved the pandas API
    import pandera.pandas as pa
except ImportError:  # pragma: no cover
    import pandera as pa  # type: ignore[no-redef]

from pandera import Check, Column

CODE = Column(str, Check.str_matches(r"^\d{5}$"))

chargers_schema = pa.DataFrameSchema(
    {
        "charger_id": Column(str, unique=True),
        "district_id": CODE,
        "commissioned_date": Column("datetime64[ns]", nullable=False, coerce=True),
        "power_kw": Column(float, Check.in_range(1, 400)),
        "type": Column(str, Check.isin(["AC", "DC"])),
        "operator": Column(str, nullable=True),
        "lat": Column(float, Check.in_range(47.0, 55.5), nullable=True),
        "lon": Column(float, Check.in_range(5.5, 15.5), nullable=True),
    },
    strict=False,
)

registrations_schema = pa.DataFrameSchema(
    {
        "district_id": CODE,
        "period": Column(int, Check.in_range(2000, 2100)),
        "bev_count": Column(int, Check.ge(0)),
        "phev_count": Column(int, Check.ge(0)),
        "total_vehicles": Column(int, Check.gt(0)),
    },
    checks=[
        Check(lambda d: (d["bev_count"] + d["phev_count"] <= d["total_vehicles"]).all(), error="EVs exceed total vehicles"),
    ],
    unique=["district_id", "period"],
)

demographics_schema = pa.DataFrameSchema(
    {
        "district_id": CODE,
        "year": Column(int),
        "population": Column(int, Check.gt(0)),
        "income": Column(float, Check.in_range(5000, 100000)),
        "apartment_share": Column(float, Check.in_range(0, 1)),
    },
    unique=["district_id", "year"],
)

commuting_schema = pa.DataFrameSchema(
    {
        "district_id": CODE,
        "year": Column(int),
        "in_commuters": Column(int, Check.ge(0)),
        "out_commuters": Column(int, Check.ge(0)),
    },
    unique=["district_id", "year"],
)

traffic_schema = pa.DataFrameSchema(
    {
        "district_id": CODE,
        "year": Column(int),
        "motorway_km": Column(float, Check.ge(0)),
        "avg_daily_traffic": Column(int, Check.ge(0)),
    },
    unique=["district_id", "year"],
)

SCHEMAS = {
    "chargers": chargers_schema,
    "registrations": registrations_schema,
    "demographics": demographics_schema,
    "commuting": commuting_schema,
    "traffic": traffic_schema,
}


def validate(name: str, df: pd.DataFrame) -> pd.DataFrame:
    """Validate a table lazily so every failing rule is reported at once."""
    return SCHEMAS[name].validate(df, lazy=True)
