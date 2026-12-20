"""Optional read-only API over the precomputed artifacts.

uvicorn api.main:app --reload        # then open http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from api.schemas import Allocation, DistrictDetail, DistrictScore, Forecast  # noqa: E402
from chargegap.reporting.brief import DISCLAIMER, district_brief  # noqa: E402

ART = ROOT / "data" / "artifacts"
app = FastAPI(title="ChargeGap Germany API", version="1.0.0", description=DISCLAIMER)


@lru_cache(maxsize=16)
def _read(name: str) -> pd.DataFrame:
    return pd.read_parquet(ART / f"{name}.parquet")


def _score(r) -> DistrictScore:
    d = {k: r[k] for k in DistrictScore.model_fields}
    for k in ("gap_ac", "gap_dc"):
        d[k] = None if pd.isna(d[k]) else float(d[k])
    return DistrictScore(**d)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "artifacts": sorted(p.stem for p in ART.glob("*.parquet"))}


@app.get("/ranking", response_model=list[DistrictScore])
def ranking(year: int = Query(2026, ge=2025, le=2028), top: int = Query(20, ge=1, le=400)):
    s = _read("gap_scores")
    s = s[s["year"] == year].nsmallest(top, "rank")
    return [_score(r) for _, r in s.iterrows()]


@app.get("/districts/{district_id}", response_model=DistrictDetail)
def district(district_id: str, year: int = Query(2026, ge=2025, le=2028)):
    s = _read("gap_scores")
    row = s[(s["district_id"] == district_id) & (s["year"] == year)]
    if row.empty:
        raise HTTPException(404, f"unknown district {district_id}")
    r = row.iloc[0]
    fc = _read("forecasts")
    fc = fc[fc["district_id"] == district_id].sort_values("year")
    return DistrictDetail(
        score=_score(r),
        forecast=[Forecast(**{k: f[k] for k in Forecast.model_fields}) for _, f in fc.iterrows()],
        brief=district_brief(r, s["district_id"].nunique()),
    )


@app.get("/budget", response_model=list[Allocation])
def budget():
    return [Allocation(**{k: r[k] for k in Allocation.model_fields}) for _, r in _read("budget_allocation").iterrows()]
