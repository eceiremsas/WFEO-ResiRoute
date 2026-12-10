# Methodology

This document lists every equation and parameter implemented, with the module that implements it.
The submission's own description is the Technical Design
([docs/submission/TECHNICAL_DESIGN.md](submission/TECHNICAL_DESIGN.md), Annex A). Section numbers
in brackets refer to the team's earlier technical proposal (Turkish PDF in `docs/proposal/`), which
is kept for history and is not part of the submission.

## 1. Design rainfall (4.1) — `flood/rainfall.py`, `flood/scenarios.py`

IDF relation: `i(T, t) = a · T^b / (t + c)^d` [mm/h], with coefficients `a = 650, b = 0.18,
c = 12, d = 0.75` that are **illustrative, not fitted**. Sources checked (December 2026): Şen &
Aksu (2021), Teknik Dergi 32(1), gives Istanbul IDF curves only as figures and percentage changes;
Karakaş & Şen (2019), Su Kaynakları 4(2), gives intensities by return period without a duration;
no İSKİ design standard was found. Operational use needs a Gumbel/GEV fit to the MGM
standard-duration annual maxima (`IDFCurve(calibrated=True, source=...)`). Under the illustrative
curve the 100-year 3-hour depth is about 87 mm, below the 102 mm the preregistered peak rule gives
Beykoz on 14 October 2026; the library therefore extends to 500 years, and selection reports when
an observation exceeds the top of the library.

Return periods 2, 5, 10, 25, 50, 100, 250 and 500 years; durations 30, 60 and 180 min; 5-minute
alternating-block hyetograph. Scenario axes: rainfall × spatial pattern (district multipliers) ×
drainage (pumps working / failed) × soil moisture (dry AMC I / wet AMC III): 8 × 3 × 2 × 2 =
**96 scenarios per pattern**. The demonstration uses 3 hand-set patterns (288 scenarios); the
Istanbul network uses the uniform pattern only (96).

## 2. Runoff, storage routing and street flow (4.2) — `flood/hydrology.py`, `flood/montecarlo.py`

* SCS Curve Number: `S = 25400 / CN − 254`, `Q = (P − 0.2S)² / (P + 0.8S)` if `P > 0.2S`.
* Antecedent moisture: `CN_I = 4.2 CN / (10 − 0.058 CN)`, `CN_III = 23 CN / (10 + 0.13 CN)`.
* **5-minute storage routing.** For each step `k` of the hyetograph (an observed total is spread
  with the same profile shape): cumulative rain `P_k`, step runoff `Q(P_k) − Q(P_{k−1})`, inflow
  `Q_in,k = (Q(P_k) − Q(P_{k−1})) · A_catchment / Δt`, `Δt` = 300 s. Underpasses and sags store
  water against their drain or pump capacity `D` (level pool):
  `S_k = max(0, S_{k−1} + (Q_in,k − D) Δt)`, `h = g(max_k S_k)` with `V(h) = A h + s h² / 2`.
  This replaces the v1.2 whole-storm balance `V = Q · A − D · t` with a constant peak-to-mean
  factor, which subtracted the drainage over the full duration from the full runoff.
* **Torrent links** (steep, next to waterways) convey the peak 5-minute excess
  `q = max_k Q_in,k − D` as sheet flow: `h = (q n / (W √S))^(3/5)`, `v = q / (W h)`, Manning
  `n = 0.02`, street width `W = 7 m`.
* **Street links** do not pond. The same peak bypass flow is shared by two kerbs and carried as
  triangular gutter flow, `Q = (K_u / (n S_x)) S_L^0.5 d^(8/3)` with `K_u = 0.377` (SI), `n = 0.016`
  and cross slope `S_x = 0.02` (ODOT Hydraulics Manual 2014, Appendix D). Vehicles are exposed to
  the depth at the nearside wheel track, `d = max(0, d_kerb − S_x × 0.75 m)` (0.75 m from the kerb:
  assumption). Street water is not routed from one link to the next.
