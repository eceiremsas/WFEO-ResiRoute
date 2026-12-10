# Preregistration: measured validation, Istanbul 13–15 October 2026

**Status: FROZEN on 2026-12-09, before the flooded points were scored against the model.**
`network_sha256`, `inputs_sha256` (four input files) and `code_sha256` are filled in the JSON file
below; the freezing commit is the last commit that touches it and is recorded in
[VALIDATION.md](VALIDATION.md) by `scripts/fill_results.py`. Any later change to the network, an
input file or the pinned code makes `python -m resiroute.validation.measured` refuse to run.

> Note added after the freeze (not part of the frozen text): errors found later in this document
> and in the frozen material are listed in [ERRATA.md](ERRATA.md); none changes a frozen number.

Frozen file: [`src/resiroute/data/istanbul/preregistration.json`](../src/resiroute/data/istanbul/preregistration.json)
(data set `istanbul-oct2026`). Code: `resiroute.validation.measured` (contract C8),
`resiroute.validation.observed` (C4, C5), `resiroute.validation.metrics`.

## 1. Purpose

The synthetic validation in [VALIDATION.md](VALIDATION.md) shows that tests A–E run end to end; it
is not a skill score. This document fixes, **before the reported flooded points are scored against
the model**, every choice that could otherwise be tuned to the answer: the event window, the
rainfall method, the scenario, the ranking rule, the metrics, the baselines and the hypothesis.
Whatever the frozen run produces is published.

## 2. Fixed parameters

The file is stored in canonical form (`canonical_json`: sorted keys, indent 2, UTF-8, trailing
newline); `main()` refuses a file that is not. `validate_preregistration` checks the required keys,
`scenario.duration_min == peak_hours × 60` and `event_window.end > start`.

