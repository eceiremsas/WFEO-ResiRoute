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

## 2. What is synthetic in this repository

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

## 3. Known limits (proposal, section 12)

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
* The flooded-point list compiled from news may be biased; the underpass inventory is prepared
  independently of it.

## 4. Parameters requiring calibration before operational use

IDF coefficients (MGM), fragility curves (bridge inventory), civil-congestion factor (traffic
counts), emission factors (official national factors), drainage capacities and pump inventory
(municipality), staging points and team rosters (112 / AFAD).
