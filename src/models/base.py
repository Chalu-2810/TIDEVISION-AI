"""Common interface for all forecasters."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


def check_xy(years, values, min_obs: int) -> tuple[np.ndarray, np.ndarray]:
    """Validate and convert training data to float arrays."""
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    if x.ndim != 1 or y.ndim != 1 or len(x) != len(y):
        raise ValueError("years and values must be 1-D arrays of equal length")
    if len(x) < min_obs:
        raise ValueError(f"At least {min_obs} observations are required; got {len(x)}.")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Training data contain non-finite values.")
    if len(x) > 1 and not (np.diff(x) > 0).all():
        raise ValueError("Training years must be strictly increasing.")
    return x, y


class Forecaster(ABC):
    """A model fitted on (years, values) that predicts values for any years."""

    name: str = "model"
    is_baseline: bool = False

    @abstractmethod
    def fit(self, years, values) -> Forecaster:
        """Fit on training data only and return ``self``."""

    @abstractmethod
    def predict(self, years) -> np.ndarray:
        """Point predictions for the given years."""

    def fitted_values(self) -> np.ndarray:
        """In-sample fitted values on the training years (for residual diagnostics)."""
        raise NotImplementedError

    def training_years(self) -> np.ndarray:
        raise NotImplementedError
