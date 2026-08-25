"""Shared feature transforms — imported by BOTH training and serving.

Keeping transforms here is the structural fix for train/serve skew.
"""

from __future__ import annotations


def alert_to_features(alert_text: str) -> dict[str, float]:
    """TODO: real features (token stats, entity counts, time-of-day, asset tier)."""
    return {"len": float(len(alert_text)), "n_lines": float(alert_text.count("\n") + 1)}
