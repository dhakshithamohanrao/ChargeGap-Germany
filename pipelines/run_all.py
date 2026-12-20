"""Rebuild everything from the raw (or sample) files with one command.

    python pipelines/run_all.py              # full rebuild
    python pipelines/run_all.py --sample     # also regenerate the synthetic sample data first
"""

from __future__ import annotations

import argparse
import runpy
import time
from pathlib import Path

import _bootstrap  # noqa: F401

from chargegap.utils.logger import get_logger

log = get_logger("pipeline.all")
HERE = Path(__file__).resolve().parent
STAGES = ["run_ingestion", "run_features", "run_forecast", "run_scoring", "run_evaluation"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="regenerate data/sample first")
    args = ap.parse_args()
    t0 = time.time()
    if args.sample:
        log.info("=== generating sample data ===")
        runpy.run_path(str(HERE.parent / "scripts" / "make_sample_data.py"), run_name="__main__")
    for stage in STAGES:
        log.info("=== %s ===", stage)
        t = time.time()
        runpy.run_path(str(HERE / f"{stage}.py"), run_name="__main__")
        log.info("=== %s done in %.1fs ===", stage, time.time() - t)
    log.info("all stages done in %.1fs. Start the app with:  streamlit run app/streamlit_app.py", time.time() - t0)


if __name__ == "__main__":
    main()
