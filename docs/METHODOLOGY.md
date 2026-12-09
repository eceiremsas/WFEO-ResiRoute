# Methodology

This document lists every equation and parameter implemented, with the module that implements it.
Section numbers refer to the technical proposal in `docs/proposal/`.

## 1. Design rainfall (4.1) — `flood/rainfall.py`

IDF relation: `i(T, t) = a · T^b / (t + c)^d` [mm/h], with illustrative coefficients
`a = 650, b = 0.18, c = 12, d = 0.75`. Return periods 2, 5, 10, 25, 50, 100 years; durations 30,
60, 180 min; 5-minute alternating-block hyetograph. **The coefficients must be calibrated against
MGM return-period values** (`IDFCurve(calibrated=True, ...)`).

Scenario axes: rainfall × spatial pattern (district multipliers) × drainage (pumps working /
failed) × soil moisture (dry AMC I / wet AMC III).

## 2. Runoff, drainage and ponding (4.2) — `flood/hydrology.py`

* SCS Curve Number: `S = 25400 / CN − 254`, `Q = (P − 0.2S)² / (P + 0.8S)` if `P > 0.2S`.
* Antecedent moisture: `CN_I = 4.2 CN / (10 − 0.058 CN)`, `CN_III = 23 CN / (10 + 0.13 CN)`.
* Ponding: `V_in = Q · A_catchment − D_capacity · t`, `h = g(max(0, V_in))` with
  `V(h) = A h + s h² / 2`.
* Torrent links (steep, next to waterways) convey water: peak excess discharge
  `q = Q·A / t · 2.0 − D`, normal depth `h = (q n / (W √S))^(3/5)`, velocity `v = q / (W h)`,
  Manning `n = 0.02`, street width `W = 7 m`.
* DEM correction switch: without it, an inventoried underpass spreads over four 30 m DEM cells and
  a link upstream of a bridge receives three times its catchment (spurious dam).

## 3. Uncertainty and status (4.3) — `flood/montecarlo.py`, `core/status.py`

Sampling per link and draw: `CN × U(0.92, 1.08)`, drainage `× U(0.5, 1.2)` (0 for pumped links
under pump failure), storage area `× U(0.8, 1.2)`; default N = 400.

`P_exceed = (1/N) Σ 1[state_k exceeds vehicle envelope]`.

| Status | Condition |
|---|---|
| Closed | `P ≥ 0.8` |
| Likely closed | `0.3 ≤ P < 0.8`, or data missing or stale |
| No known obstruction | `P < 0.3` and data current |

## 4. Live selection (4.4) — `flood/selection.py`

Modes: preparedness (ECMWF ensemble probability ≥ 20 % or MeteoUyarı yellow+), watch (lightning
density ≥ 2× baseline), apply (observed H60B/H90 field), recovery (GFM/OPERA imagery). The nearest
scenario minimises RMSE of district depths; one return period higher is selected when the
observation is flagged uncertain, relative error exceeds 15 % or any district is under-predicted
by more than 15 %.

## 5. Vehicle classes (5) — `core/vehicles.py`, `core/speed.py`

| Class | Still water | Flowing water | Source |
|---|---|---|---|
| Passenger car | 0.30 m | 0.10 m and d·v ≤ 0.30 m²/s | ARR Project 10 |
| Large passenger car | 0.40 m | 0.15 m and d·v ≤ 0.45 m²/s | ARR Project 10 |
| Large SUV | 0.50 m | 0.20 m and d·v ≤ 0.60 m²/s | ARR Project 10 |
| Ambulance 2x4 | 0.20 m, ≤ 10 km/h | impassable | Ford Transit manual |
| Ambulance 4x4 | 0.61 m | 0.20 m (conservative) | Mercedes Sprinter 4x4 (†) |
| Fire / high-water | 0.76 m | d·v ≤ 0.99 m²/s (*) | High-water vehicle standards (†) |
| Bus | line-based (link envelope = car) (*) | — | GTFS |
| Pedestrian | 0.50 m (*) | d·v ≤ 0.22 m²/s | Cox et al. 2010 |

(*) interpretation or conservative assumption, flagged `assumption=True` in code.
(†) no document is cited for 0.61 m and 0.76 m (24 and 30 inches): no public URL was recorded and
no specific standard is named, so both values are unsourced assumptions until confirmed with 112
and İBB İtfaiye (pilot phase 1).

Speed below threshold (Pregnolato et al. 2017): `v(w) = 0.0009 w² − 0.5529 w + 86.9448` (w in mm),
rescaled so that each class reaches zero at its own still-water threshold.

Routing graph per class: closed links removed; likely-closed links `t × 4 + 180 s`; others
`length / v_eff`.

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

## 7. Critical access (6.1) — `access/coverage.py`, `access/equity.py`

`C = Σ w_i 1[t_i ≤ T] / Σ w_i`, `T = 8 min` (ambulance), `10 min` (fire). Weights: dialysis 5, care
home 4, maternity 3, school 3, hospital 3 (*), assembly area 2 (*), population cell
`1 + share 65+`; call surge multiplies weights per district. `t_i` is the fastest arrival of any
team of the service on that team's own vehicle-class graph. Weight sums use `math.fsum`
(correctly rounded), so coverage and, through ties, relocation plans are identical on every
supported Python version.

Equity: `G = Σ_i Σ_j |x_i − x_j| / (2 n² x̄)` over district access losses.

## 8. Relocation (6.2) — `access/relocation.py`

Greedy maximal covering: at each step, the single (team, staging point) move with the largest
coverage gain is applied, subject to (a) every district that had a team keeps one, (b) at most
`M_max` moves, each team at most once, (c) the staging point is reachable for that team's vehicle
class within 30 min. Sensitivity: one-at-a-time weights × {0.5, 1.5} per facility type and
threshold × {0.8, 1.2}; reported as identical-plan share, first-move stability and mean Jaccard.

## 9. Corridors and closures (6.3) — `decision/recommendations.py`

* Emergency corridor: car status ≠ no known obstruction and at least one emergency class with no
  known obstruction.
* Safety closure: car status closed / likely closed; closed before likely closed, then by
  `P_block` (descending) with unknown `P_block` last, then link id.
* Corridor-priority closure: emergency travel time on open arterial/collector links × 1.8 (*)
  under civil traffic; links ranked by coverage gained when relieved (ties by link id).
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
