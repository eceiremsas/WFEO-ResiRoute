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

The Zealous submission page (seen 2026-12-12) lists five judging criteria, without weights. The
same evidence answers them:

| Zealous criterion | Where the evidence is |
|---|---|
| **Application of Engineering Knowledge** | Hydrology (SCS Curve Number, storage routing), Monte Carlo depths (400 draws), vehicle limits from ARR and Cox et al., constrained maximal covering (TECHNICAL_DESIGN §2–4, Annex A); a preregistered test on the real October 2026 event, published unchanged (Annex D); a second-city run on Rize (FEASIBILITY §7) |
| **Originality** (incl. "level of experimentation") | Passability per vehicle class instead of one map for everyone; no road is ever called "safe"; a preregistered real-event experiment with a negative result, and a forecast-versus-hindcast experiment (test B) (TECHNICAL_DESIGN §2, §4) |
| **Use of digital tools and new technologies** | Open data (OpenStreetMap, ECMWF via Open-Meteo, EUMETSAT H SAF), Monte Carlo modelling, a routing graph per vehicle class, a FastAPI service and MapLibre dashboard, a serverless demo on GitHub Pages, CAP 1.2 and Waze CIFS outputs, CI; AI assistance declared (TECHNICAL_DESIGN §10, Annex B, Annex E) |
| **Contribution to the UN SDGs** (and ethics) | SDG 11 (11.2, 11.5, 11.b), SDG 3, SDG 9, SDG 13 and the four Sendai priorities (FEASIBILITY §11; JURY_BRIEF "UN Sustainable Development Goals and ethics"); human approval, no "safe" label, audit chain, synthetic labels (FEASIBILITY §6) |
| **Successful Collaboration** (communication, project management, financial analysis, further development) | Roles and way of working (JURY_BRIEF "How we worked"); communication: JURY_BRIEF and the video; project management: branching model, pull requests, CI, changelog, this checklist; financial analysis: costs, tiers and break-even (FEASIBILITY §3, §7.2, §10); further development: the shadow pilot (FEASIBILITY §2, §12) |

