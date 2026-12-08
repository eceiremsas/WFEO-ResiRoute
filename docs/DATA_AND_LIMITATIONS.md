# Data sources, provenance and limitations

## 1. Operational data sources (by plug-in)

| Plug-in | Source | Resolution / latency | Parser in this repository |
|---|---|---|---|
| Flood | EUMETSAT H SAF H60B, H90; MTG Lightning Imager; ECMWF open ensemble | ~4–5 km, 15–30 min | scenario selection from district accumulations |
| Wildfire | LSA SAF Meteosat FRP; NASA FIRMS | 3 km / 15 min; 1 km / 10 min (MTG trial) | `parse_firms_csv` |
| Landslide | NASA LHASA v2 | 1 km, ≥ 5 h | grid cells |
| Earthquake | AFAD event service, ShakeMap, bridge inventory | minutes | `parse_afad_events` |
| Field reports | drivers, 112, crews | minutes | `parse_field_reports` |
| Post-event | Copernicus GFM, NASA OPERA DSWx, NASA Black Marble | hours | link sets |
| Road network | OpenStreetMap (ODbL) | — | `network_from_osmnx_graph` |

## 2. What is synthetic in the demonstration

| Item | Where | Why |
|---|---|---|
| Road network, hydrological attributes | `network/demo.py` | offline, deterministic, testable demonstration |
| Facilities, stations, teams, staging points | `network/demo.py` | proposal: team positions are synthetic |
| 3-hour rainfall replay and 13 Oct forecast | `demo_data.py` | short-duration fields not bundled |
| Flooded-point list (16) | `validation/suite.py` | stand-in for the news-compiled list |
| Field reports, hotspots, landslide cells | `demo_data.py` | demonstration of plug-ins |
| Fare-card taps | `wallet/synthetic.py` | proposal: card taps are synthetic |

The reported Beykoz daily total (277.1 mm, İBB, 14 Oct 2026) is cited as context only. District
names are used for orientation; the lattice does not reproduce real streets.

The synthetic team positions are not optimised (two teams share a station), so part of the
relocation gain reflects the initial layout, not only the hazard.

## 3. Measured data: Istanbul, 13–15 October 2026

