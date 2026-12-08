# Validation

Validation follows section 10 of the proposal and has two parts:

1. **[Measured: Istanbul, 13–15 October 2026](#measured-istanbul-1315-october-2026)** — tests A–D
   on the observed event (measured gauge totals, reported flooded points, OpenStreetMap network),
   under a preregistration that is frozen before the points are scored (status of the reported
   run: {{RESULT:labels.status}}).
2. **[Synthetic replay](#synthetic-replay-demonstration-network)** — tests A–E on the synthetic
   demonstration network. It shows that the method and its tests run end to end; it is not a
   skill score.

## Measured: Istanbul, 13–15 October 2026

> Data labels: {{RESULT:labels.data}}.
> Preregistration: [PREREGISTRATION.md](PREREGISTRATION.md), SHA-256
> `{{RESULT:preregistration_sha256}}`, freeze commit `{{RESULT:freeze_commit}}`; code commit of
> the run `{{RESULT:labels.code_commit}}`, network fingerprint
> `{{RESULT:labels.network_fingerprint}}`.
> Event window {{RESULT:labels.event_window.start}} to {{RESULT:labels.event_window.end}};
> forecast cut-off {{RESULT:labels.forecast_cutoff}}.

Every number in this section is written by `scripts/fill_results.py` from the report of the
frozen run, `docs/validation/istanbul-oct2026.json`; none is typed by hand. The result is
published whatever it is (PREREGISTRATION §9).

### Reproduce

```bash
pip install -e ".[dev]"
git log -1 --format=%h -- src/resiroute/data/istanbul/preregistration.json   # freeze commit
sha256sum src/resiroute/data/istanbul/preregistration.json                   # = SHA-256 above

# Measured run: writes docs/validation/istanbul-oct2026.json and .md
resiroute validate --dataset istanbul-oct2026 --out docs/validation
# same run with an explicit network file; refused if its fingerprint or any input file hash
# differs from the preregistration (network_sha256, inputs_sha256)
python -m resiroute.validation.measured --network network.json.gz --out docs/validation

# Fill this section and the submission documents from the report
python scripts/fill_results.py --check     # lists unresolved placeholders
python scripts/fill_results.py --dry-run   # shows every replacement
python scripts/fill_results.py
```

### A. Model: are the reported flooded points among the top-ranked links?

{{RESULT:A.observed_points}} reported flooded points inside the event window
({{RESULT:A.excluded_count}} excluded as outside it), {{RESULT:A.modelled_links}} modelled links,
scenario `{{RESULT:A.scenario}}`. Links are ranked by the probability that a passenger car cannot
pass under each gauge zone's measured peak rainfall.

| Cut-off | Links checked | Model | B0 random (expected) | B1 underpasses by zone rain |
|---|---|---|---|---|
| top 20 | 20 | {{RESULT:A.recall_at_k.20}} | {{RESULT:A.baseline.B0_random.recall_at_k.20}} | {{RESULT:A.baseline.B1_underpass_rain.recall_at_k.20}} |
| top 50 | 50 | {{RESULT:A.recall_at_k.50}} | {{RESULT:A.baseline.B0_random.recall_at_k.50}} | {{RESULT:A.baseline.B1_underpass_rain.recall_at_k.50}} |
| top 100 | 100 | {{RESULT:A.recall_at_k.100}} | {{RESULT:A.baseline.B0_random.recall_at_k.100}} | {{RESULT:A.baseline.B1_underpass_rain.recall_at_k.100}} |
| **top 1 % (hypotheses)** | {{RESULT:A.recall_at_share.0.01.k}} | **{{RESULT:A.recall_at_share.0.01}}** | {{RESULT:A.baseline.B0_random.recall_at_share.0.01}} | {{RESULT:A.baseline.B1_underpass_rain.recall_at_share.0.01}} |
| top 5 % | {{RESULT:A.recall_at_share.0.05.k}} | {{RESULT:A.recall_at_share.0.05}} | {{RESULT:A.baseline.B0_random.recall_at_share.0.05}} | {{RESULT:A.baseline.B1_underpass_rain.recall_at_share.0.05}} |

95 % bootstrap interval of the model's recall@20 (points resampled, seed 2027):
**{{RESULT:A.ci95}}**. B0 is an exact expectation and B1 a fixed ranking, so neither has an
interval. Points found in the top 20: {{RESULT:A.hits}}.

**Primary hypothesis** (preregistered, PREREGISTRATION §7): the model's recall in the top 1 % of
links is higher than that of a random ranking (B0). Model {{RESULT:A.hypothesis.model}}, B0
expected {{RESULT:A.hypothesis.baseline_value}} ({{RESULT:A.hypothesis.metric}}); exact one-sided
Poisson-binomial test {{RESULT:A.hypothesis.p_one_sided}} at α = {{RESULT:A.hypothesis.alpha}}.
Result: **{{RESULT:hypothesis_supported}}**.

**Secondary hypothesis**: the model's recall in the top 1 % is higher than B1's (underpasses
ordered by zone rain). Model {{RESULT:A.secondary_hypotheses.0.model}}, B1
{{RESULT:A.secondary_hypotheses.0.baseline_value}}; discordant points: model only
{{RESULT:A.secondary_hypotheses.0.discordant_counts.model_only}}, B1 only
{{RESULT:A.secondary_hypotheses.0.discordant_counts.baseline_only}}; one-sided exact McNemar test
{{RESULT:A.secondary_hypotheses.0.p_one_sided}}; paired 95 % bootstrap interval of the difference
{{RESULT:A.secondary_hypotheses.0.difference_ci95}}. Result:
**{{RESULT:A.secondary_hypotheses.0.supported}}**. A tie was expected and recorded before the
freeze (PREREGISTRATION §3b): with OSM class defaults for every underpass, the model and B1 rank
the same underpasses by the same rain.

**Missed points.** {{RESULT:A.missed_by_reason}}. In detail: {{RESULT:A.missed_points}}.

**Sensitivity (secondary; recall@20, and recall in the top 1 % in brackets).** {{RESULT:A.sensitivity}}.

### B. Decision: does the forecast plan hold up on the event? (model consistency)

Status: `{{RESULT:B.status}}`. The forecast is one ECMWF IFS 0.25° run issued
{{RESULT:B.forecast_issued_at}}, before the cut-off (issue time verified on every row:
{{RESULT:B.forecast_issue_verified}}). Using only that forecast, the scenario is
`{{RESULT:B.forecast_scenario}}` ({{RESULT:B.rule}}); the ambulance moves are
{{RESULT:B.moves}}. Scored on the passability the model computes from the measured gauge rain
(hindcast), ambulance coverage goes from {{RESULT:B.coverage_without_moves}} to
{{RESULT:B.coverage_with_moves}} ({{RESULT:B.protected_coverage}}). This checks that a plan made
from the forecast still helps once the real rain is known; it is not a test against observed road
closures, which are not available. Teams are synthetic.

### C. Sensitivity to the OSM tunnel/bridge correction

Status: `{{RESULT:C.status}}`. recall@20 with the OSM tunnel/bridge correction
{{RESULT:C.recall_with_correction}}, without {{RESULT:C.recall_without_correction}}
({{RESULT:C.contribution}}). The network is built with Copernicus GLO-30, so the preregistration
sets `dem_available: true` and the test runs.

### D. Sensitivity of the recommendation

On observed passability, {{RESULT:D.runs}} perturbed runs: identical recommendation in
{{RESULT:D.identical_share}}, first move stable in {{RESULT:D.first_move_stable_share}}, mean
Jaccard {{RESULT:D.mean_jaccard}}. Unstable cases: {{RESULT:D.unstable_cases}}.

### E. Transfer

`{{RESULT:E.status}}`: the wildfire transfer is part of the synthetic replay below.

### Limits of the measured test

* **n = 7 points.** With so few flooded points one hit moves recall by about 14 points; the
  bootstrap interval is wide and the result is a small-sample pilot, not a skill score.
* **News-report bias.** Points come from official statements and news reports; prominent, central
  and daytime locations are more likely to be reported. Unreported flooding cannot count as a hit.
* **Uncalibrated hydrology.** Drainage capacities, pumps, IDF coefficients and runoff parameters
  are proposal defaults, not calibrated for Istanbul (DATA_AND_LIMITATIONS §6).
* **OSM default attributes.** The network is OpenStreetMap; hydrological attributes (low points,
  catchments, drains) are defaults derived from OSM tags until municipal records are available.
* **Synthetic teams.** Team rosters and staging points for tests B and D are synthetic.
* **Reanalysis peak share.** Gauges report event totals only; the share falling in the wettest
  3 h comes from ERA5 reanalysis (simulated, about 25 km), which smooths convective peaks. The
  fixed-share sensitivity runs (0.3, 0.5, 0.7) bound this.

## Synthetic replay (demonstration network)

Reproduce with:

```bash
resiroute validate --out outputs   # writes outputs/validation.md and outputs/validation.json
```

The same report is served at `GET /api/validation` (JSON) and `GET /api/validation.md`.

> Data labels: **synthetic** demonstration network, synthetic rainfall replay and flooded-point
> list; thresholds and methods as in the proposal. The results demonstrate that the method and
> its tests run end to end; they are not a measured skill score for Istanbul.

### Summary (synthetic)

| Test | Question | Metric | Result |
|---|---|---|---|
| A. Model | Does the model find the points that actually flooded? | recall@20 of 16 flooded points | 50 % (8/16) |
| B. Decision | Would a decision based only on the 13 October forecast have helped? | critical access protected | +21.5 points (78.5 % → 100 %), scored on the matched 25-year flood-only replay |
| C. DEM correction | Does the OSM tunnel/bridge correction help? | recall@20 with vs without | 50 % vs 44 % (Δ +6 points) |
| D. Sensitivity | Are recommendations robust to weights ±50 % and thresholds ±20 %? | identical recommendation share | 88 %; first move stable in 100 %; mean Jaccard 0.93 |
| E. Transfer | Does the same engine run a second hazard? | links closed + likely closed; runtime | wildfire: 1 + 13 (car), 2 team moves, 0.02 s |

### A. Model — flooded points (synthetic)

The 16 flooded points (7 underpasses, 6 sags, 3 ordinary streets) are compared with the top 20
links of the selected scenario, ranked by the probability that a passenger car cannot pass
(`P_exceed`, descending), then simulated depth P90 (descending), then link id. Every miss carries
a reason code:

| Link | Type | Reason |
|---|---|---|
| L0103h, L0201v, L0202v | underpass | simulated depth below the ranking cut-off |
| L0410v, L0812h | sag | simulated depth below the ranking cut-off |
| L0409h, L0410h, L0411h | street | not a modelled low point; local drain blockage is not represented |

Ordinary streets are a structural limit of a low-point model: they can only be reached through
field reports (field-report plug-in) or post-event imagery.

### B. Decision — forecast only (synthetic)

Using only the 13 October forecast, live selection picks the nearest scenario
(`T005-D180-north_convective-working-wet`, RMSE 2.8 mm), flags the infrared observation as
uncertain and steps up to `T010-D180-north_convective-working-wet`. The relocation chosen there
(T-UMR-2 → n0909, T-CKM-1 → n0310, T-USK-1 → n0901) is then evaluated against the event scenario:
ambulance coverage rises from 78.5 % to 100 %. The event scenario here is the matched 25-year,
180-minute replay with the flood hazard only; the dashboard's key results (86.6 % → 76.2 % →
100 %) use the stepped-up 50-year scenario with field reports, so the two sets of figures differ.

### C. DEM correction (synthetic)

Without the correction an underpass is smeared over four 30 m DEM cells and links upstream of
bridges see a spurious dam. Recall improves from 44 % to 50 % with the correction.

### D. Sensitivity (synthetic)

One-at-a-time perturbation of each facility weight (× 0.5, × 1.5) and of the coverage threshold
(× 0.8, × 1.2). The plan changes only when the coverage threshold itself changes, which is
expected; the first and most valuable move is the same in every case.

### E. Transfer to wildfire (synthetic)

A synthetic six-point fire front (one low-confidence detection ignored) is passed through the
wildfire plug-in and the unchanged engine, producing closures and two relocation moves in 0.02 s.
