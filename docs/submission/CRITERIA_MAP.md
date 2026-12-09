# Criteria map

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
| Passability is computed **per vehicle class** (8 classes), and coverage is measured on each team's own class graph | `core/vehicles.py`, `engine/`, `access/coverage.py`; TECHNICAL_DESIGN §4.2–4.3 | 0:17–1:45 |
| Probability with a "never safe" rule instead of a binary flood map | `core/status.classify_status`; TECHNICAL_DESIGN §4.2 | 1:20 |
| Satellite rainfall *selects* a pre-computed scenario instead of driving a model | `flood/selection.py`; TECHNICAL_DESIGN §4.1 | 2:19 |
| One engine for several hazards through one plug-in interface | `hazards/`; synthetic test E | — |
| Preregistered, falsifiable validation with a strong no-model baseline (B1), whose negative result is published unchanged | PREREGISTRATION.md; TECHNICAL_DESIGN §8.2; VALIDATION.md | 3:39–4:15 |
| Resilience framed by the Challenge 4 "4R" properties (robustness, redundancy, resourcefulness, rapidity), each with its limit | TECHNICAL_DESIGN §1.2 | — |

### Engineering Design and Technical Quality (20 %)

| Claim | Evidence |
|---|---|
| Every equation and parameter is documented with the module that implements it | [METHODOLOGY.md](../METHODOLOGY.md) |
| Design decisions and their costs are stated explicitly | TECHNICAL_DESIGN §6 |
| Safety properties are enforced in code: `require_approved`, HTTP 409, named operator, no self-approval | `decision/workflow.py`, docs/API.md; TECHNICAL_DESIGN §7 |
| Tamper-evident audit chain, verified in Python and JavaScript | `decision/audit.py`; Node parity test (ARCHITECTURE §5) |
| Open standards for outputs | CAP 1.2 (`dissemination/cap.py`), Waze CIFS, GeoJSON |
| Software quality | Automated test suite, ruff, CI on Python 3.11–3.13 (README badge) |

### Technical Feasibility and Practical Implementation (20 %)

| Claim | Evidence |
|---|---|
| Runs on a laptop and offline; core needs only NumPy, NetworkX, pydantic, FastAPI, uvicorn and ReportLab | `pyproject.toml` |
| OSM import for real cities; the citywide Istanbul network (51,865 links) ships with the package | `network/osm.py`; TECHNICAL_DESIGN §8.2 |
| Real-event measurement with measured gauges and a frozen protocol; the result is negative and published | `validation/measured.py`, `data/istanbul/`; primary endpoint, model against a random ranking (B0) in the top 1 % of links: not supported (p = 0.763); secondary endpoint, against B1: not supported (model 17 %, B1 33 %); descriptive recall@20 17 % (95 % interval 0–50 %; the one hit at rank 9 of 51,865, B1 0 %) |
| Each output approved by its competent authority in Türkiye (health command-control, İBB İtfaiye, İBB Ulaşım with the police, KGM, AFAD/Valilik), grounded in TAMP, Presidential Decrees No. 4 and 201 and Law 5216; AKOM coordinates | FEASIBILITY §2.1 |
| Phased pilot with a realistic 3–9-month phase 0, exit criteria, acceptance tests with pass thresholds and a go/no-go matrix | FEASIBILITY §2.2–2.3 |
| Named payer and procurement route: GovTech İstanbul (İSTKA) or TÜBİTAK 1001 for year 1, a technopark company as contractor, İBB under Law 4734 Art. 21(f) from year 2 | FEASIBILITY §2.5 |
| Maintenance plan with frequencies and owners; paid two-person on-call rota during weather warnings | FEASIBILITY §3.5, §4 |
| Risks and mitigations | FEASIBILITY §5 |

### Affordability and Sustainability (15 %)

