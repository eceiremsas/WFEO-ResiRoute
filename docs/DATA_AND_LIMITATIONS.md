# Data sources, provenance and limitations

**Provenance labels.** Every value the code produces carries one of four labels
(`resiroute.provenance.Provenance`): `measured` (observed by an instrument, satellite or verified
field report), `simulated` (produced by a model), `synthetic` (fabricated for the demonstration)
and `estimate` (derived with published factors but not measured). Tables describing input data
also use two descriptive labels: `reported` (a news or official report of an observation, such as
the flooded-point list) and `assumption` (a class default that stands in for a missing record,
as in the network's `metadata.json`). No other labels are used.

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

These are the sources each plug-in is designed to read. The parsers read files, and the
connectors are planned for pilot phase 3 ([ROADMAP.md](ROADMAP.md)). One exception, added on
2026-12-11: the ECMWF hourly rain forecast for the Istanbul gauge positions can be read live from
Open-Meteo (dashboard, Istanbul tab, on request; `resiroute live-forecast` writes it in the
forecast-file format). It is a model forecast on a 0.25° grid (about 25 km, so nearby gauges
share a value), labelled simulated, and it does not feed the engine's recommendations or the
frozen October 2026 test. İBB open data (data.ibb.gov.tr) cannot be read from the static
dashboard because it sends no CORS headers; a server-side connector is phase 3 work.

## 2. What is synthetic in the demonstration

| Item | Where | Why |
|---|---|---|
| Road network, hydrological attributes | `network/demo.py` | offline, deterministic, testable demonstration |
| Facilities (including two disability group homes), population cells, stations, teams, staging points | `network/demo.py` | proposal: team positions are synthetic |
| Spatial rainfall patterns (3 hand-set district multipliers; 288 scenarios) | `demo_data.py` | the Istanbul network uses the uniform pattern only (96 scenarios) |
| 3-hour rainfall replay and 13 Oct forecast (not the real ECMWF run) | `demo_data.py` | short-duration fields not bundled |
| Flooded-point list (16) | `validation/suite.py` | stand-in for the news-compiled list |
| Field reports, hotspots, landslide cells | `demo_data.py` | demonstration of plug-ins |
| Fare-card taps | `wallet/synthetic.py` | proposal: card taps are synthetic |

The Beykoz gauge total of 269.5 mm (AKOM 30-station release of 15 Oct 2026, accumulation period
13 Oct 00:00 – 15 Oct 07:30 TRT, about 55.5 h) is cited as context only; the 277.1 mm that İBB
published later on 15 Oct states no period (see
[`SOURCES.md`](../src/resiroute/data/istanbul/SOURCES.md#rain-gauges)). The demonstration's
"observed" 3-hour values (`OBSERVED_3H_MM_2026_10_14`, Beykoz 118 mm) are synthetic and are not
the measured data: the measured run takes 0.38 × 269.5 = 102.4 mm as Beykoz's 3-hour peak. District
names are used for orientation; the lattice does not reproduce real streets, and a "sag in
Beykoz" on the dashboard is a synthetic link labelled Beykoz. The dashboard
therefore draws it on a plain background without a basemap, credited "Road network: synthetic
lattice (not real streets)"; over real map tiles its straight streets would cross the Bosphorus
and read as a wrong map of Istanbul. Basemap tiles appear only in the measured Istanbul view,
which credits OpenStreetMap contributors for the basemap tiles and (ODbL) for the road network, and
the Copernicus GLO-30 DEM for the hydrology. Because the sags and torrent links are derived from
the DEM (adapted data), the notice the Copernicus Data Space Ecosystem collection page requires
for adapted GLO-30 data applies: "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and
© Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and
ESA; all rights reserved"
([COP-DEM collection page, "User Obligations"](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM),
read 2026-12-10; the linked licence PDF could not be read as text).

The synthetic team positions are not optimised (two teams share a station), so part of the
relocation gain reflects the initial layout, not only the hazard.

## 3. Measured data: Istanbul, 13–15 October 2026

The measured validation ([VALIDATION.md](VALIDATION.md#measured-istanbul-1315-october-2026),
[PREREGISTRATION.md](PREREGISTRATION.md)) uses the data set `istanbul-oct2026` in
`src/resiroute/data/istanbul/`. Every source, quote, archive link and access date is listed in
[`SOURCES.md`](../src/resiroute/data/istanbul/SOURCES.md). Errors found in these frozen files
after the freeze are listed in [ERRATA.md](ERRATA.md).

| Input | Label | File | Source |
|---|---|---|---|
| Event totals of 30 AKOM rain gauges, one stated accumulation period (13 Oct 00:00 – 15 Oct 07:30 TRT) | **measured** | `rain_stations.csv` | İBB AKOM release as quoted by Anadolu Ajansı; coordinates from İBB open data or OpenStreetMap (basis noted per row) |
| Hourly profile at each gauge, used only by the `profile` sensitivity run (the primary run takes 0.38 of each total as the wettest 3 h, an **assumption**, PREREGISTRATION §4) | **simulated** | `rain_profile_hourly.csv` | ECMWF ERA5 reanalysis (about 25 km) via the Open-Meteo Historical Weather API |
| Day-ahead forecast for test B | **simulated** | `forecast_day1_hourly.csv` | One ECMWF IFS 0.25° run issued 2026-10-13 00:00 UTC (before the 12:00 UTC cut-off), via the Open-Meteo Single Runs API; `issued_at` on every row. It missed the storm: 3-hour peaks of 6.7–14.4 mm per zone (a 2-year storm everywhere) against gauge-derived 31–102 mm |
| Road network | **measured** geometry (OpenStreetMap, ODbL); hydrology **simulated** (DEM) and **assumption** (class defaults) | `network-0{0,1}.json.gz`, `metadata.json` | Loaded through `resiroute.network.datasets`; see [Istanbul road network](#istanbul-road-network) below |
| Flooded road points (6: 3 underpasses, 3 streets; IST05 is a pedestrian incident) | **reported** | `flooded_points.geojson` | Official statements and news reports; before the freeze each point was checked against its archived source and against OSM by an AI assistant (Claude) at the technical lead's request, as `verified_by` records (the loader rejects PENDING). On 2026-12-11 Ece İrem ŞAŞ reviewed the six points against the same sources and OSM ([ERRATA](ERRATA.md) E5, E6) |
| Preregistration | fixed protocol | `preregistration.json` | Canonical JSON; its SHA-256 is embedded in the report |

### Istanbul road network

`load_dataset("istanbul-oct2026")` loads the real road network shipped in
`src/resiroute/data/istanbul/` (two gzip shards, `metadata.json`). It is rebuilt with
`scripts/build_istanbul_network.py` (OSM via Overpass, Copernicus GLO-30 DEM); identical inputs
give identical bytes. `metadata.json` records the shard hashes, the SHA-256 pinned by the
preregistration and every default or simulated attribute.

* **Area and roads (measured, OSM state of 2026-10-12T00:00Z):** the OSM data as it was the day
  before the 13–15 Oct 2026 event (Overpass attic query, `--osm-date`), so that edits made after
  the flood news cannot shape the network. Lon 28.50–29.45, lat 40.80–41.32,
  restricted to the 38 Istanbul districts in that box (Kocaeli parts dropped, 1,805 links).
  Istanbul has 39 districts: **Silivri** is outside the box, and so are most of Çatalca and Şile
  and the west of Büyükçekmece; the network is not the whole province. 6 of the 30 rain gauges
  (Şile, Şile Darlık, Şile İsaköy, Çatalca, Çatalca Radar Sahası, Arnavutköy Terkos Barajı) lie
  outside the box ([ERRATA](ERRATA.md) E10). Motorway to
  tertiary plus `_link` roads, and every drivable way tagged as a tunnel, building passage,
  covered or below ground (underpasses of any class). 37,780 nodes, 51,865 links; 97.4 % of the
  nodes lie in the largest connected component (isolated underpasses of minor roads remain).
* **What "measured" covers:** topology and geometry only. The frozen report's label "road network
  measured" does not extend to the hydrology below ([ERRATA](ERRATA.md) E3).
* **Hydrology:** 874 underpasses from OSM tags (inventory geometry); building passages and links
  of road tunnels longer than 300 m are ordinary street links, not underpasses (assumption: they
  have their own drainage and are not pumped underpass sumps). 4,061 sags and 1,129 torrent links
  derived from the DEM (simulated); 734 street links next to waterway bridges carry
  the bridge-dam DEM artefact. Catchment, curve number, drainage capacity, pond area and pumps
  are class defaults (assumption), not municipal records; all 874 underpasses count as pumped at
  0.15 m³/s, although İSKİ's own SCADA case study names 62 monitored underpasses on major roads.
  The flat sag and street defaults in the shards cannot hold water (ERRATA E11); since v1.3 they
  are corrected at model input (`flood/defaults.py`), and the shards and their fingerprint are
  unchanged.
* **Direction:** the shards carry no one-way data, so the routing graph is undirected and
  Istanbul travel times are optimistic. A rebuild with direction would be a new data set, not the
  frozen one.
* **DEM caveat:** GLO-30 is a surface model; a 3×3 minimum filter suppresses buildings, but sags
  in dense blocks can still be artefacts and small underpasses are invisible to it.
* **Facilities and teams:** 408 OSM hospitals and 106 OSM fire stations (locations measured;
  facilities carry `source="osm:<type>/<id>"`). Ambulance stations (one per district, at a
  hospital), all teams and staging points are synthetic. Hospitals are the only demand points;
  there are no population cells for Istanbul. Adalar has no modelled roads, so its hospitals snap
  to the mainland. An importer for 112 stations and vulnerable facilities from OSM exists
  (`network/osm.py`, `with_demand()`) but was not run for Istanbul: the Overpass servers were
  unavailable.
* **Independence:** the network is derived from OSM and the DEM only; the flooded-point list was
  not used.

## 4. What is still synthetic or assumed in the measured validation

| Item | Label | Consequence |
|---|---|---|
| Ambulance teams and staging points (tests B and D) | **synthetic** (one ambulance station per district, at a hospital) | Coverage gains show how the decision rule behaves, not the gain for the real 112 fleet. The demand points are the same OSM hospitals, so the baseline coverage is high by construction. |
| Hydrological attributes of OSM links | Low points from OSM tags (underpasses) and Copernicus GLO-30 (sags, torrents; **simulated**); catchment, curve number, drainage and pumps are class defaults (**assumption**); sag and street defaults corrected at model input since v1.3 (**assumption**) | Not calibrated against İSKİ inventories; see §6. In the post-hoc v1.3 rerun the model is too wet: 964 links with P ≥ 0.5, of which 686 are sags (the v1.3 sag default fills to car depth with 4.5 mm of excess runoff) and 252 underpasses. The v1.3 defaults were chosen after the frozen outcome was known. |
| Peak share of each gauge total | **assumption** (0.38 for every gauge) | Fixed in [PREREGISTRATION.md](PREREGISTRATION.md) §4 from an MGM figure (104 mm in 3 h at Beykoz) that has no source and from the SCS Type II curve, which in fact gives about 0.59, not 0.40, in its wettest 3 h ([ERRATA](ERRATA.md) E1). The true share was likely higher, so the model is biased towards under-prediction. Sensitivity runs use 0.30, 0.45 and the ERA5 profile (**simulated**; it smooths convective peaks, shares 0.16–0.23). |
| IDF curve, drainage capacity, runoff parameters | proposal defaults | See §6. |
| DEM for the network and test C | **measured** surface model (Copernicus GLO-30) | GLO-30 includes buildings; some DEM-derived sags may be artefacts of dense blocks. Test C runs (`dem_available: true`). |
| Test E (transfer) | **synthetic** only | Reported by the synthetic replay. |

## 5. Known limits (proposal, section 12)

* The system recommends and never commands; every decision is human-approved and logged.
* Under uncertainty a link counts as closed or likely closed; the system never says "safe".
* Every output labels its values `measured`, `simulated`, `synthetic` or `estimate`.
  Every hazard plug-in takes the provenance of its input as a constructor argument; plug-ins
  whose input can be synthetic default to `synthetic`, so a real feed must be declared
  `measured` explicitly. The demonstration service labels all of its inputs `synthetic`.
* The 4x2 ambulance wading depth (0.20 m) is the owner's-manual advice for emergency wading in a
  Ford Transit, not a fording specification; the Mercedes-Benz source we cite for the 4x4 gives
  0.50 m for a Sprinter 4x2. The 4x2 limit is therefore a fleet parameter, and 0.20 m is the
  conservative value for an unknown fleet. Its stability depth is assumed, and the rule that
  flowing water deeper than 0.10 m closes it is our assumption (the manual only advises extra
  care in flowing water); most street links in the demo's vehicle-class gap close through that
  rule. The 4x4 ambulance depth is a 2013 Mercedes-Benz figure read in a secondary copy of the
  press release; the fire-vehicle depth is an assumption. The ARR limiting velocity (3.0 m/s) is
  for passenger vehicles and is applied to every class as a conservative assumption. The Turkish
  fleet mix could not be found.
* `P(exceed | scenario)` is conditional on the selected scenario, not a calibrated frequency. The
  status thresholds (0.10 civilian, 0.05 emergency, 0.80 closed), the emergency routing cut-off
  (0.3) and the stall cost (900 s) are assumptions.
* The v1.3 hydraulics are too wet, mostly at sags: a 16,000 m² default catchment drains into
  120 m² of kerb storage, so 4.5 mm of excess runoff fills a sag to car depth and its status turns
  on a narrow band of rain; kerb overflow onto footways, which would cap the depth, is not
  modelled. Every one of the 874 Istanbul underpasses is treated as pumped at 0.15 m³/s, and the
  Monte Carlo spreads are assumptions. The v1.3 defaults were chosen after the frozen outcome was
  known. Street water is not routed from one link to the next; the IDF curve is illustrative, not
  fitted.
* Live scenario selection uses 3-hour district totals by default (`duration_min = 180`), so a
  short burst is matched to a long, weaker storm: 43 mm in 30 minutes, close to the 100-year
  30-minute depth, matches the 2-year 3-hour scenario. `select_scenario_by_duration` matches 30-,
  60- and 180-minute maxima and keeps the most severe, but the demo feeds 3-hour totals only.
* Not done in v1.3: a pumped-underpass inventory, per-duration gauge maxima in the live feed,
  antecedent moisture and initial abstraction for impervious catchments, torrent width and
  catchment, a separate bus envelope, and the 10 km/h speed cap of the 4x2 ambulance, which
  applies from 1 mm of water.
* Transport: the rain speed factor (FHWA) was derived on freeways and is applied to every road
  class; the storm congestion factor defaults to 1.0 (no Istanbul source); route reliability
  `Π (1 − P)` is a lower bound because blockages are positively correlated; expected coverage
  treats links without flood data as dry and other hazards as independent; relocation is a static
  greedy plan, at least 4.1 points of coverage below the best plan found in synthetic test B, and
  a move may take at most 20 minutes (an assumption).
* The accuracy of fill-and-spill at underpasses has not been measured in the literature. The
  measured test A on the October 2026 event did not show skill against chance or the
  underpass-and-rain rule ([VALIDATION.md](VALIDATION.md#measured-istanbul-1315-october-2026));
  with class defaults for every underpass, calibration needs İSKİ's inventory.
* Radar satellites cannot see water in dense urban areas or underpasses; Black Marble cannot see
  a single building's power status.
* Infrared satellite rainfall can underestimate short convective bursts; it selects a scenario
  instead of providing millimetres.
* On networks with more than 2,000 links the corridor-priority ranking evaluates at most 200
  screened candidates exactly, so it is an approximation there (METHODOLOGY §9).
* A public alert reaches CAP and SMS only together with at least one approved road closure. An
  event that only cuts off areas, with no road to close, produces no public text.
* The flooded-point list compiled from news may be biased toward prominent and central places;
  the underpass inventory is prepared independently of it. The measured list has only 6 points
  (3 underpasses, 3 streets), so one hit moves recall by about 17 percentage points and the
  bootstrap interval is wide. Flooded streets without a low point are a structural limit of a
  low-point model.

## 6. Parameters requiring calibration before operational use

IDF coefficients (MGM standard-duration annual maxima), fragility curves (bridge inventory),
civil and storm congestion factors (traffic counts), emission factors (official national
factors), drainage capacities, inlet design return periods and the pumped-underpass inventory
(İSKİ / İBB), Monte Carlo spreads, status thresholds and the stall cost, person weights (112 and
the provincial health directorate), staging points and team rosters (112 / AFAD).