* **Corrected class defaults** (`flood/defaults.py`). Links that carry the flat sag or street
  defaults of the frozen Istanbul shards are corrected at model input (ERRATA E11): inlet
  capacity `D = C · i(T_d, 10 min) · A_catchment` with `C = 0.9`, `T_d` = 2 years on grade and
  10 years at sags (assumptions; the ODOT manual uses 10 and 25–50 years, İSKİ's standard was not
  found); sag storage on the carriageway of the dip, `A = 120 m²`, `s = 800 m²/m` (width 12 m,
  flat bottom 10 m, approach grade 0.03). Any link whose attributes differ from the frozen
  defaults is left unchanged; the network files and their fingerprint are not modified.
* DEM correction switch: without it, an inventoried underpass spreads over four 30 m DEM cells and
  a link upstream of a bridge receives three times its catchment (spurious dam).
* Pumps: every one of the 874 Istanbul underpasses is treated as pumped at 0.15 m³/s (class
  default); under pump failure the drainage of pumped links is 0.

## 3. Uncertainty and status (4.3) — `flood/montecarlo.py`, `core/status.py`

Default N = 400 draws. Sampled quantities (`UNCERTAINTIES`, each with its basis):

| Quantity | Distribution | Basis |
|---|---|---|
| Rainfall, city-wide | lognormal, median 1, σ_ln 0.15, one draw per sample | assumption: scenario / zone rainfall error, the order of the 15 % selection criterion |
| Rainfall, per link | lognormal, median 1, σ_ln 0.15 | assumption: gauge-to-link representativeness |
| Curve number | × U(0.92, 1.08), then AMC adjustment | assumption (unchanged from v1.2.0) |
| Catchment area | lognormal, median 1, σ_ln 0.30 | assumption: class-default catchments |
| Pond plan area | × U(0.8, 1.2) | assumption |
| Side slope | × U(0.5, 1.5) | assumption: sump geometry not surveyed |
| Drainage, city-wide (common mode) | × U(0.6, 1.1), one draw per sample | assumption: leaf litter, surcharged trunk sewers, pump power |
| Drainage, per link | × U(0.8, 1.2) | assumption |
| Inlet blockage | Bernoulli p = 0.2 per link, capacity × 0.5 when blocked | factor 0.5: ODOT 2014, Appendix D, Table A (50 % clogging for sag inlets); p = 0.2: assumption |

`P(exceed | scenario) = (1/N) Σ 1[state_k exceeds vehicle envelope]`: conditional on the scenario,
not a calibrated frequency.

| Status | Condition |
|---|---|
| Closed | `P ≥ 0.80` |
| Likely closed | `p_t ≤ P < 0.80`, or data missing or stale |
| No known obstruction | `P < p_t` and data current |

`p_t` = 0.10 for civilian classes and 0.05 for emergency classes (assumptions). Because `P` is a
sample frequency, `P < 0.10` implies that the P90 depth does not exceed the vehicle limit: a link
whose P90 depth exceeds the limit is never "no known obstruction".

Run time: one Monte Carlo run on the Istanbul network (51,865 links, N = 400, 36 steps) takes
16–19 s on a laptop (v1.2 lumped model: about 6.5 s).

## 4. Live selection (4.4) — `flood/selection.py`

Modes: preparedness (ECMWF ensemble probability ≥ 20 % or MeteoUyarı yellow+), watch (lightning
density ≥ 2× baseline), apply (observed H60B/H90 field), recovery (GFM/OPERA imagery). The nearest
scenario minimises RMSE of district depths; one return period higher is selected when the
observation is flagged uncertain, relative error exceeds 15 % or any district is under-predicted
by more than 15 %. If an observation exceeds the top of the library the selection is flagged
`capped` and must not be read as conservative.

**Duration.** By default the service matches 3-hour district totals (`duration_min = 180`, which
the result reports). On 3-hour totals alone short bursts are under-selected: with the illustrative
IDF, 43 mm in 30 minutes is close to the 100-year 30-minute depth (45.1 mm) but matches T002-D180
(42.8 mm). `select_scenario_by_duration` matches the 30-, 60- and 180-minute maxima separately
(RMSE over district depths for each) and keeps the most severe selection; ties go to the smaller
relative error, then the shorter duration. That burst then selects a 30-minute scenario.
**Limit:** the demo feeds 3-hour totals only, so the dashboard still shows the 3-hour match.

