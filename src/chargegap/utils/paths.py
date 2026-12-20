"""Project paths, resolved from the repository root."""

from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists() and (parent / "config").is_dir():
            return parent
    return Path.cwd()


ROOT = project_root()


def path(cfg: dict, key: str) -> Path:
    """Absolute path for a key under ``paths`` in config.yaml, created if missing."""
    p = ROOT / cfg["paths"][key]
    p.mkdir(parents=True, exist_ok=True)
    return p