| Key | Value | Why |
|---|---|---|
| `version` | 2 | Version 2 adds the methods-v2 fields (`rainfall`, `snap`, `passability`, `code_sha256`, the test rules and `secondary_hypotheses`). Version 1 was never frozen or run on the flooded points. |
| `dataset` | `istanbul-oct2026` | Must equal `--dataset`; `main()` rejects a mismatch. |
| `event_window` | 2026-10-13T20:00Z – 2026-10-15T10:00Z | Heavy-rain phase from the AKOM warning (13 Oct 23:00 TR) to AKOM's stated end (15 Oct 13:00 TR); floods were reported through the night (see data/istanbul/SOURCES.md). Gauge totals use their own accumulation period. Flooded points reported outside it are excluded and listed in the notes. |
| `forecast_cutoff` | 2026-10-13T12:00Z | Test B may use only a forecast issued at or before this time (8 h before the window opens). |
| `network_sha256` | `75b0b8a4…837f1` | SHA-256 of the loaded network's canonical JSON (`network_fingerprint`), independent of gzip or sharding. `main()` refuses a different network. |
| `inputs_sha256` | four files, see the JSON | SHA-256 of `flooded_points.geojson`, `rain_stations.csv`, `rain_profile_hourly.csv`, `forecast_day1_hourly.csv` (and `rain_peak_measured.csv` if present). `main()` refuses a changed input file, and a hashed input that is missing, also with `--draft`. |
| `code_sha256` | `0805d0ab…6a420` | SHA-256 of the model and validation code (`code_fingerprint`: `validation/`, `flood/`, `engine/` and `access/` (coverage and relocation for tests B and D), vehicles, status, the hazard base and flood plug-in and the network model, line endings normalised). `main()` refuses other code, so the frozen parameters cannot be paired with changed code. |
| `hypothesis_test` | B0, top 1 %, exact one-sided, α = 0.05 | Primary endpoint, machine-readable form of §7. |
| `secondary_hypotheses` | B1, top 1 %, one-sided McNemar, α = 0.05 | Secondary endpoint (§7). |
| `rainfall` | `fixed_share`, `peak_share` 0.38 | Peak 3 h depth = 0.38 × gauge total (§4). |
| `snap` | `point_precision`, 50–250 m | A point's candidate links are those within its own location precision, clamped to 50–250 m (§3). |
| `snap_radius_m` | 150 | Required field; used only by the `fixed` rule, which is not chosen. |
| `passability.flow_hazard_floor_m` | 0.10 | Flowing water shallower than 0.10 m is not counted as a flow hazard (§5). |
| `peak_hours` | 3 | The ponding model is calibrated for short bursts; the wettest 3 h carry the flooding (see §4). |
| `scenario.duration_min` | 180 | Must equal `peak_hours × 60` (enforced). Drainage removal is computed over this duration. |
| `scenario.return_period_years` | 10 | Identifies the scenario; every hydrological link takes its gauge's measured peak depth through `rainfall_override_mm`, so T does not set the depth in test A. |
| `scenario.drainage` | `working` | No pump failure is assumed a priori; `pump_failure` is a sensitivity run. |
| `scenario.soil` | `wet` (AMC III) | Rain had fallen for hours before the peak, so antecedent moisture is high; `dry` is a sensitivity run. |
| `monte_carlo` | N = 400, seed 2027 | Default N of `flood/montecarlo.py`; fixed seed makes the ranking reproducible. |
| `ranking_vehicle` | `car` | Passenger car (< 1,250 kg) envelope, the civilian reference vehicle (`CIVILIAN_REFERENCE_VEHICLE`). |
| `metrics.primary_k` | 20 | Descriptive cut-off, about the number of links a control room can check by hand. Not the hypothesis (§6). |
| `metrics.k` | 20, 50, 100 | Secondary cut-offs to show how recall grows with effort. |
| `metrics.shares` | 0.01, 0.05 | Cut-offs relative to network size, so results compare across networks. |
| `bootstrap` | 2,000 resamples, seed 2027, 95 % | Percentile interval of recall@20, resampling points. |
| `sensitivity.drainage` | `pump_failure` | Secondary run. |
| `sensitivity.soil` | `dry` | Secondary run. |
| `sensitivity.fixed_peak_share` | 0.30, 0.45 | Brackets the primary share 0.38 (§4). The reanalysis `profile` rule is run as a sensitivity automatically, because it is not the primary rule. |
| `sensitivity.zoning` | `district_mean` | Rain by district mean of gauges instead of Thiessen zones. |
| `relocation` | `ambulance`, max 3 moves | Tests B and D; teams are synthetic. |
| `dem_available` | `true` | The `istanbul-oct2026` network is built with Copernicus GLO-30 (sags and bridge artefacts come from the DEM), so test C runs. |
| `hypothesis` | see §7 | |

## 3. Flooded points: inclusion and exclusion

Points are compiled in `flooded_points.geojson` (contract C4) from official statements and news
reports. `load_flooded_points` enforces the machine-checkable rules; the others are applied by the
compiler and recorded in `verified_by`.

| Included only if | Enforced by |
|---|---|
| The location is a road (underpass, sag, street; `kind` may be `unknown`) | compiler; `kind` checked against `POINT_KINDS` |
| Reported within the event window | `run_validation_measured` (excluded points listed in notes) |
| Location precision ≤ 250 m | `load_flooded_points` (`MAX_LOCATION_PRECISION_M`) |
| At least one archived source (`archive_url`, a web.archive.org or archive.today snapshot) | `load_flooded_points` (rejects anything else) |
| Checked by hand against the source | `load_flooded_points` rejects `verified_by` = PENDING/TODO |

| Excluded | Reason |
|---|---|
| Metro stations | Not road links; the model does not represent them. |
| Buildings (basements, shops, homes) | Not road links. |
| Landslides | Different hazard. |
| Reports naming only a neighbourhood | Location cannot be placed within 250 m. |

