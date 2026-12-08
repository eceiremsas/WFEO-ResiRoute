# Preregistration: measured validation, Istanbul 13–15 October 2026

**Status: DRAFT — not frozen. Frozen when committed with `network_sha256` and `inputs_sha256`
filled; the commit hash is then recorded in [VALIDATION.md](VALIDATION.md). Until then the code
refuses to run except with `--draft`, and a draft report is labelled DRAFT.**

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
| `version` | 1 | Schema version of the preregistration file. |
| `dataset` | `istanbul-oct2026` | Must equal `--dataset`; `main()` rejects a mismatch. |
| `event_window` | 2026-10-13T20:00Z – 2026-10-15T10:00Z | Heavy-rain phase from the AKOM warning (13 Oct 23:00 TR) to AKOM's stated end (15 Oct 13:00 TR); floods were reported through the night (see data/istanbul/SOURCES.md). Gauge totals use their own accumulation period. Flooded points reported outside it are excluded and listed in the notes. |
| `forecast_cutoff` | 2026-10-13T12:00Z | Test B may use only a forecast issued at or before this time (8 h before the window opens). |
| `network_sha256` | `""` (draft) | SHA-256 of the loaded network's canonical JSON (`network_fingerprint`), independent of gzip or sharding. `main()` refuses a different network. |
| `inputs_sha256` | `{}` (draft) | SHA-256 of `flooded_points.geojson`, `rain_stations.csv`, `rain_profile_hourly.csv`, `forecast_day1_hourly.csv`. `main()` refuses a changed input file. |
| `hypothesis_test` | recall in the top 1 %, versus B1 | Machine-readable form of §7. |
| `snap_radius_m` | 150 | A point's candidate links are those within 150 m; covers the ≤ 250 m location precision near its centre without reaching across blocks. |
| `peak_hours` | 3 | The ponding model is calibrated for short bursts; the wettest 3 h carry the flooding (see §4). |
| `scenario.duration_min` | 180 | Must equal `peak_hours × 60` (enforced). Drainage removal is computed over this duration. |
| `scenario.return_period_years` | 10 | Identifies the scenario; every hydrological link takes its gauge's measured peak depth through `rainfall_override_mm`, so T does not set the depth in test A. |
| `scenario.drainage` | `working` | No pump failure is assumed a priori; `pump_failure` is a sensitivity run. |
| `scenario.soil` | `wet` (AMC III) | Rain had fallen for hours before the peak, so antecedent moisture is high; `dry` is a sensitivity run. |
| `monte_carlo` | N = 400, seed 2027 | Default N of `flood/montecarlo.py`; fixed seed makes the ranking reproducible. |
| `ranking_vehicle` | `car` | Passenger car (< 1,250 kg) envelope, the civilian reference vehicle (`CIVILIAN_REFERENCE_VEHICLE`). |
| `metrics.primary_k` | 20 | The primary score; about the number of links a control room can check by hand. |
| `metrics.k` | 20, 50, 100 | Secondary cut-offs to show how recall grows with effort. |
| `metrics.shares` | 0.01, 0.05 | Cut-offs relative to network size, so results compare across networks. |
| `bootstrap` | 2,000 resamples, seed 2027, 95 % | Percentile interval of recall@20, resampling points. |
| `sensitivity.drainage` | `pump_failure` | Secondary run. |
| `sensitivity.soil` | `dry` | Secondary run. |
| `sensitivity.fixed_peak_share` | 0.3, 0.5, 0.7 | Replaces the reanalysis peak share, which is simulated, not measured. Reanalysis smooths the convective peak (event shares 0.16–0.23), so the runs probe the upward direction. |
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

`link_id` is never filled by hand; snapping is done by code at run time. A point with no link
within 150 m stays in the denominator as a miss (`not_on_network`).

## 3a. Data decisions taken before freezing

