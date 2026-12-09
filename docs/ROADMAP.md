# Roadmap

The phases and months below are the pilot plan of the feasibility study
([submission/FEASIBILITY.md §2.2](submission/FEASIBILITY.md#22-phases)); the acceptance criteria
P1–P5 are defined there in §2.3. The proposed pilot partner is İBB AKOM (Istanbul Metropolitan
Municipality Disaster Coordination Centre); no partner has agreed yet.

| Phase | Months | Goal | Main work |
|---|---|---|---|
| 0. Agreement | 0–1 | Agree how the pilot runs | Memorandum with AKOM; data-sharing protocol; KVKK assessment; shadow-mode rules (no output leaves the system) |
| 1. Calibration | 1–4 | Replace illustrative coefficients; the measured October 2026 test showed the underpass ranking needs real inventory data | MGM IDF coefficients; İSKİ drainage and pump inventory; underpass geometry; 112 fleet mix and wading depths; staging points |
| 2. City network | 3–6 | Run on the citywide Istanbul network | OSM to PostGIS; catchments from the Copernicus DEM with the OSM underpass/bridge correction; OSRM/pgRouting profiles for the 8 vehicle classes |
| 3. Live feeds | 5–8 | Connect the open sources (no live feed is connected yet) | EUMETSAT H SAF H60B/H90, ECMWF open ensemble, field reports from AKOM; staleness rules tested |
| 4. Shadow operation | 7–12 | Show recommendations next to AKOM's real decisions, never published | Each significant rain event is preregistered and scored with tests A, B and D; operator feedback recorded |
| 5. Decision gate | 12 | İBB decides | Stop, extend shadow mode, or move approved outputs (CIFS to Waze for Cities, CAP to AFAD) into live use |

After the pilot: a second city and a second hazard (plug-in configuration for another city;
wildfire and earthquake plug-ins calibrated with local data).

Each phase keeps the design rules: human approval, provenance labels, no "safe" label and
conservative handling of missing data.
