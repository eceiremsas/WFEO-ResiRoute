"""Design rainfall (proposal, section 4.1).

Design storms are derived from an intensity-duration-frequency (IDF) relationship of the form

    i(T, t) = a * T^b / (t + c)^d          [mm/h], T in years, t in minutes

and distributed over 5-minute blocks with the alternating block method.

The default coefficients are **illustrative** values of the right order of magnitude for
Istanbul. Operational use requires calibration against the return-period values published by the
Turkish State Meteorological Service (MGM); pass calibrated coefficients through ``IDFCurve``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RETURN_PERIODS_YEARS: tuple[int, ...] = (2, 5, 10, 25, 50, 100)
DURATIONS_MIN: tuple[int, ...] = (30, 60, 180)
BLOCK_MIN = 5


@dataclass(frozen=True)
class IDFCurve:
    a: float = 650.0
    b: float = 0.18
    c: float = 12.0
    d: float = 0.75
    calibrated: bool = False
    source: str = "Illustrative coefficients; calibrate with MGM return-period values."

    def intensity_mm_h(self, return_period_years: float, duration_min: float) -> float:
        if return_period_years <= 0 or duration_min <= 0:
            raise ValueError("return period and duration must be positive")
        return self.a * return_period_years**self.b / (duration_min + self.c) ** self.d


DEFAULT_IDF = IDFCurve()


def design_intensity_mm_h(
    return_period_years: float, duration_min: float, idf: IDFCurve = DEFAULT_IDF
) -> float:
    """Average design intensity over the duration."""
    return idf.intensity_mm_h(return_period_years, duration_min)


def design_depth_mm(
    return_period_years: float, duration_min: float, idf: IDFCurve = DEFAULT_IDF
) -> float:
    """Total design rainfall depth."""
    return design_intensity_mm_h(return_period_years, duration_min, idf) * duration_min / 60.0


def hyetograph(
    return_period_years: float,
    duration_min: int,
    idf: IDFCurve = DEFAULT_IDF,
    block_min: int = BLOCK_MIN,
) -> np.ndarray:
    """Alternating-block hyetograph in mm per block.

    The block depths sum to ``design_depth_mm(return_period_years, duration_min)``.
    """
    if duration_min % block_min:
        raise ValueError("duration must be a multiple of the block length")
    n = duration_min // block_min
    cumulative = np.array(
        [design_depth_mm(return_period_years, (k + 1) * block_min, idf) for k in range(n)]
    )
    increments = np.diff(np.concatenate([[0.0], cumulative]))
    order = np.sort(increments)[::-1]
    blocks = np.zeros(n)
    centre = (n - 1) // 2
    positions = [centre]
    for k in range(1, n):
        offset = (k + 1) // 2
        positions.append(centre + offset if k % 2 else centre - offset)
    for depth, pos in zip(order, positions, strict=True):
        blocks[pos] = depth
    return blocks