`link_id` is never filled by hand; snapping is done by code at run time. The snapping radius of a
point is its `location_precision_m`, clamped to 50–250 m: a point placed to 75 m is not given
candidate links 250 m away, and a point known only to 250 m is not cut short. A point with no link
within its radius stays in the denominator as a miss (`not_on_network`).

**Points at the freeze (n = 6).** Six points meet every rule: three underpasses (IST01–IST03, located
to 75–150 m) and three streets (IST04, IST05, IST07, located to 250 m). The list was closed and
archived before the model was run on it (commit history of `flooded_points.geojson`). Six points is
a small sample; every result is reported as a pilot with its interval.

## 3a. Data decisions taken before freezing

| Decision | Choice | Reason |
|---|---|---|
| Window start | 2026-10-13T20:00Z (AKOM: rain intensifies from 23:00 TR) | Light rain fell earlier on 13 Oct, but an earlier start would precede the forecast cut-off (12:00Z) and let Test B use information from inside the event. |
| Window end | 2026-10-15T10:00Z (AKOM stated end, 13:00 TR) | Flooding was reported through the night of 14–15 Oct; under the rule "take the wider window when sources conflict" the AKOM end is used. |
| Gauge totals | One AKOM report with a single stated accumulation period for every gauge | Totals quoted in the press differ with the period (Beykoz 242–273 mm); mixing periods would make zones incomparable. The peak share is computed over the same accumulation period. |
| Primary sources | Official statements as quoted by Anadolu Ajansı and national media | No readable statement survives on the AKOM, Valilik or MGM sites; every quote is archived (see `data/istanbul/SOURCES.md`) and the limitation is reported. |

## 3b. Expected behaviour, recorded before freezing

