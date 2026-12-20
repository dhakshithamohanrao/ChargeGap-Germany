"""Stage 4: build the district-year feature table.

    python pipelines/run_features.py
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import pandas as pd

from chargegap.features.build_features import MODEL_FEATURES, build_features
from chargegap.utils.config import load_config
from chargegap.utils.logger import get_logger
from chargegap.utils.paths import path

log = get_logger("pipeline.features")


def main() -> pd.DataFrame:
    cfg = load_config()
    interim, processed = path(cfg, "interim"), path(cfg, "processed")
    t = {n: pd.read_parquet(interim / f"{n}.parquet") for n in
         ("registrations", "demographics", "commuting", "traffic", "supply", "districts")}
    feat = build_features(t["registrations"], t["demographics"], t["commuting"], t["traffic"], t["supply"],
                          cfg["demand"]["phev_weight"], t["districts"])
    feat.to_parquet(processed / "features.parquet", index=False)
    miss = feat[MODEL_FEATURES].isna().mean().round(3)
    log.info("features: %d rows x %d cols; missing share per model feature:\n%s",
             len(feat), feat.shape[1], miss[miss > 0].to_string() or "none")
    return feat


if __name__ == "__main__":
    main()