| Decision | Choice | Reason |
|---|---|---|
| Window start | 2026-10-13T20:00Z (AKOM: rain intensifies from 23:00 TR) | Light rain fell earlier on 13 Oct, but an earlier start would precede the forecast cut-off (12:00Z) and let Test B use information from inside the event. |
| Window end | 2026-10-15T10:00Z (AKOM stated end, 13:00 TR) | Flooding was reported through the night of 14–15 Oct; under the rule "take the wider window when sources conflict" the AKOM end is used. |
| Gauge totals | One AKOM report with a single stated accumulation period for every gauge | Totals quoted in the press differ with the period (Beykoz 242–273 mm); mixing periods would make zones incomparable. The peak share is computed over the same accumulation period. |
| Primary sources | Official statements as quoted by Anadolu Ajansı and national media | No readable statement survives on the AKOM, Valilik or MGM sites; every quote is archived (see `data/istanbul/SOURCES.md`) and the limitation is reported. |

## 3b. Expected weakness, recorded before freezing

The `istanbul-oct2026` network (52,135 links) has 1,050 underpasses. OSM gives neither their depth
nor their pump or drain capacity, so every underpass carries the same class defaults (listed in
the network's `metadata.json` under `assumptions`). Within the underpasses the model's order is
therefore set mainly by the zone peak rainfall, with Monte Carlo noise and link geometry breaking
ties, which is close to the order of baseline B1. The top 1 % (k = 522) lies inside B1's
underpass block, and the model is likely to place mostly underpasses there too. **We therefore expect the model and B1 to score about the same,
and the hypothesis of §7 may well not be supported.** The defaults are not tuned to change this:
any tuning now, with the event known, would be calibration on the test data (§9). If the
hypothesis is not supported, the result is published unchanged, with this explanation and with
the data the model would need (underpass depth and pump records from İSKİ) named in the report.

## 4. Rainfall

Gauges (AKOM) report event totals only; feeding a ~20 h total into the 180 min ponding model would
let the drains remove almost all water. Each total is therefore distributed in time with the hourly
reanalysis profile at the gauge (`rain_profile_hourly.csv`, labelled simulated):

```
f_s       = max over 3 consecutive hours of profile_s / sum over the window of profile_s
peak_mm_s = total_mm_s × f_s
```

A gauge whose profile sums to zero takes the median share of the others (recorded in the notes).
Every hydrological link takes the gauge nearest to its midpoint (Thiessen zones); only
`HydroLink.district` is replaced, administrative districts are unchanged.

## 5. Ranking rule

Monte Carlo depths per link under the scenario of §2 and the zone peak rainfall, with the OSM
tunnel/bridge correction on. Links are ordered by `P_exceed` for the car (descending), then depth
p90 (descending), then link identifier (ascending) — the same rule as the synthetic suite.

## 6. Metrics and baselines

| Metric | Role |
|---|---|
| recall@20 | **Primary.** Share of flooded points with at least one candidate link in the top 20. |
| recall@50, recall@100 | Secondary. |
| recall in top 1 % and top 5 % of links | Secondary; `k = ceil(share × n_links)`. |
| 95 % bootstrap interval of recall@20 | 2,000 resamples of the points, seed 2027. |

| Baseline | Rule | Why |
|---|---|---|
| B0 random | Expected recall of a uniformly random ranking, computed exactly | Floor: what chance alone gives with the same number of candidate links. |
| B1 underpass + rain | Underpasses first, then sags, torrents, streets; within a kind by zone peak rainfall; ties by link id | What an engineer would do without a model: check the underpasses where it rained most. Uses OSM kinds only, never the flooded list. |

## 7. Hypothesis

> The model's recall in the top 1% of modelled links is higher than that of baseline B1
> (underpasses ordered by zone peak rainfall).

Decided by `A_model.hypothesis` in the report: model recall at k = ⌈0.01 × modelled links⌉ versus
B1 at the same k; strictly greater means supported, equal means not supported. The report also gives
a paired bootstrap interval of the difference (same resampled points for both rankings). With
seven points this interval is wide; the test is reported as a small-sample pilot.

The top 1 % is used rather than the top 5 %: on a citywide network the top 5 % is thousands of
links, where both rankings are likely to find every point and the test could not discriminate.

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
3. `python -m resiroute.validation.measured` refuses any network or input file whose hash differs
   from the preregistration, and records the code commit and network fingerprint in the report.
