"""Data provenance labels.

Design principle (proposal, section 12): measured, simulated and synthetic values are labelled
separately in every output. Every object that leaves the system carries one of these labels.
"""

from __future__ import annotations

from enum import StrEnum


class Provenance(StrEnum):
    """Origin of a value."""

    MEASURED = "measured"
    """Observed by an instrument, satellite or verified field report."""

    SIMULATED = "simulated"
    """Produced by a model (e.g. Monte Carlo flood depth)."""

    SYNTHETIC = "synthetic"
    """Fabricated for demonstration (e.g. team positions, card taps, demo network)."""

    ESTIMATE = "estimate"
    """Derived with published factors but not measured (e.g. emission savings)."""


def combine(*labels: Provenance) -> Provenance:
    """Return the weakest provenance of a derived value.

    A value derived from synthetic inputs is synthetic; from simulated inputs is simulated.
    """
    order = [Provenance.SYNTHETIC, Provenance.ESTIMATE, Provenance.SIMULATED, Provenance.MEASURED]
    if not labels:
        raise ValueError("at least one provenance label is required")
    return min(labels, key=order.index)