| Claim | Evidence |
|---|---|
| Zero licence cost for every hazard input (ECMWF CC-BY-4.0, H SAF free, Copernicus DEM free licence, OSM ODbL) | FEASIBILITY §3.2 with URLs |
| All-in running cost about €55,200 a year (3.06 M TRY incl. 20 % KDV, overhead, contingency, domestic hosting, on-call, security testing); pilot year about €126,200, go-live year about €97,300 (estimate) | FEASIBILITY §3 |
| Practical for areas with limited resources: costed tiers from a printed decision book with the B1 list (Tier 0) to the full system; for Accra at local wages, Tier 0 costs about €1,400 a year (€25 per 100,000 residents) | FEASIBILITY §7.2 |
| 5-year TCO ≈ €389,200 (estimate; staff about three quarters), range €332k–524k | FEASIBILITY §3.6 |
| Economic CBA against the free B1 rule: ResiRoute pays for itself within five years only if its vehicle-class closures keep about 10 vehicles a year out of flood water that B1 would not have stopped (range 9–28; about 6 at steady state); nothing is credited to the flood ranking (estimate) | FEASIBILITY §10 |
| No field hardware to install or maintain | TECHNICAL_DESIGN §6 |
| Compared with sensor networks (NYC FloodNet programme rate, planned Ankara underpass system, İSKİ's existing SCADA at 62 underpasses) | FEASIBILITY §8 |

### Inclusiveness, Scalability and Societal Impact (20 %)

| Claim | Evidence |
|---|---|
| Vulnerability-weighted access (dialysis 5, care home 4, maternity 3, school 3, 65+ share) | `access/coverage.py`; TECHNICAL_DESIGN §2 |
| Equity of access loss across districts (Gini) | `access/equity.py` |
| Alerts in Turkish, English, Arabic and Persian; GSM-7 SMS for basic phones | `dissemination/i18n.py`, `sms.py` |
| Works without power or internet (printed decision book) | `dissemination/decision_book.py` |
| Transfer to other cities: OSM worldwide, ECMWF global, about 3–5 person-months per city (estimate) | FEASIBILITY §7 |
| Adds to existing systems (Waze for Cities, CAP) and does not replace them | TECHNICAL_DESIGN §5; FEASIBILITY §6, §9 |

### Prototype Functionality and Demonstration (10 %)

| Claim | Evidence | Demo step |
|---|---|---|
| Working digital prototype, no installation, English interface | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> | JURY_GUIDE, six-minute tour |
| Full engine with 216 scenarios | `resiroute serve` | — |
| Approval → outputs → audit end to end | dashboard *Approval queue* → *Outputs* | video 3:02–3:39 |
| Validation visible in the UI | *Validation* tab (synthetic) and *Measured: Istanbul* tab | video 3:39 |

## 2. Weakest points and how we address them

The questions a sceptical engineer on the jury is likely to ask, and where we answer them.

1. **"Everything in the demo is synthetic."** True for the network, teams and rainfall replay.
   *Response:* the measured Istanbul test uses 30 measured gauges, the real OSM network and six
   reported flooded points (3 underpasses, 3 streets), each checked against an archived source,
   under a preregistration frozen before scoring (commit 94a59df). Its result is negative and
   published unchanged (TECHNICAL_DESIGN §8.2): the ranking beats neither chance (B0) nor the
   underpass-and-rain rule (B1) in the top 1 % of links. With six points, one hit moves recall by
   about 17 percentage points, so this is a small-sample pilot, not a skill score in either
   direction.
2. **"Your hydrology is no better than checking underpasses where it rained most."** On this event,
   that is what the data say. *Response:* B1 is exactly that baseline, we stated before freezing
   that the model would likely tie with it (PREREGISTRATION §3b), and B1 found one point more.
   With class-default depth, drainage and pump attributes, the model cannot separate one underpass
   from another. Pilot phase 1 asks İSKİ for the underpass inventory; if B1 still wins on the
   pilot's scored events, ResiRoute uses B1 ranking for underpasses and keeps the vehicle-class,
   coverage and approval layers, which do not depend on it (FEASIBILITY §5, first risk).
3. **"The flooded-point list is small and biased toward newsworthy places."** *Response:* fixed
   inclusion and exclusion rules, archived sources, location precision ≤ 250 m, snapping by code,
   and a bootstrap interval that shows how wide the uncertainty is. Ground truth will improve in
   the pilot from AKOM's own incident log.
4. **"One manufacturer's manual is not a fleet threshold."** *Response:* the value is conservative
   and flagged. Phase 1 of the pilot collects the 112 fleet mix and wading depths. Thresholds are
   data in `core/vehicles.py`, not code.
5. **"No one has agreed to use it."** *Response:* the pilot is shadow-only, publishes nothing and
   asks partners only for data they already hold. Each output goes to the body competent to approve
   it (FEASIBILITY §2.1), and the go/no-go matrix (§2.3) lets İBB stop at the gate; the pilot year
   can be grant-funded (§2.5), so İBB's sunk cost is staff time and data.
6. **"City-scale performance is unproven."** *Response:* the pre-event/in-event split keeps the
   in-event work small, and routing moves to OSRM/pgRouting at city scale. P2 (< 60 s) is a pilot
   acceptance test, and we do not claim it now.
7. **"Greedy MCLP is not optimal."** *Response:* stated as a trade-off (TECHNICAL_DESIGN §4.4). An
   exact MILP check on city instances is planned. The sensitivity analysis shows how stable the
   recommendations are.
8. **"Is the dashboard usable in English?"** *Response:* yes. `#lang=en` in the URL or the TR / EN
   switch in the top bar shows the whole interface in English; the video is recorded in English;
   CAP output includes an English `info` block.
9. **"Who maintains it after the students leave?"** *Response:* MIT licence, CI, full
   documentation, a named İBB Bilgi İşlem counterpart from month 3, a costed knowledge transfer
   and a paid two-person on-call rota (FEASIBILITY §3.5, §5), and an exit plan if İBB declines.
10. **"Credits wallet looks like scope creep."** *Response:* it is decoupled by design (the package
    does not import the engine, and a test checks this). It is excluded from the pilot and
    presented only as future work.
