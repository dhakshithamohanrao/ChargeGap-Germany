"""Cached readers for the precomputed artifacts. The app never runs the pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "data" / "artifacts"
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

DISCLAIMER = (
    "ChargeGap Germany is a learning and portfolio project. Its scores are statistical estimates from "
    "public-style data (this deployment uses a synthetic sample). They measure charging availability, not "
    "utilization, do not assess grid capacity, and are not investment, planning or legal advice."
)


@st.cache_data(max_entries=64)
def _parquet(name: str, mtime: float) -> pd.DataFrame:
    return pd.read_parquet(ART / f"{name}.parquet")


@st.cache_data(max_entries=32)
def _json(name: str, mtime: float) -> dict:
    return json.loads((ART / f"{name}.json").read_text(encoding="utf-8"))


def parquet(name: str) -> pd.DataFrame:
    """Read an artifact; the cache refreshes when the pipeline rewrites the file."""
    f = ART / f"{name}.parquet"
    return _parquet(name, f.stat().st_mtime)


def json_artifact(name: str) -> dict:
    f = ART / f"{name}.json"
    return _json(name, f.stat().st_mtime)


def artifacts_ready() -> bool:
    return (ART / "gap_scores.parquet").exists()


def footer() -> None:
    st.divider()
    st.caption(f":material/info: {DISCLAIMER}")