## 5. Vehicle classes (5) — `core/vehicles.py`, `core/speed.py`, `engine/routing.py`

Two kinds of limit, with different failure modes: **wading** (manufacturer; stall or water
ingress) and **stability** (ARR Project 10, Shand et al. 2011, as tabulated in WRL TR 2017/07,
Table 2-1; float in still water, slide in flowing water). ARR envelope: `d ≤ d_still`,
`d · v ≤ DV`, `v ≤ 3.0 m/s`. The ARR "limiting high-velocity flow depth" (0.10 / 0.15 / 0.20 m) is
where `d · v = DV` meets `v = 3.0 m/s`; it is not applied as a separate rule.

| Class | Wading (stall) | Stability, still water (float) | Flowing water (slide) | Source |
|---|---|---|---|---|
| Passenger car | — | 0.30 m | DV 0.30 m²/s, v 3.0 m/s | ARR Project 10 |
| Large passenger car | — | 0.40 m | DV 0.45 m²/s, v 3.0 m/s | ARR Project 10 |
| Large SUV | — | 0.50 m | DV 0.60 m²/s, v 3.0 m/s | ARR Project 10 |
| 4x2 ambulance (`ambulance_2x4`) | 0.20 m, ≤ 10 km/h (fleet parameter) | 0.40 m (*) | flow > 0.10 m closes (*); DV 0.45, v 3.0 (*) | Ford Transit owner's manual, emergency wading ("take extra care when driving through flowing water" gives no depth, so the 0.10 m rule is ours); ARR large car (*). The same Mercedes source as the 4x4 gives 0.50 m for a Sprinter 4x2 |
| 4x4 ambulance (`ambulance_4x4`) | 0.61 m | — | flow > 0.20 m closes (*); DV 0.60, v 3.0 (*) | Mercedes-Benz Sprinter 4x4 press release, 2013 model, secondary copy |
| Fire / high-water | 0.76 m (*) | — | DV 0.60, v 3.0 (*) | assumption; Atego "up to 800 mm" option as context |
| Bus | — | 0.30 m (*) | DV 0.30, v 3.0 (*) | car envelope; line-based (GTFS) |
| Pedestrian | — | 0.50 m (*) | DV 0.22 m²/s | Cox et al. 2010 (child end of 0.22–0.4) |

(*) interpretation or conservative assumption, flagged `assumption=True` in code. The governing
still-water depth is the lower of wading and stability. **Flow-hazard floor:** flowing water
shallower than 0.10 m does not trigger a flowing-water *depth* rule; the `d · v` and velocity
limits apply at every depth (the same 0.10 m the measured validation preregistered).

Speed below threshold (Pregnolato et al. 2017): `v(w) = 0.0009 w² − 0.5529 w + 86.9448` (w in mm),
on the median sampled depth, rescaled so that each class reaches zero at its own still-water
threshold. Rain on the road: FHWA free-flow weather adjustment factor (Figure ES.3), 1.0 without
rain, 0.98 at the onset, linear to 0.94 at 16 mm/h and constant above (derived on freeways,
applied to every road class: assumption). `storm_congestion_factor` multiplies every travel time
(default 1.0; no Istanbul source).

Routing graph per class (`engine/routing.py`), **directed**: a link with OSM `oneway` gives one
arc, any other link two (the frozen Istanbul shards carry no direction data, so their graph is
undirected and travel times are optimistic). Civilian classes: closed links removed;
likely-closed links `t × 4 + 180 s`; others `length / v_eff`. Emergency classes: a link with
`P ≥ 0.3` is removed (chance constraint); below, `w = t(depth) + P × 900 s` (expected stall
delay; both values assumptions; on the demo, coverage did not change for cut-offs 0.05–0.8 and
stall costs 0–1,800 s, `access/expected.risk_rule_sensitivity`); links with unknown `P` keep the
status penalty. Route reliability `Π (1 − P_l)` over the links of a route, a lower bound because
blockages are positively correlated.

## 6. Combination of hazards — `engine/passability.py`

