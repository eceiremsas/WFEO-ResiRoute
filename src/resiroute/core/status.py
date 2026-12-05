"""Probabilistic link status classes (proposal, section 4.3).

=====================  ==================================================
Status                 Condition
=====================  ==================================================
Closed                 P_exceed >= 0.8
Likely closed          0.3 <= P_exceed < 0.8, or data missing or stale
No known obstruction   P_exceed < 0.3 and data current
=====================  ==================================================

The system never declares a link "safe". When data is missing the default status is
"likely closed".
"""

from __future__ import annotations

from enum import StrEnum

CLOSED_THRESHOLD = 0.8
LIKELY_CLOSED_THRESHOLD = 0.3


class LinkStatus(StrEnum):
    CLOSED = "closed"
    LIKELY_CLOSED = "likely_closed"
    NO_KNOWN_OBSTRUCTION = "no_known_obstruction"

    @property
    def label_tr(self) -> str:
        return {
            LinkStatus.CLOSED: "Kapalı",
            LinkStatus.LIKELY_CLOSED: "Muhtemelen kapalı",
            LinkStatus.NO_KNOWN_OBSTRUCTION: "Bilinen engel yok",
        }[self]

    @property
    def label_en(self) -> str:
        return {
            LinkStatus.CLOSED: "Closed",
            LinkStatus.LIKELY_CLOSED: "Likely closed",
            LinkStatus.NO_KNOWN_OBSTRUCTION: "No known obstruction",
        }[self]

    @property
    def severity(self) -> int:
        """Ordinal severity; higher is more restrictive."""
        return {
            LinkStatus.NO_KNOWN_OBSTRUCTION: 0,
            LinkStatus.LIKELY_CLOSED: 1,
            LinkStatus.CLOSED: 2,
        }[self]


def classify_status(p_exceed: float | None, data_current: bool = True) -> LinkStatus:
    """Map an exceedance probability to a link status.

    Args:
        p_exceed: Probability that the link is impassable, or ``None`` if unknown.
        data_current: False if the underlying data is missing or stale.

    Returns:
        The conservative status. Missing or stale data never yields ``NO_KNOWN_OBSTRUCTION``.
    """
    if p_exceed is None:
        return LinkStatus.LIKELY_CLOSED
    if not 0.0 <= p_exceed <= 1.0:
        raise ValueError(f"probability out of range: {p_exceed}")
    if p_exceed >= CLOSED_THRESHOLD:
        return LinkStatus.CLOSED
    if p_exceed >= LIKELY_CLOSED_THRESHOLD or not data_current:
        return LinkStatus.LIKELY_CLOSED
    return LinkStatus.NO_KNOWN_OBSTRUCTION
