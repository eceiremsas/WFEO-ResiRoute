# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to
[Semantic Versioning](https://semver.org/).

## [1.0.0] — 2026-12-06

First complete release for WFEO Hackathon 2027, Challenge 4.

### Added

- Vehicle-class passability envelopes, probabilistic link status and the Pregnolato depth-speed
  function.
- Flood model: IDF design storms, SCS-CN runoff, drainage, underpass ponding, torrent sheet flow,
  OSM-based DEM correction, Monte Carlo exceedance, four-axis scenario library, operating modes
  and live scenario selection.
- Hazard plug-in interface with flood, wildfire, landslide, earthquake, decaying field-report and
  post-event observation plug-ins; FIRMS, AFAD and field-report parsers.
- Road network model, deterministic synthetic Istanbul demonstration network and OpenStreetMap
  import.
- Passability engine and one routing graph per vehicle class; GTFS line status.
- Weighted critical-facility coverage, Gini equity, constrained greedy MCLP relocation and
  sensitivity analysis.
- Emergency corridors, safety and corridor-priority closures, reopening candidates, human approval
  workflow and SHA-256 hash-chained audit log.
- OASIS CAP 1.2 in Turkish, English, Arabic and Persian; Waze CIFS JSON/XML; GeoJSON layers;
  GSM-7 SMS; printed decision book (PDF).
- Green + Resilience credit wallet with caps, ethics rule and k-anonymous reporting.
- Validation tests A–E with Markdown/JSON report.
- FastAPI service, operator dashboard with depth ladder and command-line interface.
- Documentation, CI workflow and container image.
