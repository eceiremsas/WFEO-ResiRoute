# ResiRoute measured validation: istanbul-oct2026 — POST-HOC (after the frozen run, not preregistered)

> **Post-hoc analysis, run after the frozen preregistered run and not preregistered. Same frozen inputs (network fingerprint and input SHA-256 verified) and the same preregistered settings; new model code from the v1.3 improvement round. Hydrology: 5-minute storage routing of the hyetograph, corrected sag/street class defaults, kerb gutter flow on streets read at the wheel track, wider Monte Carlo, scenario library to T500. Vehicles: ARR envelope with the flow-hazard floor in the engine; likely-closed thresholds 0.10 (civilian) and 0.05 (emergency). Transport: emergency vehicles never use a link with P >= 0.3 and pay P x 900 s below it, storm rain speeds, person-weighted demand, a move must add at least one point of coverage, counterfactual plans for test B and seeded weight perturbations for test D. The changes follow the engineering jury report and physical reasoning; no parameter was tuned against the flooded points, and the result is published whatever it shows. An earlier post-hoc run on the hydraulics changes alone (commit 907ac90) is kept in the git history. The frozen run remains the result of record (reproducible at tag v1.2.0).**

> Ön kayıtlı dondurulmuş çalıştırmadan sonra yapılan, ön kayda bağlı olmayan (post-hoc) analiz. Aynı dondurulmuş girdiler ve ayarlar, v1.3 iyileştirme turunun yeni model kodu (hidroloji, araç eşikleri ve ulaşım; ayrıntı İngilizce metinde). Hiçbir parametre su basan noktalara göre ayarlanmadı; sonuç ne olursa olsun yayımlanır. Kayıt sonucu dondurulmuş çalıştırmadır (v1.2.0 etiketinde yeniden üretilebilir).

## Frozen run vs post-hoc rerun

| Metric | Frozen (v1.2.0) | Post-hoc | B0 random (post-hoc) | B1 underpass + rain (post-hoc) |
|---|---|---|---|---|
| recall top 100 | 17% | 0% | - | 17% |
| recall top 20 | 17% | 0% | - | 0% |
| recall top 50 | 17% | 0% | - | 0% |
| recall top 1% | 17% | 17% | 21% | 33% |
| recall top 5% | 33% | 83% | 67% | 67% |
| primary (vs B0, top 1 %): p one-sided | 0.7627 (not supported) | 0.7627 (not supported) | | |
| secondary (vs B1, top 1 %): p one-sided | 1.0000 (not supported) | 1.0000 (not supported) | | |
| median first-hit rank (model / B1) | 3708 / 1823 | 1568 / 1823 | | |
| links with P > 0 | 241 | 6342 | | |
| links with P >= 0.5 | 7 | 964 | | |
| top 1 % links with P = 0 | 278 | 0 | | |
| test B coverage (no move -> moves) | 97% -> 98% | 92% -> 92% | | |
| test C recall@20 with / without correction | 17% / 0% | 0% / 0% | | |
| test D identical share | 50% | 57% | | |

First candidate rank per point (lower is better):

| Point | Frozen | Post-hoc |
|---|---|---|
| IST01 | 4095 | 1046 |
| IST02 | 9 | 127 |
| IST03 | 2360 | 2091 |
| IST04 | 3322 | 2374 |
| IST05 | 5943 | 834 |
| IST07 | 4528 | 3571 |

Post-hoc run time: 274 s (whole analysis, tests A-D).

---

## Full post-hoc report


> Data labels: gauge totals measured (AKOM); peak share fixed at 0.38 for every gauge (assumption); flooded points from official statements and news reports; road network measured; teams synthetic
> Preregistration SHA-256: `9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b` — **POST-HOC (after the frozen run, not preregistered)**

## A. Model

6 reported flooded points, 51865 modelled links, scenario `T010-D180-uniform-working-wet`.

| Cut-off | k | Model | B0 random | B1 underpass + rain |
|---|---|---|---|---|
| top 20 | 20 | 0% | 1% | 0% |
| top 50 | 50 | 0% | 2% | 0% |
| top 100 | 100 | 0% | 4% | 17% |
| top 1% | 519 | 17% | 21% | 33% |
| top 5% | 2594 | 83% | 67% | 67% |

recall@20 = 0% (95 % bootstrap interval 0%–0%).


**Hypothesis** (recall in the top 1% of modelled links (k = 519)): model 17% vs B0_random 21.0%, difference -4% — **not supported** (rule `exact_one_sided`, alpha 0.05).

One-sided p = 0.7627 (exact one-sided Poisson-binomial test: P(at least this many hits) when each point is hit with its own B0 probability).

**Secondary hypothesis 1** (recall in the top 1% of modelled links (k = 519)): model 17% vs B1_underpass_rain 33.3%, difference -17% (paired 95 % interval -50% to +0%) — **not supported** (rule `mcnemar_one_sided`, alpha 0.05).

