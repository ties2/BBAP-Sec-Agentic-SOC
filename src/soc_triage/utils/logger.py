"""Structured, append-only per-component logging (adapted from the MLOps reference)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

_LOG_DIR: Path | None = None


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def setup_logger(project_root: Path | None = None) -> None:
    global _LOG_DIR
    root = project_root or get_project_root()
    _LOG_DIR = root / "logs"
    _LOG_DIR.mkdir(parents=True, exist_ok=True)


def get_logger(name: str) -> logging.Logger:
    if _LOG_DIR is None:
        setup_logger()
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)
        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        fh = logging.FileHandler(_LOG_DIR / f"{name}.log", mode="a", encoding="utf-8")
        fh.setFormatter(fmt)
        ch = logging.StreamHandler(sys.stderr)
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(ch)
        logger.propagate = False
    return logger
