# Validation

Validation follows section 10 of the proposal. Reproduce with:

```bash
resiroute validate --out outputs   # writes outputs/validation.md and outputs/validation.json
```

The same report is served at `GET /api/validation` (JSON) and `GET /api/validation.md`.

> Data labels: synthetic demonstration network, synthetic rainfall replay and flooded-point list;
> thresholds and methods as in the proposal. The results demonstrate that the method and its
> tests run end to end; they are not a measured skill score for Istanbul.

## Summary

| Test | Question | Metric | Result |
|---|---|---|---|
| A. Model | Does the model find the points that actually flooded? | recall@20 of 16 flooded points | 50 % (8/16) |
| B. Decision | Would a decision based only on the 13 October forecast have helped? | critical access protected | +21.5 points (78.5 % → 100 %) |
| C. DEM correction | Does the OSM tunnel/bridge correction help? | recall@20 with vs without | 50 % vs 44 % (Δ +6 points) |
| D. Sensitivity | Are recommendations robust to weights ±50 % and thresholds ±20 %? | identical recommendation share | 88 %; first move stable in 100 %; mean Jaccard 0.93 |
| E. Transfer | Does the same engine run a second hazard? | links closed + likely closed; runtime | wildfire: 1 + 13 (car), 2 team moves, 0.02 s |

## A. Model — flooded points

The 16 flooded points (7 underpasses, 6 sags, 3 ordinary streets) are compared with the 20 links
of highest simulated median depth in the selected scenario. Every miss carries a reason code:

| Link | Type | Reason |
|---|---|---|
| L0103h, L0201v, L0202v | underpass | simulated depth below the ranking cut-off |
| L0410v, L0812h | sag | simulated depth below the ranking cut-off |
| L0409h, L0410h, L0411h | street | not a modelled low point; local drain blockage is not represented |

Ordinary streets are a structural limit of a low-point model: they can only be reached through
field reports (field-report plug-in) or post-event imagery.

## B. Decision — forecast only

Using only the 13 October forecast, live selection picks the nearest scenario
(`T005-D180-north_convective-working-wet`, RMSE 2.8 mm), flags the infrared observation as
uncertain and steps up to `T010-D180-north_convective-working-wet`. The relocation chosen there
(T-UMR-2 → n0909, T-CKM-1 → n0310, T-USK-1 → n0901) is then evaluated against the event scenario:
ambulance coverage rises from 78.5 % to 100 %.

## C. DEM correction

Without the correction an underpass is smeared over four 30 m DEM cells and links upstream of
bridges see a spurious dam. Recall improves from 44 % to 50 % with the correction.

## D. Sensitivity

One-at-a-time perturbation of each facility weight (× 0.5, × 1.5) and of the coverage threshold
(× 0.8, × 1.2). The plan changes only when the coverage threshold itself changes, which is
expected; the first and most valuable move is the same in every case.

## E. Transfer to wildfire

A synthetic six-point fire front (one low-confidence detection ignored) is passed through the
wildfire plug-in and the unchanged engine, producing closures and two relocation moves in 0.02 s.
