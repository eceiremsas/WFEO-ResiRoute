"""Field-report plug-in (drivers, 112 calls, crews: fallen tree, crash, collapse).

A report's probability of blocking a link decays over time and is reset by a verified report:

    p(t) = p0 * exp(-dt / tau)          tau: report-type time constant (from its half-life)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from resiroute.hazards.base import HazardAssessment, HazardPlugin, combine_independent
from resiroute.network.model import RoadNetwork
from resiroute.provenance import Provenance


@dataclass(frozen=True)
class ReportType:
    key: str
    label_tr: str
    p0: float
    half_life: timedelta

    @property
    def tau_s(self) -> float:
        return self.half_life.total_seconds() / math.log(2.0)


REPORT_TYPES: dict[str, ReportType] = {
    t.key: t
    for t in (
        ReportType("tree", "Devrilen ağaç", 0.7, timedelta(hours=3)),
        ReportType("accident", "Kaza", 0.6, timedelta(hours=1)),
        ReportType("collapse", "Çökme", 0.95, timedelta(hours=48)),
        ReportType("flooding", "Su birikintisi", 0.6, timedelta(hours=2)),
        ReportType("debris", "Moloz / heyelan", 0.7, timedelta(hours=6)),
    )
}

SOURCE_RELIABILITY = {"crew": 1.0, "112": 0.9, "driver": 0.7}


@dataclass(frozen=True)
class FieldReport:
    report_id: str
    link_id: str
    kind: str
    reported_at: datetime
    source: str = "driver"
    verified_at: datetime | None = None
    cleared: bool = False


def report_probability(report: FieldReport, now: datetime) -> float:
    """Current blockage probability contributed by one report."""
    if report.cleared:
        return 0.0
    rtype = REPORT_TYPES[report.kind]
    if report.verified_at is not None:
        p0, t0 = 1.0, report.verified_at
    else:
        p0, t0 = rtype.p0 * SOURCE_RELIABILITY.get(report.source, 0.7), report.reported_at
    dt = max((now - t0).total_seconds(), 0.0)
    return p0 * math.exp(-dt / rtype.tau_s)


class FieldReportPlugin(HazardPlugin):
    key = "field_reports"
    hazard = "field_report"
    data_source = "Driver reports, 112 calls, crew reports"
    resolution = "minutes"
    max_age = timedelta(hours=72)

    def __init__(self, reports: list[FieldReport], provenance: Provenance = Provenance.SYNTHETIC):
        """``provenance`` labels the reports; real feeds must pass ``MEASURED`` explicitly."""
        for r in reports:
            if r.kind not in REPORT_TYPES:
                raise ValueError(f"unknown report type '{r.kind}'")
        self.reports = list(reports)
        self.provenance = provenance

    def assess(self, network: RoadNetwork, now: datetime) -> HazardAssessment:
        per_link: dict[str, list[float]] = {}
        for report in self.reports:
            if report.link_id not in network.links:
                continue
            per_link.setdefault(report.link_id, []).append(report_probability(report, now))
        probs = {lid: combine_independent(ps) for lid, ps in per_link.items()}
        newest = max((r.verified_at or r.reported_at for r in self.reports), default=None)
        return HazardAssessment(
            plugin=self.key,
            hazard=self.hazard,
            provenance=self.provenance,
            observed_at=newest,
            max_age=self.max_age,
            block_probability={k: v for k, v in probs.items() if v > 1e-3},
            notes=["Report probabilities decay exponentially; verification resets them."],
        )
