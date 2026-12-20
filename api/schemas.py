"""Response models for the optional ChargeGap API."""

from __future__ import annotations

from pydantic import BaseModel


class DistrictScore(BaseModel):
    district_id: str
    name: str
    state: str
    year: int
    rank: int
    gap_score: float
    gap_ac: float | None
    gap_dc: float | None
    gap_ac_kw: float
    gap_dc_kw: float
    rank_stability: float
    top_drivers: str


class Forecast(BaseModel):
    district_id: str
    year: int
    q10: float
    q50: float
    q90: float


class DistrictDetail(BaseModel):
    score: DistrictScore
    forecast: list[Forecast]
    brief: str


class Allocation(BaseModel):
    name: str
    state: str
    district_id: str
    type: str
    chargers: int
    kw_added: float
    cost_eur: float
