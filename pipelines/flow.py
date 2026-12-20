"""Prefect orchestration of the pipeline stages (P4.3).

    pip install -e ".[orchestration]"
    python pipelines/flow.py                 # one run
    prefect deploy ... / flow.serve(cron=...) for scheduled runs

Each stage is a task with retries, so a failed download can be retried without rerunning everything.
"""

from __future__ import annotations

import runpy
from pathlib import Path

from prefect import flow, task

HERE = Path(__file__).resolve().parent


def _stage(name: str) -> None:
    runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")


@task(retries=2, retry_delay_seconds=60)
def ingestion():
    _stage("run_ingestion")


@task
def features():
    _stage("run_features")


@task
def forecast():
    _stage("run_forecast")


@task
def scoring():
    _stage("run_scoring")


@task
def evaluation():
    _stage("run_evaluation")


@flow(name="chargegap-refresh", log_prints=True)
def chargegap_refresh():
    i = ingestion.submit()
    f = features.submit(wait_for=[i])
    fc = forecast.submit(wait_for=[f])
    s = scoring.submit(wait_for=[fc])
    evaluation.submit(wait_for=[s]).result()


if __name__ == "__main__":
    chargegap_refresh()