Challenge 4 deliverables: **Technical Design** → [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md);
**Feasibility Study** (technical feasibility, estimated costs, maintenance, practical
implementation) → [FEASIBILITY.md](FEASIBILITY.md); **Small Prototype** ("a simple physical or
digital model") → live dashboard and repository (TECHNICAL_DESIGN Annex E).

## 1. Evidence per criterion

### Innovation and Creativity (15 %)

| Claim | Evidence | Video |
|---|---|---|
| Passability is computed **per vehicle class** (8 classes), and coverage is measured on each team's own class graph; on the synthetic demo storm 15 of 296 links are open for a large SUV but likely closed for the 4x2 ambulance at the same 10 % threshold (27 with the stricter 5 % emergency threshold; most street links close through an assumed flowing-water rule) | `core/vehicles.py`, `engine/`, `access/coverage.py`; TECHNICAL_DESIGN §2, §4.1, Annex A.2–A.3 | 0:23–1:30 |
| Plans **the day before** from the forecast as well as during the storm. On the same synthetic storm, the day-ahead plan reaches 50.6 % coverage, the plan made during the storm 50.5 %, a flood-blind plan 38.9 % and random moves 35.6 % (from 33.1 % with no moves); the day-ahead plan's advantage is that teams move before the roads close. The synthetic forecast shares the event's spatial pattern; on the real night the ECMWF forecast saw a 2-year storm; under the v1.3 rules (post-hoc) the Istanbul plan finds no move worth a point, and the frozen run's +1.7 points came from repositioning unoptimised synthetic teams, which is why selection steps up and re-plans | `validation/` test B (`dashboard_storm`); `access/counterfactual.py`; TECHNICAL_DESIGN §4.1–4.2 | 2:18–2:36, 3:13–3:25 |
| Novelty is the integration, not any single model: prior research already couples flood models with emergency access (Yin 2016, Coles 2017, Green 2017, Arrighi 2019) and relocates ambulances (MEXCLP, DDSM); ResiRoute adds per-class probabilistic passability, approval by the competent body, outputs in existing channels and a preregistered real-event test | TECHNICAL_DESIGN Annex C.1–C.2 | — |
| Probability with a "never safe" rule instead of a binary flood map | `core/status.classify_status`; TECHNICAL_DESIGN Annex A.2 | 1:14 |
| Satellite rainfall *selects* a pre-computed scenario instead of driving a model | `flood/selection.py`; TECHNICAL_DESIGN Annex A.1 | 1:36 |
| One engine for several hazards through one plug-in interface | `hazards/`; synthetic test E | — |
| Preregistered, falsifiable validation with a strong no-model baseline (B1), whose negative result is published unchanged | PREREGISTRATION.md; TECHNICAL_DESIGN §4.2, Annex D; VALIDATION.md | 3:13–3:54 |
| Resilience framed by the Challenge 4 "4R" properties (robustness, redundancy, resourcefulness, rapidity), each with its limit | TECHNICAL_DESIGN §2.2 | — |

### Engineering Design and Technical Quality (20 %)

| Claim | Evidence |
|---|---|
| Every equation and parameter is documented with the module that implements it | [METHODOLOGY.md](../METHODOLOGY.md) |
| Design decisions and their costs are stated explicitly | TECHNICAL_DESIGN Annex C |
| Safety properties are enforced in code: `require_approved`, HTTP 409, named operator, no self-approval | `decision/workflow.py`, docs/API.md; TECHNICAL_DESIGN §3 |
| Tamper-evident audit chain, verified in Python and JavaScript | `decision/audit.py`; Node parity test (ARCHITECTURE §5) |
| Open standards for outputs | CAP 1.2 (`dissemination/cap.py`), Waze CIFS, GeoJSON |
| Software quality | Automated test suite, ruff, CI on Python 3.11–3.13 (README badge) |

### Technical Feasibility and Practical Implementation (20 %)

| Claim | Evidence |
|---|---|
| Runs on a laptop and offline; core needs only NumPy, NetworkX, pydantic, FastAPI, uvicorn and ReportLab | `pyproject.toml` |
| OSM import for real cities; the Istanbul network (51,865 links; a box that leaves out Silivri and most of Çatalca and Şile) ships with the package | `network/osm.py`; TECHNICAL_DESIGN Annex D |
| The vehicle-class, coverage and approval layers work on top of any flood ranking, and the cheapest tier pairs the engineer's rule with the printed decision book (FEASIBILITY §7.2). Our own ranking was tested on the real event with measured gauges and a frozen protocol, and the result is published unchanged | `validation/measured.py`, `data/istanbul/`: the model found 1 of 6 flooded places among the 519 roads it flagged first, the engineer's rule 2, a random guess about 1.3; one point apart on six, a gap the test cannot separate from chance (paired 95 % interval −50 to 0 points); **not supported against either reference** (statistics in TECHNICAL_DESIGN Annex D.2). A post-hoc rerun with the v1.3 code, not preregistered, gives the same verdict (`docs/validation/istanbul-oct2026-posthoc.md`); the frozen run stays the result of record |
| Each output approved by its competent authority in Türkiye (İl Sağlık SKKM for ambulances, İBB İtfaiye for fire crews, the police with İBB Ulaşım for closures, KGM on its roads, Valilik/AFAD for the public alert), grounded in TAMP, Presidential Decrees No. 4 and 201 and Law 5216; AKOM coordinates and approves nothing. The dashboard shows the authority on each queue group, blocks a role that is not competent (the API refuses it with HTTP 403; roles are self-asserted until a pilot adds sign-on), records the approver's role, and approves a public alert only after a preview of every channel and a typed CONFIRM; public outputs name the role and decision ID, never a person | FEASIBILITY §2.1, §6; `decision/roles.py`; `web/app.js` |
| Phased pilot: 12 months after a 3–9-month agreement phase, exit criteria, acceptance tests with pass thresholds and a go/no-go matrix. The flood-ranking gate P3 is scored on AKOM's incident log and İSKİ SCADA alarms, preregistered per event: at least 30 points and a model gain of at least 10 points over B1 with a paired 95 % interval above zero; too few points by month +12 means undecided and a second rain season, with the decision at month +24 | FEASIBILITY §2.2–2.3 |
| Named payer and procurement route: GovTech İstanbul for phases 0–3 (4.55 M TRY) and an İBB service contract under Law 4734 Art. 21(f) for the shadow phase (1.29 M TRY); a technopark company as contractor; the bridge finance for GovTech's pay-after-acceptance is not yet secured; TÜBİTAK 1001 only as the university's own separate research, with no cost claimed twice | FEASIBILITY §2.5 |
| Built against the documented reasons flood tools go unused (Morss et al. 2005; Leskens et al. 2014); each building block has a public-agency precedent: proactive ambulance relocation adopted after a 12-week dispatch-centre pilot (van Buuren et al. 2018), silent/shadow trials (Kwong et al. 2022), a city closure desk (Austin ATXfloods), ARR vehicle criteria judged the most conservative in a review (Martínez-Gomariz et al. 2018), ISO 22320 principles. Technology readiness self-assessed at TRL 4, with a stated path to TRL 6 in the pilot. Precedent, not proof | FEASIBILITY §1.2–1.4 |
| Maintenance plan with frequencies and owners; paid two-person on-call rota during weather warnings | FEASIBILITY §3.5, §4 |
| Risks and mitigations | FEASIBILITY §5 |

### Affordability and Sustainability (15 %)

| Claim | Evidence |
|---|---|
| Zero licence cost for every hazard input (ECMWF CC-BY-4.0, H SAF free, Copernicus DEM free licence, OSM ODbL) | FEASIBILITY §3.2 with URLs |
| All-in running cost €55,209 a year (3.06 M TRY incl. 20 % KDV, overhead, contingency, domestic hosting, on-call, security testing); pilot year €126,235, go-live year €97,310 (estimates) | FEASIBILITY §3 |
| Practical for areas with limited resources: costed tiers from a printed decision book with the B1 list and our closures by vehicle class (Tier 0, about 3 person-months to set up) to the full system (4–7 person-months); for Accra at local wages, Tier 0 costs about €1,400 a year (€25 per 100,000 residents) | FEASIBILITY §7.2 |
| 5-year TCO €389,171 (estimate; staff about three quarters), range €332k–524k | FEASIBILITY §3.6 |
| Economic CBA against the free B1 rule: ResiRoute pays for itself within five years only if it keeps about 10.4 vehicles a year (range 8.8–27.7; 5.7 at steady state) out of flood water on links B1 does not watch: emergency vehicles from go-live, civilian cars only after the ranking passes P3; nothing is credited to the flood ranking (estimate) | FEASIBILITY §10 |
| No field hardware to install or maintain | TECHNICAL_DESIGN Annex C |
| Compared with sensor networks (NYC FloodNet programme rate, planned Ankara underpass system, İSKİ's existing SCADA at 62 underpasses) | FEASIBILITY §8 |

### Inclusiveness, Scalability and Societal Impact (20 %)

| Claim | Evidence | Video |
|---|---|---|
| **Stakes (measured, reported):** on one night, 2 deaths (both on foot; 6 in Istanbul by 19 October as the missing were found), 47 people trapped and 2,518 calls in 14 hours; about €31 M of insured Istanbul claims reserved, almost none paid by 19 October | Al Jazeera and Gazete Oksijen, 15 Oct 2026; AA via Foreks and Euronews; Gazete Oksijen / AA, 19 Oct 2026; Gazete Oksijen, 19 Oct 2026 (toll); TECHNICAL_DESIGN §1; ERRATA E14 | 0:00–0:23 |
| **Who is protected first:** dialysis patients, care-home residents including people with disabilities in group homes, women in labour, older people, pedestrians | Vulnerability-weighted access (`access/coverage.py`, `network/model.py`); TECHNICAL_DESIGN §5 | 1:53–2:36 |
| **Why these weights:** coverage counts people; each facility weighs its occupants times their expected ambulance use relative to an adult of working age (care-home residents 6.4 and people aged 65–84 2.3, from Tokuda et al. 2010; dialysis 3 and maternity 2 are assumptions), and most occupant counts are assumptions. The weights are a proposal to be set with 112 and the health directorate, with a built-in sensitivity test (seeded random weights × 0.5–1.5). On the demo, residents hold about 98 % of the weight, so the facility weights change the plan little there; the disability group-home multiplier (2.31) has no direct source and is probably too low | `network/model.py` (`PERSON_WEIGHTS`); TECHNICAL_DESIGN §5.1, Annex A.4 | 1:59 |
| **Disability, gender and care:** group homes for people with disabilities are their own facility kind (`disability_home`); home-oxygen and ventilator users named as a pilot data request; pilot debrief records operator and crew gender; incident data requested by sex, age and disability | TECHNICAL_DESIGN §5.2; KPI P5 (§4.3) | — |
| **Languages, stated precisely:** the draft public alert (CAP) carries Turkish, English, Arabic and Persian; crew SMS and decision book are Turkish; Arabic and Persian need native-speaker review; Kurdish is roadmap only. Arabic because Istanbul hosts 405,016 Syrians under temporary protection (Diken, citing AA). The public SMS gives the time (TRT), a 6-hour validity, the named roads and the advice not to enter water by car or on foot (after the US NWS "Turn Around Don't Drown"); it gives no metro advice | `dissemination/i18n.py`, `sms.py`; TECHNICAL_DESIGN §5.2 | — |
| **Pedestrians, informal and temporary housing:** pedestrian class linked to the two deaths on the night; deprivation index and temporary-housing sites are pilot additions (not built) | `core/vehicles.py`; TECHNICAL_DESIGN §5.2 | — |
| **Basic phones and outages:** GSM-7 SMS in one 160-character message; printed decision book without power or internet | `dissemination/sms.py`, `decision_book.py` | 3:07 |
| **Accountability to the public:** the negative real-event result was published unchanged, so the city sees failures before it relies on the tool | TECHNICAL_DESIGN §4.2, Annex D | 3:13–3:54 |
| **Scalability:** OSM worldwide, ECMWF global; vehicle classes are data, so a city adds motorcycle ambulances or minibuses; degraded mode on forecasts and gauges outside the Meteosat disk; OSM underpass gaps cause under-warning and need a mapping sprint. Set-up about 3 person-months for the decision book alone (Tier 0) and 4–7 for the full engine, plus the running cost of the chosen tier: **an estimate**. The unchanged engine ran on a second city (Rize: 4,004 OSM links, a design storm, eight vehicle classes, 287 s, 285 s of it the download; a smoke test, not a flood map; `docs/validation/second-city-rize.md`); the person-month figures are untested. Rize and Hatay (container cities, Arabic-speaking residents) are the next groups (TECHNICAL_DESIGN §5.4) | TECHNICAL_DESIGN §6; FEASIBILITY §7, §7.1 | 3:54–4:04 |
| Equity of access loss across districts (Gini 0.41 on the four-district demo; the district labelled Beykoz loses 80 percentage points of access, cut off by torrent roads) | `access/equity.py`; TECHNICAL_DESIGN Annex A.3 | 2:31 |
| Adds to existing systems (Waze for Cities, CAP) and does not replace them | TECHNICAL_DESIGN §3, Annex B.2; FEASIBILITY §6, §9 | — |

### Prototype Functionality and Demonstration (10 %)

| Claim | Evidence | Demo step |
|---|---|---|
| Working digital prototype, no installation, English interface | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> | JURY_GUIDE, six-minute tour |
| Full engine with 288 scenarios (96 per rainfall pattern) | `resiroute serve` | — |
| Approval → outputs → audit end to end | dashboard *Approval queue* → *Outputs* | video 2:36–3:13 |
| Validation visible in the UI | *Validation* tab (synthetic) and *Measured: Istanbul* tab | video 3:13 |

## 2. Weakest points and how we address them

The questions a sceptical engineer on the jury is likely to ask, and where we answer them.

1. **"Everything in the demo is synthetic."** True for the network, teams and rainfall replay.
   *Response:* the measured Istanbul test uses 30 measured gauges, the real OSM network and six
   reported flooded points (3 underpasses, 3 streets), each checked against an archived source,
   under a preregistration frozen before scoring (commit 94a59df). Its result is negative and
   published unchanged (TECHNICAL_DESIGN §4.2, Annex D): the ranking beats neither chance (B0) nor the
   underpass-and-rain rule (B1) in the top 1 % of links. With six points, one hit moves recall by
   about 17 percentage points, so this is a small-sample pilot, not a skill score in either
   direction.
2. **"Your hydrology is no better than checking underpasses where it rained most."** On this event,
   that is what the data say. *Response:* B1 is exactly that baseline, we stated before freezing
   that the model would likely tie with it (PREREGISTRATION §3b), and B1 found one point more.
   With class-default depth, drainage and pump attributes, the model cannot separate one underpass
   from another. Pilot phase 1 asks İSKİ for the underpass inventory; if B1 still wins on the
   pilot's scored events, ResiRoute uses B1 ranking for underpasses and keeps the vehicle-class,
   coverage and approval layers, which do not depend on it (FEASIBILITY §5, first risk). A
   post-hoc rerun with the v1.3 code (not preregistered) does not change this. It is now too wet,
   mostly at sags: the v1.3 sag default fills a sag to car depth with 4.5 mm of excess runoff, and
   those defaults were chosen after the frozen outcome was known.
3. **"The flooded-point list is small and biased toward newsworthy places."** *Response:* fixed
   inclusion and exclusion rules, archived sources, location precision ≤ 250 m, snapping by code,
   and a bootstrap interval that shows how wide the uncertainty is. In the pilot, ground truth
   comes from AKOM's own incident log and İSKİ's SCADA alarms, preregistered per event.
4. **"One manufacturer's manual is not a fleet threshold, and your own source rates a Sprinter
   4x2 at 0.50 m."** *Response:* agreed. 0.20 m (Ford Transit owner's manual) is the conservative
   value for an unknown fleet; the 4x2 limit is a fleet parameter in `core/vehicles.py`, set per
   city. With a 0.50 m van, still water alone would not separate the ambulance from an SUV. The
   flowing-water rule behind most of the street links in the vehicle-class gap is our assumption
   (the manual only says to take extra care in flowing water), so we headline the 15 links at one
   threshold, not 27. Phase 1 collects the 112 fleet mix and wading guidance.
5. **"No one has agreed to use it."** *Response:* true for a pilot: no Istanbul body has been contacted yet. Before submission the RTEÜ rector and Computer Engineering department, senior staff of AFAD Rize and the Rize health directorate, and the mayor of Altınözü (Hatay) gave positive verbal feedback and said they would support the project; it is verbal, not institutional (FEASIBILITY §2.4). The
   pilot is shadow-only, publishes nothing and asks partners for data they already hold. Each output
   goes to the body competent to approve it (FEASIBILITY §2.1), and the go/no-go matrix (§2.3) lets
   İBB stop at the gate. Phases 0–3 would be paid by GovTech İstanbul and the shadow phase by an
   İBB service contract; the bridge finance is not yet secured (§2.5).
6. **"City-scale performance is unproven."** *Response:* the pre-event/in-event split keeps the
   in-event work small, and routing moves to OSRM/pgRouting at city scale. One Monte Carlo flood
   run on the 51,865-link Istanbul network takes 16–19 s (400 draws, hardware-dependent). P2
   (< 60 s for the whole in-event chain) is a pilot acceptance test, and we do not claim it now.
7. **"Greedy MCLP is not optimal."** *Response:* agreed, and measured: on the 25-year replay the
   greedy plan made with hindsight (67.6 %) is 4.1 points below another feasible plan (71.7 %), so
   the greedy gap is at least 4.1 points (TECHNICAL_DESIGN Annex A.4). Full enumeration of 3-move
   plans on the demo and a MILP at city scale are the next steps. Stability: identical plans in 2
   of the 7 runs that can change the plan; the 16 facility-kind runs are identical by construction.
8. **"Is the dashboard usable in English?"** *Response:* yes. `#lang=en` in the URL or the TR / EN
   switch in the top bar shows the whole interface in English; the video is recorded in English;
   CAP output includes an English `info` block.
9. **"Who maintains it after the students leave?"** *Response:* MIT licence, CI, full
   documentation, a named İBB Bilgi İşlem counterpart from month 3, a costed knowledge transfer
   and a paid two-person on-call rota (FEASIBILITY §3.5, §5), and an exit plan if İBB declines.
10. **"Credits wallet looks like scope creep."** *Response:* it is decoupled by design (the package
    does not import the engine, and a test checks this). It is excluded from the pilot and
    presented only as future work.
11. **"Your day-ahead story did not happen on the real night."** *Response:* correct, and we say
    it first. The synthetic forecast shares the event's spatial pattern; the real ECMWF forecast
    saw a 2-year storm; under the v1.3 rules (post-hoc) the Istanbul plan finds no move worth a
    point, and the frozen run's +1.7 points came from repositioning unoptimised synthetic teams.
    ResiRoute therefore steps up one
    storm level when observations disagree, re-plans as the gauges report, and the printed book
    holds the worse scenarios (TECHNICAL_DESIGN §4.2). Live selection still matches 3-hour totals
    only, so short bursts are under-selected (§8).