`P_block = 1 − (1 − P_exceed) · Π_i (1 − p_i)`. Plug-in probabilities:

* Wildfire: `p_h = (1 − e^(−FRP/50 MW)) · e^(−d/600 m)` within 3 km; low-confidence detections
  ignored.
* Landslide: `p = P_LHASA · min(1, slope / 0.15)` for slope ≥ 5 %.
* Earthquake: `ln PGA = −3.512 + 0.904 M − 1.328 ln √(R² + (0.149 e^(0.647 M))²)` or ShakeMap;
  `p = Φ(ln(PGA / median) / β)` with (median g, β): bridge (0.45, 0.6), viaduct (0.50, 0.6),
  tunnel (0.90, 0.6), road (1.20, 0.7) — indicative.
* Field reports: `p(t) = p0 · e^(−Δt/τ)`, `τ = t½ / ln 2`; tree (0.7, 3 h), accident (0.6, 1 h),
  collapse (0.95, 48 h), flooding (0.6, 2 h), debris (0.7, 6 h); source reliability crew 1.0,
  112 0.9, driver 0.7; verification resets `p0 = 1`.
* Post-event observation: observed wet `p = 0.95`; observed dry → reopening candidate only.

A link without flood data while a flood assessment is active has unknown `P_block` and is
"likely closed". Missing flood data can only add to the blockage, so when the other hazards alone
reach the closed threshold (`1 − Π_i (1 − p_i) ≥ 0.8`, for example a verified field report with
`p = 1`) the link is closed; `P_block` stays unknown because the flood part is.

## 7. Critical access (6.1) — `access/coverage.py`, `access/expected.py`, `access/equity.py`

`C = Σ w_i 1[t_i ≤ T] / Σ w_i`, `T = 8 min` (ambulance), `10 min` (fire); planning targets, not
Turkish standards. Weights count **people** (`scheme="persons"`, default since v1.3):
`w = occupants × multiplier` per facility (`PERSON_WEIGHTS` in `network/model.py`; the record's
`population` is used when present), and `population × (1 + (RR − 1) × share 65+)` per population
cell, with `RR = 90 / 39` (ambulance transports per 1,000 a year, ages 65–84 against 25–64, Tokuda
et al. 2010, Tokyo; transfer to Istanbul assumed).

| Kind | Default occupants | Multiplier | Basis |
|---|---:|---:|---|
| Dialysis centre | 20 | 3 | assumption (time-critical, high-acuity patients) |
| Care home | 50 | 250 / 39 ≈ 6.41 | occupants assumed; ages 85+ against 25–64, Tokuda et al. 2010 |
| Disability group home (`disability_home`) | 20 | 90 / 39 ≈ 2.31 | assumption; 65–84 ratio of Tokuda et al. 2010 (no source read for group homes) |
| Maternity unit | 20 | 2 | assumption (obstetric emergencies) |
| School | 500 | 1 | assumption |
| Hospital | 200 | 1 | assumption (stands in for the population around it in the Istanbul case) |
| Assembly area | 100 | 1 | assumption |

The v1.2 point weights (dialysis 5, care home 4, maternity 3, school 3, hospital 3, assembly area
2, population cell `1 + share 65+`) remain available as `scheme="points"`. A district's call surge
multiplies its demand weights. `t_i` is the fastest arrival of any team of the service on that
team's own vehicle-class graph. Weight sums use `math.fsum` (correctly rounded), so coverage and,
through ties, relocation plans are identical on every supported Python version.

**Expected coverage** (`access/expected.py`): coverage evaluated in each of `n_draws` (default
100) evenly spaced Monte Carlo draws. A link is blocked in a draw if its sampled water state
exceeds the class envelope (the rule whose mean is `P_exceed`) or if an independent Bernoulli draw
with the other hazards' probability says so; passable links take the draw's depth-dependent travel
time. Two values are reported: *expected coverage if teams re-route*, `E_k[C_k]` (teams know
every closure), and *expected coverage if teams keep the planned route* (the route chosen on the
deterministic risk-rule graph must be passable and within the threshold; per demand point this is
the Monte Carlo route reliability). Links without flood data keep their dry travel time in the
draws. Neither value bounds the deterministic coverage: on the demo storm the deterministic 33.1 %
lies above both (30.9 % and 26.5 %), because the deterministic graph routes emergency vehicles
through every link with `P < 0.3`.

