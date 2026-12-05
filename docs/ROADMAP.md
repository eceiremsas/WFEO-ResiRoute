# Roadmap

| Phase | Goal | Main work |
|---|---|---|
| 1. Calibration (0–3 months) | Replace illustrative coefficients | MGM IDF curves; municipal underpass, drainage and pump inventory; 112 fleet mix and wading depths; bridge inventory for fragility |
| 2. Real network (3–6 months) | Run on the full Istanbul Asian-side network | OSM import to PostGIS; raster hydrology (sink filling, flow accumulation) to derive catchments; OSRM profiles per vehicle class |
| 3. Live feeds (6–9 months) | Connect the open sources | EUMETSAT H SAF H60B/H90, MTG Lightning Imager, ECMWF open ensemble, LSA SAF FRP, FIRMS, AFAD event service, Copernicus GFM |
| 4. Pilot (9–12 months) | Shadow operation with AFAD / 112 Istanbul | Recommendations shown next to real decisions; tests A–D repeated on each event; operator feedback on the dashboard |
| 5. Transfer | Second city and second hazard | Plug-in configuration for another city; wildfire and earthquake plug-ins calibrated with local data |

Each phase keeps the design rules: human approval, provenance labels, no "safe" label and
conservative handling of missing data.
