"""Optional MLflow logging. Pipelines still run if MLflow is missing or disabled."""

from __future__ import annotations

import contextlib
import os

from chargegap.utils.logger import get_logger
from chargegap.utils.paths import ROOT

log = get_logger("chargegap.tracking")


@contextlib.contextmanager
def mlflow_run(cfg: dict, experiment_key: str, run_name: str):
    """Yield an object with log_params/log_metrics/log_artifact, or a no-op if disabled."""
    if not cfg.get("mlflow", {}).get("enabled", False) or os.environ.get("CHARGEGAP_NO_MLFLOW"):
        yield _NoOp()
        return
    try:
        import mlflow
    except ImportError:  # pragma: no cover
        log.warning("MLflow not installed; skipping tracking")
        yield _NoOp()
        return
    uri = cfg["mlflow"]["tracking_uri"]
    if uri.startswith("sqlite:///") and not uri.startswith("sqlite:////"):
        uri = "sqlite:///" + (ROOT / uri.removeprefix("sqlite:///")).as_posix()
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(cfg["mlflow"]["experiments"][experiment_key])
    with mlflow.start_run(run_name=run_name):
        mlflow.log_param("seed", cfg["seed"])
        yield _MlflowLogger(mlflow)


class _NoOp:
    def log_params(self, *_a, **_k):
        pass

    def log_metrics(self, *_a, **_k):
        pass

    def log_artifact(self, *_a, **_k):
        pass


class _MlflowLogger:
    def __init__(self, mlflow):
        self.m = mlflow

    def log_params(self, params: dict):
        self.m.log_params({k: str(v)[:250] for k, v in params.items()})

    def log_metrics(self, metrics: dict, step: int | None = None):
        clean = {k: float(v) for k, v in metrics.items() if v is not None and v == v}
        self.m.log_metrics(clean, step=step)

    def log_artifact(self, path):
        self.m.log_artifact(str(path))
