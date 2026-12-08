"""Exception hierarchy shared by the data layer and the legacy loader."""

from __future__ import annotations


class DataLoadError(RuntimeError):
    """The dataset cannot be loaded or is unusable."""


class ValidationError(DataLoadError):
    """Validation found one or more blocking (error-severity) problems."""


class CalibrationError(DataLoadError):
    """Source calibration cannot be established from the available data."""
