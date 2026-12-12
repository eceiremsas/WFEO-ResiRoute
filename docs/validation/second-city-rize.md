# Second-city transfer test: Rize (smoke test, not a validation)

Produced by `python scripts/second_city_rize.py` on 2026-12-12T09:29:46Z. Raw output:
[second-city-rize.json](second-city-rize.json).

**Question.** Can the unchanged engine be pointed at a second city with only a place name, and how
long does it take? **Answer.** Yes; no code was changed. On one laptop the whole chain took
**286.85 s**: OSM import 285.13 s, flood Monte Carlo
(400 draws) 1.32 s, status for eight vehicle classes
0.39 s (hardware- and network-dependent).

**Network.** Merkez, Rize, Türkiye: 3,328 nodes, 4,004 links
(street 3992, underpass 12). © OpenStreetMap contributors (ODbL).

**Storm.** 50-year, 180-minute
design storm (76.4 mm), spatially uniform, pumps working, wet soil
(T050-D180-uniform-working-wet), with the package's illustrative rainfall curve. The depths are simulated
with class-default drainage and no DEM, so the counts below show that the chain runs; **they are
not a flood map of Rize.** Without a DEM no street is a sag, so only the OSM underpasses collect
water; on them the classes already part ways (the 4x2 ambulance is "closed" where a large SUV is
"likely closed").

| Vehicle class | Closed | Likely closed | No known obstruction |
|---|---:|---:|---:|
| car | 2 | 10 | 3992 |
| large_car | 0 | 12 | 3992 |
| large_suv | 0 | 12 | 3992 |
| ambulance_2x4 | 12 | 0 | 3992 |
| ambulance_4x4 | 0 | 12 | 3992 |
| fire_high_water | 0 | 12 | 3992 |
| bus | 2 | 10 | 3992 |
| pedestrian | 0 | 12 | 3992 |

**Not done in this test** (each is set-up work of the transfer, FEASIBILITY §7):

- rainfall calibration for Rize (illustrative IDF)
- DEM sags and torrent roads (no DEM step in the OSMnx importer)
- underpass, drainage and pump inventory (class defaults)
- facilities, population and ambulance stations, so no coverage or moves
