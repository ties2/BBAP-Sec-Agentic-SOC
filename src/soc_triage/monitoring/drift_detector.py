"""Population Stability Index (PSI) for input/feature drift monitoring."""

from __future__ import annotations

import numpy as np


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """PSI < 0.1 stable | 0.1-0.25 moderate shift | > 0.25 significant drift."""
    quantiles = np.quantile(expected, np.linspace(0, 1, bins + 1))
    quantiles[0], quantiles[-1] = -np.inf, np.inf
    e = np.histogram(expected, bins=quantiles)[0] / max(len(expected), 1)
    a = np.histogram(actual, bins=quantiles)[0] / max(len(actual), 1)
    e = np.clip(e, 1e-6, None)
    a = np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))
