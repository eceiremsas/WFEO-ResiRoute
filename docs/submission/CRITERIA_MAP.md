# Criteria map and self-assessment

The official judging criteria and weights are from the
[Challenge 4 page](https://worldengineeringday.net/hackathon/2027-challenge-4/) and the
[hackathon page](https://worldengineeringday.net/hackathon/), accessed 2026-12-08. They are
identical on both pages.

| Criterion (official wording) | Weight |
|---|---:|
| Innovation and Creativity | 15 % |
| Engineering Design and Technical Quality | 20 % |
| Technical Feasibility and Practical Implementation | 20 % |
| Affordability and Sustainability | 15 % |
| Inclusiveness, Scalability and Societal Impact | 20 % |
| Prototype Functionality and Demonstration | 10 % |

Challenge 4 deliverables: **Technical Design** → [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md);
**Feasibility Study** (technical feasibility, estimated costs, maintenance, practical
implementation) → [FEASIBILITY.md](FEASIBILITY.md); **Small Prototype** ("a simple physical or
digital model") → live dashboard and repository (TECHNICAL_DESIGN §9).

## 1. Evidence per criterion

### Innovation and Creativity (15 %)

| Claim | Evidence | Video |
|---|---|---|
| Passability is computed **per vehicle class** (8 classes), and coverage is measured on each team's own class graph | `core/vehicles.py`, `engine/`, `access/coverage.py`; TECHNICAL_DESIGN §4.2–4.3 | 0:17–1:50 |
| Probability with a "never safe" rule instead of a binary flood map | `core/status.classify_status`; TECHNICAL_DESIGN §4.2 | 1:23 |
| Satellite rainfall *selects* a pre-computed scenario instead of driving a model | `flood/selection.py`; TECHNICAL_DESIGN §4.1 | 2:27 |
| One engine for several hazards through one plug-in interface | `hazards/`; synthetic test E | — |
| Preregistered, falsifiable validation with a strong no-model baseline (B1) | PREREGISTRATION.md; TECHNICAL_DESIGN §8.2 | 3:49 |

### Engineering Design and Technical Quality (20 %)

| Claim | Evidence |
|---|---|
| Every equation and parameter is documented with the module that implements it | [METHODOLOGY.md](../METHODOLOGY.md) |
| Design decisions and their costs are stated explicitly | TECHNICAL_DESIGN §6 |
| Safety properties are enforced in code: `require_approved`, HTTP 409, named operator, no self-approval | `decision/workflow.py`, docs/API.md; TECHNICAL_DESIGN §7 |
| Tamper-evident audit chain, verified in Python and JavaScript | `decision/audit.py`; Node parity test (ARCHITECTURE §5) |
| Open standards for outputs | CAP 1.2 (`dissemination/cap.py`), Waze CIFS, GeoJSON |
| Software quality | 241 tests at 1.2.0, ruff, CI on Python 3.11–3.13 (README) |

### Technical Feasibility and Practical Implementation (20 %)

| Claim | Evidence |
|---|---|
| Runs on a laptop and offline; core needs only NumPy, NetworkX, FastAPI and ReportLab | `pyproject.toml` |
| OSM import for real cities | `network/osm.py` |
| Real-event measurement with measured gauges and a frozen protocol | `validation/measured.py`, `data/istanbul/`; recall@20 `{{RESULT:A.recall_at_k.20}}` (95 % interval `{{RESULT:A.ci95}}`), hypothesis against B1 `{{RESULT:hypothesis_supported}}` |
| Phased 12-month pilot with roles, exit criteria and acceptance tests | FEASIBILITY §2 |
| Maintenance plan with frequencies and owners | FEASIBILITY §4 |
| Risks and mitigations | FEASIBILITY §5 |

### Affordability and Sustainability (15 %)

| Claim | Evidence |
|---|---|
| Zero licence cost for every hazard input (ECMWF CC-BY-4.0, H SAF free, Copernicus DEM free licence, OSM ODbL) | FEASIBILITY §3.2 with URLs |
| Infrastructure and SMS < €2,200 per year at published prices | FEASIBILITY §3.1, §3.5 |
| 5-year TCO ≈ €126k (estimate; staff 88–94 %), with sensitivity | FEASIBILITY §3.6 |
| No field hardware to install or maintain | TECHNICAL_DESIGN §6 |
| Compared with sensor networks (NYC FloodNet programme rate, Ankara underpass system) | FEASIBILITY §8 |

### Inclusiveness, Scalability and Societal Impact (20 %)

| Claim | Evidence |
|---|---|
| Vulnerability-weighted access (dialysis 5, care home 4, maternity 3, school 3, 65+ share) | `access/coverage.py`; TECHNICAL_DESIGN §2 |
| Equity of access loss across districts (Gini) | `access/equity.py` |
| Alerts in Turkish, English, Arabic and Persian; GSM-7 SMS for basic phones | `dissemination/i18n.py`, `sms.py` |
| Works without power or internet (printed decision book) | `dissemination/decision_book.py` |
| Transfer to other cities: OSM worldwide, ECMWF global, about 3–5 person-months per city (estimate) | FEASIBILITY §7 |
| Adds to existing systems (Waze for Cities, CAP) and does not replace them | TECHNICAL_DESIGN §5; FEASIBILITY §6 |

### Prototype Functionality and Demonstration (10 %)

| Claim | Evidence | Demo step |
|---|---|---|
| Working digital prototype, no installation | <https://eceiremsas.github.io/WFEO-ResiRoute/> | JURY_GUIDE minutes 1–5 |
| Full engine with 216 scenarios | `resiroute serve` | — |
| Approval → outputs → audit end to end | dashboard *Onay kuyruğu* → *Dağıtım* | video 3:12–3:49 |
| Validation visible in the UI | *Doğrulama* tab | video 3:49 |

## 2. Harsh-juror self-assessment

We scored ourselves as a sceptical senior engineer would. Scores are our own opinion, not a
prediction.

| Criterion | Our score (0–10) | Why not higher |
|---|---:|---|
| Innovation | 7 | Vehicle-class passability is a clear idea, but each component (SCS-CN, MCLP, CAP) is standard |
| Engineering design | 7 | Rigorous documentation; but the hydrology is illustrative until calibrated, and the demo network is synthetic |
| Feasibility | 5 | No partner agreement; city-scale latency not measured; measured skill not yet shown |
| Affordability | 7 | Low infrastructure cost at published prices; staff cost rests on our own salary assumption |
| Inclusiveness, scalability, impact | 6 | Good inclusion design; impact is not demonstrated on a real deployment |
| Prototype | 8 | Live, runs in the browser, real engine; Turkish UI is a barrier for an international jury |

### Weakest points and how we address them

1. **"Everything in the demo is synthetic."** True for the network, teams and rainfall replay.
   *Response:* the measured Istanbul test uses 30 measured gauges, the real OSM network and flood
   reports that are checked by hand against an archived source before the freeze, under a
   preregistration to be frozen before scoring (status of the scored run:
   `{{RESULT:labels.status}}`). We publish the result whatever it
   is (TECHNICAL_DESIGN §8.2). We claim skill only if the preregistered hypothesis (top 1 % of
   links, against B1) is supported; the frozen run's verdict: `{{RESULT:hypothesis_supported}}`.
2. **"Your hydrology may be no better than checking underpasses where it rained most."** This is
   the right question. *Response:* B1 is exactly that baseline, and the hypothesis is stated
   against it. On OSM defaults without İSKİ inventories the model may tie with B1. The pilot's
   calibration phase is designed to test whether inventories change this (FEASIBILITY §5, first
   risk).
3. **"The flooded-point list is small and biased toward newsworthy places."** *Response:* fixed
   inclusion and exclusion rules, archived sources, location precision ≤ 250 m, snapping by code,
   and a bootstrap interval that shows how wide the uncertainty is. Ground truth will improve in
   the pilot from AKOM's own incident log.
4. **"One manufacturer's manual is not a fleet threshold."** *Response:* the value is conservative
   and flagged. Phase 1 of the pilot collects the 112 fleet mix and wading depths. Thresholds are
   data in `core/vehicles.py`, not code.
5. **"No one has agreed to use it."** *Response:* the pilot is shadow-only, publishes nothing and
   asks partners only for data they already hold. The acceptance criteria (FEASIBILITY §2.3) let
   İBB stop at month 12 with little sunk cost.
6. **"City-scale performance is unproven."** *Response:* the pre-event/in-event split keeps the
   in-event work small, and routing moves to OSRM/pgRouting at city scale. P2 (< 60 s) is a pilot
   acceptance test, and we do not claim it now.
7. **"Greedy MCLP is not optimal."** *Response:* stated as a trade-off (TECHNICAL_DESIGN §4.4). An
   exact MILP check on city instances is planned. The sensitivity analysis shows how stable the
   recommendations are.
8. **"The dashboard is in Turkish."** *Response:* English captions in the video; English
   documentation; CAP output includes an English `info` block. An English UI toggle is a known gap.
9. **"Who maintains it after the students leave?"** *Response:* MIT licence, CI, full
   documentation, and İBB IT co-maintaining from pilot phase 2 (FEASIBILITY §5).
10. **"Credits wallet looks like scope creep."** *Response:* it is decoupled by design (the package
    does not import the engine, and a test checks this). It is excluded from the pilot and
    presented only as future work.