The `istanbul-oct2026` network is built from OSM as it was on 2026-10-12, the day before the event
(37,780 nodes, 51,865 links, 874 underpasses), so no road mapped after the flooding enters it. OSM
gives neither underpass depth nor pump or drain capacity, so every underpass carries the same class
defaults (listed in the network's `metadata.json` under `assumptions`).

`scripts/prereg_diagnostics.py` was run on this network with the gauges and the profile only; it
refuses to open `flooded_points.geojson` (the guard raises on any attempt). With the frozen
parameters it gives:

| Run | Links with P_exceed > 0 | of which underpasses | Model top 1 % (519 links) shared with B1 |
|---|---|---|---|
| **primary** (share 0.38) | 241 | 241 | 249 (Jaccard 0.32) |
| share 0.30 | 94 | 94 | 194 (0.23) |
| share 0.45 | 411 | 411 | 441 (0.74) |
| reanalysis profile | 1 | 1 | 7 (0.01) |

What follows from this, before any point is scored:

* **Only underpasses can exceed the car threshold.** No street, sag or torrent link has P_exceed > 0
  in any run. The rest of the model's top 1 % is ordered by depth p90 (the tie-breaker of §5), mainly
  torrent and sag links. The three street points can therefore be hit only if an underpass, or a
  sag or torrent link ranked by depth, lies within their snapping radius. **Model recall in the top
  1 % is likely to be at most about 3 of 6.**
* **Against B0 the model has a chance.** A random ranking hits a point with probability about
  `1 − (1 − 0.01)^c` for `c` candidate links, small unless a point has dozens of candidates, so a
  few hits concentrated on the points near underpasses would be unlikely by chance. (Candidate
  counts are not computed before the freeze: snapping is part of the run.)
* **Against B1 we expect a tie.** B1's top 1 % is 519 underpasses ordered by zone rain; the model's
  241 underpasses with P > 0 are chosen by the same rain and the same defaults. **The secondary
  hypothesis is expected not to be supported**, and that is what it is for: it tells the reader
  whether the hydraulic model adds anything to "check the underpasses where it rained most".
* **The result depends on the peak share.** At 0.30 the model flags 94 underpasses, at 0.45 it flags
  411, and with the reanalysis profile almost none. That is why the share is fixed from rain records
  in §4 and bracketed by the sensitivity runs, and not chosen from these runs.

The defaults are not tuned to change any of this: tuning now, with the event known, would be
calibration on the test data (§9). If a hypothesis is not supported, the result is published
unchanged, with this explanation and with the data the model would need (underpass depth and pump
records from İSKİ, kerb and inlet capacity for streets) named in the report.

## 4. Rainfall

Gauges (AKOM, 30 stations) report one total each over a single 55.5 h accumulation period
(2026-10-12T21:00Z – 2026-10-15T04:30Z). Feeding that total into the 180 min ponding model would let
the drains remove almost all water, so the model is given the wettest 3 h of the event:

```
peak_mm_s = peak_share × total_mm_s,   peak_share = 0.38   (rule fixed_share)
```

**Why 0.38.** Two independent rain records, neither of them the flooded points:

* MGM's Beykoz station recorded 104 mm in its wettest 3 h out of 274.4 mm for the event, a share of
  0.38.
* The SCS Type II design distribution puts about 0.40 of a 24 h depth in its wettest 3 h, and most of
  the event's rain fell within one day.

**Why not the reanalysis profile.** The first draft spread each total with the hourly ERA5 profile
at the gauge (`f_s = max 3 h / window sum`, `rain_profile_hourly.csv`). ERA5 smooths a convective
peak: its shares for this event are 0.16–0.23 and its totals are 2–4 times smaller than the gauges'.
With those shares the model flags one link in the whole city (§3b), which says more about the
reanalysis than about the city. The profile rule stays as a sensitivity run and the profile file
stays an input, because Test B and the profile run use it.

Every hydrological link takes the gauge nearest to its midpoint (Thiessen zones); only
`HydroLink.district` is replaced, administrative districts are unchanged. The co-located gauges
AKOM-CRS and AKOM-CTL are merged into one zone.

## 5. Ranking rule

Monte Carlo depths per link under the scenario of §2 and the zone peak rainfall, with the OSM
tunnel/bridge correction on. Links are ordered by `P_exceed` for the car (descending), then depth
p90 (descending), then link identifier (ascending) — the same rule as the synthetic suite.

Flowing water shallower than `flow_hazard_floor_m` = 0.10 m does not count as a flow hazard for the
car. Without it, a few centimetres of sheet flow on a steep street count as impassable through the
depth × velocity rule. The Australian Rainfall and Runoff vehicle stability limits (Shand et al.
2011) combine a velocity limit of 3.0 m/s with a depth × velocity limit of 0.3 m²/s for small
passenger cars, which meet at 0.1 m: shallower water is not a hazard at any velocity the limits
allow. On the frozen configuration the floor does not change the counts of §3b (identical with and
without it); it is kept because it is the physically stated rule.

## 6. Metrics and baselines

| Metric | Role |
|---|---|
| recall in the top 1 % of links | **Endpoint of both hypotheses (§7)**; `k = ceil(0.01 × n_links)` = 519 on this network. |
| recall@20 | Descriptive: share of flooded points with a candidate link in the top 20, about what a control room checks by hand. With six points it can only take the values 0, 1/6, … 1. |
| recall@50, recall@100, recall in the top 5 % | Descriptive, to show how recall grows with effort. |
| 95 % bootstrap interval of recall@20 | 2,000 resamples of the points, seed 2027. |
| Recall by point kind, nearest-link recall, sensitivity runs | Secondary, descriptive; each sensitivity run reports recall@20 and recall in the top 1 %. |

| Baseline | Rule | Why |
|---|---|---|
| B0 random | Expected recall of a uniformly random ranking, computed exactly | Floor: what chance alone gives with the same number of candidate links. |
| B1 underpass + rain | Underpasses first, then sags, torrents, streets; within a kind by zone peak rainfall; ties by link id | What an engineer would do without a model: check the underpasses where it rained most. Uses OSM kinds only, never the flooded list. |

## 7. Hypotheses

**Primary (against chance).**

> The model's recall in the top 1% of modelled links is higher than that of baseline B0 (random
> ranking), tested with an exact one-sided Poisson-binomial test at alpha = 0.05.

