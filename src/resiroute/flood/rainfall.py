"""Design rainfall (proposal, section 4.1).

Design storms are derived from an intensity-duration-frequency (IDF) relationship of the form

    i(T, t) = a * T^b / (t + c)^d          [mm/h], T in years, t in minutes

and distributed over 5-minute blocks with the alternating block method.

The default coefficients are **illustrative, not fitted**: no numerical Istanbul annual-maximum
series or published IDF table could be read for this release. Checked (December 2026):

* Şen & Aksu (2021), "İstanbul İçin Standart Süreli Gözlenen En Büyük Yağışların Eğilimleri",
  Teknik Dergi 32(1) (https://dergipark.org.tr/en/pub/tekderg/article/647558): MGM standard-duration
  annual maxima (5 min - 24 h) of Florya, Sarıyer, Kumköy, Çorlu, Şile, Göztepe and Kartal; IDF
  curves are given only as figures (Sarıyer) and percentage changes, not as fitted coefficients.
* Karakaş & Şen (2019), "İstanbul Yağış Şiddetinin Alansal Tahmini", Su Kaynakları 4(2): a table of
  intensities by return period for five stations (from the İstanbul Havza Planı, 1995) without a
  duration, so it cannot fix an intensity-duration curve.

Operational use requires a Gumbel/GEV fit to the MGM standard-duration annual maxima ("Standart
zamanlarda gözlenen en büyük yağışlar", available on request from MGM); pass the fitted
coefficients through ``IDFCurve(calibrated=True, source=...)``.

Under the illustrative curve the 100-year 3-hour depth is about 87 mm, below the 102 mm the
preregistered peak rule gives Beykoz on 14 October 2026. The library therefore extends to 250 and
500 years, and scenario selection reports when an observation exceeds even the top of the library
(:meth:`~resiroute.flood.scenarios.ScenarioLibrary.exceeds_library`).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RETURN_PERIODS_YEARS: tuple[int, ...] = (2, 5, 10, 25, 50, 100, 250, 500)
DURATIONS_MIN: tuple[int, ...] = (30, 60, 180)
BLOCK_MIN = 5


@dataclass(frozen=True)
class IDFCurve:
    a: float = 650.0
    b: float = 0.18
    c: float = 12.0
    d: float = 0.75
    calibrated: bool = False
    source: str = ("Illustrative coefficients, not fitted to Istanbul data; calibrate with MGM "
                   "standard-duration annual maxima.")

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
