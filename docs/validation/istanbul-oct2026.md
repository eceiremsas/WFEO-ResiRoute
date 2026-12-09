# ResiRoute measured validation: istanbul-oct2026

> Data labels: gauge totals measured (AKOM); peak share fixed at 0.38 for every gauge (assumption); flooded points from official statements and news reports; road network measured; teams synthetic
> Preregistration SHA-256: `9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b` — **frozen**

## A. Model

6 reported flooded points, 51865 modelled links, scenario `T010-D180-uniform-working-wet`.

| Cut-off | k | Model | B0 random | B1 underpass + rain |
|---|---|---|---|---|
| top 20 | 20 | 17% | 1% | 0% |
| top 50 | 50 | 17% | 2% | 0% |
| top 100 | 100 | 17% | 4% | 17% |
| top 1% | 519 | 17% | 21% | 33% |
| top 5% | 2594 | 33% | 67% | 67% |

recall@20 = 17% (95 % bootstrap interval 0%–50%).


**Hypothesis** (recall in the top 1% of modelled links (k = 519)): model 17% vs B0_random 21.0%, difference -4% — **not supported** (rule `exact_one_sided`, alpha 0.05).

One-sided p = 0.7627 (exact one-sided Poisson-binomial test: P(at least this many hits) when each point is hit with its own B0 probability).

**Secondary hypothesis 1** (recall in the top 1% of modelled links (k = 519)): model 17% vs B1_underpass_rain 33.3%, difference -17% (paired 95 % interval -50% to +0%) — **not supported** (rule `mcnemar_one_sided`, alpha 0.05).

One-sided p = 1.0000 (exact one-sided McNemar (sign) test on discordant points).

Discordant points: model hit and B1 miss 0, B1 hit and model miss 1.

Median first-hit rank (secondary): model 3708, B1 1823; one-sided p = 1.000 (exact paired permutation (2^6 patterns); points without a modelled candidate rank 51866).

Recall by point kind (top 20 / top 1%):

| Kind | n | Model | B0 random | B1 underpass + rain |
|---|---|---|---|---|
| street | 3 | 0% / 0% | 1% / 14% | 0% / 0% |
| underpass | 3 | 33% / 33% | 1% / 28% | 0% / 67% |

### Plausibility diagnostics (computed without the flooded points)

Top 1% = 519 of 51865 links; 278 of the model's top links have P_exceed = 0 (ordered by the depth tie-breaker); overlap with B1 249 links (Jaccard 0.32).

| Kind | Links | P > 0 | P >= 0.5 | Model top | B1 top |
|---|---|---|---|---|---|
| sag | 4061 | 0 | 0 | 73 | 0 |
| street | 45801 | 0 | 0 | 0 | 0 |
| torrent | 1129 | 0 | 0 | 197 | 0 |
| underpass | 874 | 241 | 7 | 249 | 519 |
| all | 51865 | 241 | 7 | 519 | 519 |

### Missed points

- IST01 Zincirlikuyu alt geçidi (Nispetiye Cad.–Barbaros Bulvarı bağlantısı, Beşiktaş) (underpass): not a modelled low point (local drain blockage not represented)
- IST03 Mahmutbey Cad. alt geçidi, Eski Edirne Asfaltı altı (Selçuklu Bulvarı başı, Malkoçoğlu, Sultangazi) (underpass): not a modelled low point (local drain blockage not represented)
- IST04 Azerbaycan Caddesi, AVM önü (Ayazağa, Sarıyer) (street): not a modelled low point (local drain blockage not represented)
- IST05 Dereboyu Caddesi (Maslak/Ayazağa, Sarıyer) (street): not a modelled low point (local drain blockage not represented)
- IST07 Şile Otoyolu, Nevzat Demir Tesisleri önü (Ümraniye) (street): not a modelled low point (local drain blockage not represented)

### Points (snapping rule `point_precision`)

| Point | Kind | Radius (m) | Candidates | Candidate kinds | First rank | Nearest link rank: model / B1 |
|---|---|---|---|---|---|---|
| IST01 | underpass | 150.0 | 33 | sag 6, street 26, underpass 1 | 4095 | 8597 / 283 |
| IST02 | underpass | 75.0 | 31 | sag 4, street 25, underpass 2 | 9 | 83 / 160 |
| IST03 | underpass | 150.0 | 33 | sag 1, street 32 | 2360 | 2362 / 18680 |
| IST04 | street | 250.0 | 21 | sag 5, street 16 | 3322 | 7601 / 2696 |
| IST05 | street | 250.0 | 16 | sag 1, street 15 | 5943 | 36063 / 14540 |
| IST07 | street | 250.0 | 9 | sag 2, street 7 | 4528 | 40478 / 3795 |

Nearest-link recall (secondary): top 1% 17% (B1 33%), top 5% 33% (B1 33%).

### Sensitivity (secondary)

| Run | recall@k0 | recall in top 1% |
|---|---|---|
| drainage=pump_failure | 0% | 33% |
| soil=dry | 0% | 17% |
| peak_share=0.3 | 17% | 17% |
| peak_share=0.45 | 0% | 33% |
| peak_rule=profile | 0% | 0% |
| zoning=district_mean | 17% | 17% |

## B. Decision: forecast plan vs hindcast-model plan (model consistency)

> forecast plan vs hindcast-model plan (model consistency): the reference passability is the model driven by the gauge peaks, not observed road closures.

- Forecast scenario: `T005-D180-uniform-working-wet`
- Moves: T-H-n10612631170-1→n350187760, T-H-n1226555941-1→n457310283, T-H-n13006734570-1→n611256231
- Coverage on hindcast-model passability: 96.6% → 98.3% (+1.7%)

## C. Sensitivity to the OSM tunnel/bridge correction

- None

## D. Sensitivity of the recommendation

- identical recommendation share 50%, mean Jaccard 0.60

## E. Transfer

- not_run_synthetic_only

## Notes

- rain_peak_measured.csv: not present and not preregistered
- AKOM-CRS and AKOM-CTL have identical coordinates; merged into rainfall zone AKOM-CRS+AKOM-CTL (rainfall = mean of their peaks)