Under B0, point `i` is hit with its own probability `p_i` (`hit_probabilities`: a uniformly random
ranking puts one of its `c_i` candidate links in the top `k`). The number of hits under B0 is then a
sum of independent Bernoulli(`p_i`) variables, and the p-value is the exact `P(X ≥ model hits)`
(`poisson_binomial_sf`). Supported if `p ≤ 0.05`.

**Secondary (against the engineer's rule).**

> The model's recall in the top 1% of modelled links is higher than that of baseline B1
> (underpasses ordered by zone peak rainfall), tested with a one-sided exact McNemar test at
> alpha = 0.05.

Both rankings are scored on the same points, so the test uses only the discordant points: `b` hit by
the model and missed by B1, `c` the reverse; `p = P(Bin(b + c, 1/2) ≥ b)`. Supported if `p ≤ 0.05`.
With six points it can be supported only with at least five discordant points, all in the model's
favour (`p = 1/32`), so a tie is the expected outcome (§3b). The report also gives the paired bootstrap interval
of the difference in recall.

The top 1 % is used rather than the top 5 %: on a citywide network the top 5 % is about 2,600 links,
where both rankings are likely to find every point near an underpass and the test could not
discriminate. Only these two hypotheses are tested; everything else in the report is descriptive.

## 8. Tests B–E

| Test | Rule |
|---|---|
| B. Decision | Uses only forecast rows whose `issued_at` is at or before `forecast_cutoff` (rows issued later are dropped and noted; without `issued_at` the report says the issue time is not verified). The forecast is one ECMWF IFS run issued before the cut-off. Per zone, the 3 h forecast peak is matched to the nearest IDF return period (log ratio of depths); the scenario takes the highest zone's period **stepped up one level** for uncertainty, and zone depths are scaled accordingly. The relocation plan (ambulance, ≤ 3 moves) is scored on the passability observed in the event. Without teams or forecast: `not_run_no_teams` / `not_run_no_forecast`. |
| C. DEM correction | Test A with and without the OSM tunnel/bridge correction. Without a DEM-derived network (`dem_available: false`) it reports `not_run_no_dem`. |
| D. Sensitivity | Stability of the relocation recommendation on observed passability (identical-plan share, mean Jaccard). |
| E. Transfer | Not part of the measured event: `not_run_synthetic_only`; reported by the synthetic suite. |

## 9. Not allowed after freezing

* No change to any parameter, the code path of tests A–E, or the ranking rule to improve the score.
* No recalibration of hydrological or IDF parameters against the flooded points.
* No addition, removal, relocation or reclassification of flooded points after the model has been
  scored against them.
* The result is published whatever it is, including a failed hypothesis.

A genuine error found after freezing is fixed in a new, separately dated preregistration version;
both results are published.

## 10. How to verify

1. The report states `preregistration_sha256`. Check it against the file:
   `sha256sum src/resiroute/data/istanbul/preregistration.json` (the file is stored canonically, so
   the file hash equals the hash computed by the code).
2. `git log --follow -- src/resiroute/data/istanbul/preregistration.json` shows the freezing commit;
   it must precede the commits that add the flooded points' scoring results
   (`docs/validation/istanbul-oct2026.*`). The freezing commit hash is recorded in VALIDATION.md.
3. `python -m resiroute.validation.measured` refuses any network, input file or code whose hash
   differs from the preregistration, and records the code commit, code fingerprint and network
   fingerprint in the report.

## Erratum (2026-12-09, after the frozen run; wording only)

§8 says tests B and D score the plan "on the passability observed in the event". The frozen code
has no observed road closures: in both tests the reference passability is the model driven by the
measured gauge peaks (hindcast), and the report says so (`reference_passability`, test B framing).
No parameter, code or data was changed; only this description was wrong.