One-sided p = 1.0000 (exact one-sided McNemar (sign) test on discordant points).

Discordant points: model hit and B1 miss 0, B1 hit and model miss 1.

Median first-hit rank (secondary): model 1568, B1 1823; one-sided p = 0.375 (exact paired permutation (2^6 patterns); points without a modelled candidate rank 51866).

Recall by point kind (top 20 / top 1%):

| Kind | n | Model | B0 random | B1 underpass + rain |
|---|---|---|---|---|
| street | 3 | 0% / 0% | 1% / 14% | 0% / 0% |
| underpass | 3 | 0% / 33% | 1% / 28% | 0% / 67% |

### Plausibility diagnostics (computed without the flooded points)

Top 1% = 519 of 51865 links; 0 of the model's top links have P_exceed = 0 (ordered by the depth tie-breaker); overlap with B1 212 links (Jaccard 0.26).

| Kind | Links | P > 0 | P >= 0.5 | Model top | B1 top |
|---|---|---|---|---|---|
| sag | 4061 | 4061 | 686 | 304 | 0 |
| street | 45801 | 557 | 0 | 0 | 0 |
| torrent | 1129 | 850 | 26 | 3 | 0 |
| underpass | 874 | 874 | 252 | 212 | 519 |
| all | 51865 | 6342 | 964 | 519 | 519 |

### Missed points

- IST01 Zincirlikuyu alt geçidi (Nispetiye Cad.–Barbaros Bulvarı bağlantısı, Beşiktaş) (underpass): simulated depth below ranking cut-off
- IST02 İncirli Köprüsü altındaki yol (İncirli Kavşağı, D-100 altı, Bahçelievler) (underpass): simulated depth below ranking cut-off
- IST03 Mahmutbey Cad. alt geçidi, Eski Edirne Asfaltı altı (Selçuklu Bulvarı başı, Malkoçoğlu, Sultangazi) (underpass): simulated depth below ranking cut-off
- IST04 Azerbaycan Caddesi, AVM önü (Ayazağa, Sarıyer) (street): simulated depth below ranking cut-off
- IST05 Dereboyu Caddesi (Maslak/Ayazağa, Sarıyer) (street): simulated depth below ranking cut-off
- IST07 Şile Otoyolu, Nevzat Demir Tesisleri önü (Ümraniye) (street): simulated depth below ranking cut-off

### Points (snapping rule `point_precision`)

| Point | Kind | Radius (m) | Candidates | Candidate kinds | First rank | Nearest link rank: model / B1 |
|---|---|---|---|---|---|---|
| IST01 | underpass | 150.0 | 33 | sag 6, street 26, underpass 1 | 1046 | 1046 / 283 |
| IST02 | underpass | 75.0 | 31 | sag 4, street 25, underpass 2 | 127 | 127 / 160 |
| IST03 | underpass | 150.0 | 33 | sag 1, street 32 | 2091 | 15845 / 18680 |
| IST04 | street | 250.0 | 21 | sag 5, street 16 | 2374 | 2374 / 2696 |
| IST05 | street | 250.0 | 16 | sag 1, street 15 | 834 | 35528 / 14540 |
| IST07 | street | 250.0 | 9 | sag 2, street 7 | 3571 | 3660 / 3795 |

Nearest-link recall (secondary): top 1% 17% (B1 33%), top 5% 50% (B1 33%).

### Sensitivity (secondary)

| Run | recall@k0 | recall in top 1% |
|---|---|---|
| drainage=pump_failure | 0% | 33% |
| soil=dry | 0% | 17% |
| peak_share=0.3 | 0% | 17% |
| peak_share=0.45 | 0% | 17% |
| peak_rule=profile | 0% | 17% |
| zoning=district_mean | 0% | 17% |

## B. Decision: forecast plan vs hindcast-model plan (model consistency)

> forecast plan vs hindcast-model plan (model consistency): the reference passability is the model driven by the gauge peaks, not observed road closures.

- Forecast scenario: `T005-D180-uniform-working-wet`
- Moves: none
- Coverage on hindcast-model passability: 92.4% → 92.4% (+0.0%)

## C. Sensitivity to the OSM tunnel/bridge correction

- recall@20 with vs without: 0% vs 0%

## D. Sensitivity of the recommendation

- identical recommendation share 57%, mean Jaccard 0.57

## E. Transfer

- not_run_synthetic_only

## Notes

- rain_peak_measured.csv: not preregistered and not present
- POST-HOC: code fingerprint 8eeba0446d7bc00ca64b6611df16c883180294a85cbf934fad7e137bbc24031c differs from the preregistered 0805d0ab9898c4b5871141e3afb399e4f5551cd5ac9019efc22ecc207c26a420 (check bypassed explicitly by scripts/posthoc_istanbul.py)
- AKOM-CRS and AKOM-CTL have identical coordinates; merged into rainfall zone AKOM-CRS+AKOM-CTL (rainfall = mean of their peaks)
