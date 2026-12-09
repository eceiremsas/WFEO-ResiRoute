# Validation

Validation follows section 10 of the proposal and has two parts:

1. **[Measured: Istanbul, 13–15 October 2026](#measured-istanbul-1315-october-2026)** — tests A–D
   on the observed event (measured gauge totals, reported flooded points, OpenStreetMap network),
   under a preregistration frozen on 2026-12-09 before the points were scored. Neither
   preregistered hypothesis is supported. Errors found after the freeze in the frozen material
   are listed in [ERRATA.md](ERRATA.md); they change no number in the frozen report.
2. **[Synthetic replay](#synthetic-replay-demonstration-network)** — tests A–E on the synthetic
   demonstration network. It shows that the method and its tests run end to end; it is not a
   skill score.

## Measured: Istanbul, 13–15 October 2026

> Data labels: gauge totals measured (AKOM); peak share fixed at 0.38 for every gauge (assumption); flooded points from official statements and news reports; road network measured; teams synthetic.
> Preregistration: [PREREGISTRATION.md](PREREGISTRATION.md), SHA-256
> 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b, freeze commit 94a59df; code commit of
> the run 94a59df, network fingerprint
> 75b0b8a405c4b54ddec421c7d701361e0e4bda567834801106b541f1eee837f1.
> Event window 2026-10-13T20:00:00Z to 2026-10-15T10:00:00Z;
> forecast cut-off 2026-10-13T12:00:00Z.

*Note on the data labels (added after the run; the frozen label is unchanged).* "Road network
measured" refers to the network's topology and geometry only (OpenStreetMap as of 2026-10-12). Low
points other than OSM-tagged underpasses (sags, torrent links) are simulated from the Copernicus
GLO-30 DEM, and every hydraulic attribute (catchment, curve number, drainage capacity, pond area,
pumps) is a class-default assumption ([ERRATA](ERRATA.md#e3-road-network-measured) E3). The
Turkish label in the JSON leaves "measured" untranslated (it should read "ölçülmüş"). The network covers
the box lon 28.50–29.45 E, lat 40.80–41.32 N: 38 of Istanbul's 39 districts, without Silivri and
the outer parts of Çatalca and Şile; 6 of the 30 gauges lie outside the box (ERRATA E10).

Every number in this section comes from the report of the frozen run,
`docs/validation/istanbul-oct2026.json`: the result sentences were written by
`scripts/fill_results.py`, and the interpretation and a few later corrections quote the same
file (ranks from `first_hit_rank`, coverage to one decimal). The result is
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

A preregistered input file that is missing stops the run with an error naming its frozen
SHA-256, also with `--draft`: a run that silently lost an input (for example test B without its
forecast) would no longer be the preregistered one.

### A. Model: are the reported flooded points among the top-ranked links?

6 reported flooded points inside the event window
(0 excluded as outside it), 51865 modelled links,
scenario T010-D180-uniform-working-wet (the scenario only fixes duration, spatial pattern,
drainage and soil; the rain in each zone is that zone's measured peak, not a 10-year storm).
Links are ranked by the probability that a passenger car cannot pass under each gauge zone's
measured peak rainfall.

| Cut-off | Links checked | Model | B0 random (expected) | B1 underpasses by zone rain |
|---|---|---|---|---|
| top 20 | 20 | 17 % | 1 % | 0 % |
| top 50 | 50 | 17 % | 2 % | 0 % |
| top 100 | 100 | 17 % | 4 % | 17 % |
| **top 1 % (hypotheses)** | 519 | **17 %** | 21 % | 33 % |
| top 5 % | 2594 | 33 % | 67 % | 67 % |

95 % bootstrap interval of the model's recall@20 (points resampled, seed 2027):
**0–50 %**. B0 is an exact expectation and B1 a fixed ranking, so neither has an
interval. Points found in the top 20: IST02.

**Primary hypothesis** (preregistered, PREREGISTRATION §7): the model's recall in the top 1 % of
links is higher than that of a random ranking (B0). Model 17 %, B0
expected 21 % (recall in the top 1% of modelled links (k = 519)); exact one-sided
Poisson-binomial test p = 0.763 at α = 0.05.
Result: **not supported**.

**Secondary hypothesis**: the model's recall in the top 1 % is higher than B1's (underpasses
ordered by zone rain). Model 17 %, B1
33 %; discordant points: model only
0, B1 only
1; one-sided exact McNemar test
p = 1.000; paired 95 % bootstrap interval of the difference
-50 to +0 percentage points. Result:
**not supported**. A tie was expected and recorded before the
freeze (PREREGISTRATION §3b): with OSM class defaults for every underpass, the model and B1 rank
the same underpasses by the same rain.

**Interpretation (written after the run; nothing above was changed).** Neither hypothesis is
supported, and the evidence does not show that the hydraulic ranking beats chance or the
engineer's rule on this event. What the six points show:

* **The one point the model finds, it finds early, but on a neighbouring link.** A candidate link
  of IST02 (İncirli, Bahçelievler) is the model's 9th link out of 51,865; B1 reaches one only at
  rank 96. This is why the model leads at 20 and 50 links (1 of 6 against none) and B1 leads at
  519. The rank-9 link is `w1510748507-0`, a 12 m underpass link named İncirli Caddesi within the
  75 m radius; the link nearest the point, `w875501178-0` (the one identified in SOURCES.md), ranks
  83. Scored on the nearest link only (`A_model.nearest_link` in the JSON), the model's recall@20
  is **0 %** (top 1 %: 17 %; B1 0 % and 33 %) ([ERRATA](ERRATA.md) E2).
* **B1's extra hit is an underpass the model leaves dry.** IST01 (Zincirlikuyu) is the only
  discordant point. B1 reaches its underpass link at rank 283; the model gives that link no
  exceedance under the zone rain, so it falls back to the depth tie-breaker (rank 8,597; the
  point's best candidate link is at rank 4,095). Every underpass has the same
  default depth and pump capacity, and the reports blame a blocked drain there, which the model
  cannot know.
* **The three street points cannot be found by this model.** As recorded before the freeze, no
  street link exceeds the car threshold under any preregistered rain, so recall on streets is 0 for
  the model and for B1 alike. Finding them needs kerb, inlet and drain-capacity data.
* **One underpass point is not an underpass in the network.** IST03 (Mahmutbey) has no
  underpass-tagged link within its 150 m radius in OSM as it was on 12 October, only one sag and
  street links; neither ranking can place it among the underpasses.
* **The top 1 % is ordered by rain zone.** 278 of the model's 519 top-1 % links have
  `P_exceed` = 0 and are ordered only by the depth tie-breaker (`model_top_p_zero` in the JSON);
  as expected before the freeze (PREREGISTRATION §3b), the zone peak rain drives the ranking.
* **The random baseline is not low here.** Each point has 9 to 33 candidate links, so a random top
  1 % hits about one point in five (B0 21 %). One hit out of six is below that.
* **The OSM tunnel/bridge correction matters (test C).** Without it IST02 drops out of the top 20.
* **Sensitivity runs move the top-1 % recall between 0 % and 33 %**, the upper value being B1's
  (pump failure, peak share 0.45). They are secondary and were not used to choose anything.

The measured result therefore supports the parts of ResiRoute that do not depend on the ranking
(vehicle classes, coverage, approval and dissemination) no more and no less than before, and it
says that underpass ranking needs İSKİ's inventory (depths, pumps, drain records) before it can
claim more than B1. The markdown report `docs/validation/istanbul-oct2026.md` prints `None` under
test C because of a display bug in `to_markdown`; the JSON holds the values shown here. The code is
frozen, so the bug is left in place and recorded here instead.

**Missed points.** 5 of 6, all with the same reason code `not_low_point` (ERRATA E9). For IST01
and IST03 the code text is inaccurate: IST01 has an underpass link the model leaves dry, and IST03 has no underpass
link in OSM (see the interpretation above). In detail: IST01 Zincirlikuyu alt geçidi (Nispetiye Cad.–Barbaros Bulvarı bağlantısı, Beşiktaş) (underpass): not a modelled low point (local drain blockage not represented); IST03 Mahmutbey Cad. alt geçidi, Eski Edirne Asfaltı altı (Selçuklu Bulvarı başı, Malkoçoğlu, Sultangazi) (underpass): not a modelled low point (local drain blockage not represented); IST04 Azerbaycan Caddesi, AVM önü (Ayazağa, Sarıyer) (street): not a modelled low point (local drain blockage not represented); IST05 Dereboyu Caddesi (Maslak/Ayazağa, Sarıyer) (street): not a modelled low point (local drain blockage not represented); IST07 Şile Otoyolu, Nevzat Demir Tesisleri önü (Ümraniye) (street): not a modelled low point (local drain blockage not represented).

**Sensitivity (secondary; recall@20, then recall in the top 1 %).** pump failure: 0 %, 33 %; peak rule profile: 0 %, 0 %; peak share 0.3: 17 %, 17 %; peak share 0.45: 0 %, 33 %; dry soil: 0 %, 17 %; zoning district mean: 17 %, 17 %.

### B. Decision: does the forecast plan hold up on the event? (model consistency)

Status: ok. The forecast is one ECMWF IFS 0.25° run issued
2026-10-13T00:00:00+00:00, before the cut-off (issue time verified on every row:
yes). Using only that forecast, the scenario is
T005-D180-uniform-working-wet (nearest IDF return period, stepped up one level under uncertainty); the ambulance moves are
T-H-n10612631170-1→n350187760, T-H-n1226555941-1→n457310283, T-H-n13006734570-1→n611256231. Scored on the passability the model computes from the measured gauge rain
(hindcast), ambulance coverage goes from 96.6 % to
98.3 % (+1.7 percentage points). This checks that a plan made
from the forecast still helps once the real rain is known; it is not a test against observed road
closures, which are not available. Teams are synthetic.

**What this test is and is not (added after the run).** Test B compares the model with itself:
the plan is made on the model driven by the forecast and scored on the model driven by the gauge
peaks. It is not a measured outcome. Three further limits:

* **The forecast missed the storm.** The ECMWF run gave 3-hour peaks of 6.7–14.4 mm per zone, a
  2-year storm in all 30 zones (`forecast_return_period_by_zone`), against gauge-derived peaks of
  31–102 mm (Beykoz 102.4 mm). The plan was therefore made for T005, the 2-year match stepped up
  one level, not for the event that happened.
* **Hospitals only.** Every critical facility in the Istanbul network is an OSM hospital (408,
  weight 3, a documented assumption); there are no dialysis centres, care homes, maternity units,
  schools or population cells.
* **Synthetic stations at hospitals.** Each district's ambulance station is placed at its first
  hospital, so the 8-minute coverage largely measures ambulances parked at hospitals reaching
  hospitals. A baseline of 96.6 % is high for that reason, and +1.7 points is small.

### C. Sensitivity to the OSM tunnel/bridge correction

Status: ok. recall@20 with the OSM tunnel/bridge correction
17 %, without 0 %
(+17 percentage points). The network is built with Copernicus GLO-30, so the preregistration
sets `dem_available: true` and the test runs.

### D. Sensitivity of the recommendation

On the hindcast-model passability, 4 perturbed runs: identical recommendation in
50 %, first move stable in 75 %, mean
Jaccard 0.60. Unstable cases: threshold x0.8, threshold x1.2.

### E. Transfer

not_run_synthetic_only: the wildfire transfer is part of the synthetic replay below.

### Limits of the measured test

* **n = 6 points.** With so few flooded points one hit moves recall by about 17 points; the
  bootstrap interval is wide and the result is a small-sample pilot, not a skill score.
* **News-report bias.** Points come from official statements and news reports; prominent, central
  and daytime locations are more likely to be reported. Unreported flooding cannot count as a hit.
  One point (IST05) is a pedestrian incident (a pedestrian slipped, fell and could not get out of
  the water on the road), not a report of a road closed to vehicles (ERRATA E5).
* **AI-checked points.** The archived-source and OSM checks of the six points were delegated to an
  AI assistant (Claude), as `verified_by` records; a hand review by the team is still outstanding
  (ERRATA E6).
* **Network extent.** The network is a bounding box (lon 28.50–29.45 E, lat 40.80–41.32 N), not
  the whole province: Silivri and most of Çatalca and Şile are outside it (ERRATA E10).
* **Uncalibrated hydrology.** Drainage capacities, pumps, IDF coefficients and runoff parameters
  are proposal defaults, not calibrated for Istanbul (DATA_AND_LIMITATIONS §6).
* **OSM default attributes.** The network is OpenStreetMap; hydrological attributes (low points,
  catchments, drains) are defaults derived from OSM tags until municipal records are available.
* **Synthetic teams.** Team rosters and staging points for tests B and D are synthetic.
* **Assumed peak share.** Gauges report event totals only; the wettest 3 h are taken as a fixed
  0.38 of each total (assumption, PREREGISTRATION §4). The sensitivity runs with shares 0.30 and
  0.45 and with the ERA5 reanalysis profile (simulated, about 25 km, which smooths convective
  peaks) bound this. The rationale in PREREGISTRATION §4 is wrong: the SCS Type II curve puts
  about 0.59, not 0.40, of a 24 h depth in its wettest 3 h, and the MGM "104 mm in 3 h" has no
  source (ERRATA E1). The true share was therefore likely higher than 0.38, which biases the model
  towards under-prediction.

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
| B. Decision | Would a decision based only on the synthetic 13 October forecast have helped? | critical access protected | +21.5 points (78.5 % → 100 %), scored on the matched 25-year flood-only replay |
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

Using only the synthetic 13 October forecast (not the real ECMWF run), live selection picks the
nearest scenario (`T005-D180-north_convective-working-wet`, RMSE 2.8 mm), flags the infrared observation as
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