Equity: `G = Σ_i Σ_j |x_i − x_j| / (2 n² x̄)` over district access losses (baseline coverage
minus scenario coverage).

## 8. Relocation (6.2) — `access/relocation.py`, `access/counterfactual.py`

Greedy maximal covering: at each step, the single (team, staging point) move with the largest
coverage gain is applied, subject to (a) every district that had a team keeps one, (b) at most
`M_max` moves, each team at most once, (c) the staging point is reachable for that team's vehicle
class within 20 min (`MAX_REPOSITION_TIME_S`, assumption), (d) the move adds at least one
percentage point of weighted coverage (`MIN_MOVE_GAIN = 0.01`). The plan is static (no busy
fractions, no coverage lost in transit). Greedy is not optimal: in synthetic test B on the 25-year
replay another feasible plan beats the greedy hindcast plan by 4.1 points, so the greedy gap is at
least that; an exact enumeration on the demo is open.

Sensitivity: per facility kind, weights × {0.5, 1.5} one at a time (a run is skipped and listed
when it cannot change the plan by construction, i.e. when that kind is the only weighted kind or
carries no weight); 5 seeded joint perturbations, each demand point's weight × U(0.5, 1.5);
threshold × {0.8, 1.2}. Reported over the informative runs as identical-plan share, first-move
stability and mean Jaccard, and per group. On the demo residents hold about 98 % of the weight, so
the facility-kind runs are identical almost by construction; the random-weight and threshold runs
are the informative ones (2 of 7 identical).

Counterfactual plans (validation test B), all scored on the same reference passability: no moves;
20 seeded random feasible plans with the same number of moves (mean, min, max); the plan made on
the dry network; the plan made on the forecast; the plan made on the reference itself. Value of
the forecast `(forecast − dry) / (hindcast − dry)`, undefined when the hindcast plan does not beat
the dry plan.

## 9. Corridors and closures (6.3) — `decision/recommendations.py`

* Emergency corridor: car status ≠ no known obstruction and at least one emergency class with no
  known obstruction.
* Safety closure: car status closed / likely closed; closed before likely closed, then by
  `P_block` (descending) with unknown `P_block` last, then link id.
* Corridor-priority closure: emergency travel time on open arterial/collector links × 1.8 (*)
  under civil traffic; links ranked by coverage gained when relieved (ties by link id); a
  closure is proposed only if it adds at least one point (`MIN_MOVE_GAIN`).
  A link `(u, v)` with relieved weight `w` can cover an uncovered demand point `d` only if
  `T(a) + w + R_d(b) ≤ T` for one orientation `(a, b)`, with `T(·)` the fastest team arrival and
  `R_d(·)` the travel time to `d` on the congested graph. This lower bound screens out links that
  provably add no coverage; the remaining candidates are evaluated exactly, rerunning bounded
  Dijkstra searches only for teams that reach the link within the threshold. `max_candidates`
  (`"auto"` by default) caps the exact evaluations at the 200 candidates with the largest screened
  demand weight on networks with more than 2,000 links (no cap below; `None` never caps); with the
  cap the ranking is a screened approximation. On the Istanbul network (the box lon 28.50–29.45 E,
  lat 40.80–41.32 N; not the whole province, see [ERRATA.md](ERRATA.md) E10) without flood the
  screen left 49 of 25,433 congested links in 1.4 s (one measurement, one machine).

## 10. Wallet (8) — `wallet/credits.py`

Green: `2 + 10 × distance × (EF_car − EF_mode)` points per paid trip; daily cap 20. Resilience
(approved alerts only): `5 ×` road trips avoided `+ 3 ×` shifts to safe rail versus the card's own
4-week average in the same weekday and time slot; per-alert cap 30. Monthly cap 300; 100 points =
10 TRY transit balance. Trips on flood-exposed lines during an alert earn nothing. Reports suppress
groups smaller than k = 10.

(*) documented assumption, to be calibrated.