The measured validation ([VALIDATION.md](VALIDATION.md#measured-istanbul-1315-october-2026),
[PREREGISTRATION.md](PREREGISTRATION.md)) uses the data set `istanbul-oct2026` in
`src/resiroute/data/istanbul/`. Every source, quote, archive link and access date is listed in
[`SOURCES.md`](../src/resiroute/data/istanbul/SOURCES.md).

| Input | Label | File | Source |
|---|---|---|---|
| Event totals of 30 AKOM rain gauges, one stated accumulation period (13 Oct 00:00 – 15 Oct 07:30 TRT) | **measured** | `rain_stations.csv` | İBB AKOM release as quoted by Anadolu Ajansı; coordinates from İBB open data or OpenStreetMap (basis noted per row) |
| Hourly profile at each gauge, used only for the share of the total in the wettest 3 h | **simulated** | `rain_profile_hourly.csv` | ECMWF ERA5 reanalysis (about 25 km) via the Open-Meteo Historical Weather API |
| Day-ahead forecast for test B | **simulated** | `forecast_day1_hourly.csv` | One ECMWF IFS 0.25° run issued 2026-10-13 00:00 UTC (before the 12:00 UTC cut-off), via the Open-Meteo Single Runs API; `issued_at` on every row |
| Road network | **OpenStreetMap** (ODbL), real geometry | network data set | loaded through `resiroute.network.datasets`; see the network documentation for extraction, attributes and fingerprint |
| Flooded road points (7) | **reported** | `flooded_points.geojson` | Official statements and news reports; each point to be checked by hand against an archived source before the freeze (`verified_by`; the loader rejects PENDING) |
| Preregistration | fixed protocol | `preregistration.json` | Canonical JSON; its SHA-256 is embedded in the report |

The network is documented with its loader, not here; this section only states how it is labelled.

## 4. What is still synthetic or assumed in the measured validation

| Item | Label | Consequence |
|---|---|---|
| Ambulance teams and staging points (tests B and D) | **synthetic** | Coverage gains show how the decision rule behaves, not the gain for the real 112 fleet. |
| Hydrological attributes of OSM links (low points, catchments, drainage) | **default** (derived from OSM tags) | Not calibrated against İSKİ inventories; see §6. |
| Peak share of each gauge total | **simulated** (ERA5) | Reanalysis smooths convective peaks (shares 0.16–0.23); fixed shares 0.3, 0.5, 0.7 are sensitivity runs. |
| IDF curve, drainage capacity, runoff parameters | proposal defaults | See §6. |
| DEM for the network and test C | **measured** surface model (Copernicus GLO-30) | GLO-30 includes buildings; some DEM-derived sags may be artefacts of dense blocks. Test C runs (`dem_available: true`). |
| Test E (transfer) | **synthetic** only | Reported by the synthetic replay. |

## 5. Known limits (proposal, section 12)

* The system recommends and never commands; every decision is human-approved and logged.
* Under uncertainty a link counts as closed; the system never says "safe".
* Measured, simulated, synthetic and estimated values are labelled separately in every output.
  Every hazard plug-in takes the provenance of its input as a constructor argument; plug-ins
  whose input can be synthetic default to `synthetic`, so a real feed must be declared
  `measured` explicitly. The demonstration service labels all of its inputs `synthetic`.
* The ambulance threshold rests on one manufacturer's manual; the Turkish fleet mix could not be
  found, so the conservative value is used.
* The accuracy of fill-and-spill at underpasses has not been measured in the literature; test A
  measures it.
* Radar satellites cannot see water in dense urban areas or underpasses; Black Marble cannot see
  a single building's power status.
* Infrared satellite rainfall can underestimate short convective bursts; it selects a scenario
  instead of providing millimetres.
* The flooded-point list compiled from news may be biased toward prominent and central places;
  the underpass inventory is prepared independently of it. The measured list has only 7 points,
  so its bootstrap interval is wide.

## 6. Parameters requiring calibration before operational use

IDF coefficients (MGM), fragility curves (bridge inventory), civil-congestion factor (traffic
counts), emission factors (official national factors), drainage capacities and pump inventory
(municipality), staging points and team rosters (112 / AFAD).

## 5. Istanbul network (istanbul-oct2026)

`load_dataset("istanbul-oct2026")` loads the real road network shipped in
`src/resiroute/data/istanbul/` (two gzip shards, `metadata.json`). It is rebuilt with
`scripts/build_istanbul_network.py` (OSM via Overpass, Copernicus GLO-30 DEM); identical inputs
give identical bytes. `metadata.json` records the shard hashes, the SHA-256 pinned by the
preregistration and every default or simulated attribute.

* **Area and roads (measured, OSM state of 2026-10-12T00:00Z):** the OSM data as it was the day
  before the 13–15 Oct 2026 event (Overpass attic query, `--osm-date`), so that edits made after
  the flood news cannot shape the network. Lon 28.50–29.45, lat 40.80–41.32,
  restricted to the 38 Istanbul districts in that box (Kocaeli parts dropped). Motorway to
  tertiary plus `_link` roads, and every drivable way tagged as a tunnel, building passage,
  covered or below ground (underpasses of any class). 37,780 nodes, 51,865 links; 97.4 % of the
  nodes lie in the largest connected component (isolated underpasses of minor roads remain).
* **Hydrology:** 874 underpasses from OSM tags (inventory geometry); building passages and links
  of road tunnels longer than 300 m are ordinary street links, not underpasses (assumption: they
  have their own drainage and are not pumped underpass sumps). 4,061 sags and 1,129 torrent links
  derived from the DEM (simulated); 734 street links next to waterway bridges carry
  the bridge-dam DEM artefact. Catchment, curve number, drainage capacity, pond area and pumps
  are class defaults (assumption), not municipal records; all underpasses count as pumped.
* **DEM caveat:** GLO-30 is a surface model; a 3×3 minimum filter suppresses buildings, but sags
  in dense blocks can still be artefacts and small underpasses are invisible to it.
* **Facilities and teams:** 408 OSM hospitals and 106 OSM fire stations (locations measured;
  facilities carry `source="osm:<type>/<id>"`). Ambulance stations (one per district, at a
  hospital), all teams and staging points are synthetic. Hospitals are the only demand points;
  Adalar has no modelled roads, so its hospitals snap to the mainland.
* **Independence:** the network is derived from OSM and the DEM only; the flooded-point list was
  not used.
