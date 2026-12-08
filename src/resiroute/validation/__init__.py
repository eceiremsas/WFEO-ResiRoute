"""Validation suite (tests A-E of the proposal), synthetic and measured."""

from resiroute.validation.observed import (
    FloodedPoint,
    HourlyRain,
    RainStation,
    SchemaError,
    load_flooded_points,
    load_hourly,
    load_rain_stations,
)
from resiroute.validation.suite import (
    ValidationReport,
    demo_flooded_links,
    rank_and_score,
    run_validation,
)

_LAZY = {"MeasuredValidationReport", "run_validation_measured"}


def __getattr__(name: str):
    # Imported lazily so ``python -m resiroute.validation.measured`` runs without a double import.
    if name in _LAZY:
        from resiroute.validation import measured

        return getattr(measured, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "FloodedPoint",
    "HourlyRain",
    "MeasuredValidationReport",
    "RainStation",
    "SchemaError",
    "ValidationReport",
    "demo_flooded_links",
    "load_flooded_points",
    "load_hourly",
    "load_rain_stations",
    "rank_and_score",
    "run_validation",
    "run_validation_measured",
]
