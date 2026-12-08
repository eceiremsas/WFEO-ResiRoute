# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `resiroute validate --dataset NAME [--data-dir DIR] [--network FILE]` runs the measured
  validation; plain `resiroute validate` keeps the synthetic suite.
- `resiroute export --approve R0001 R0004 ...` approves exactly the listed recommendations.
- Snapshot key `outputs.cap_template` (placeholders `{{operator}}`, `{{n}}`, `{{districts}}`) plus
  `outputs.cap_alert_id` and `outputs.cap_closed_links`, so the browser builds CAP from approved
  items only.
- Long-duration scenario libraries (`ScenarioLibrary(durations=(180, 360, 720, 1440))`).
- `max_candidates` option for `plan_relocation`, `sensitivity_analysis` and `run_scenario`.

### Changed

- Every hazard plug-in takes `provenance`; plug-ins with possibly synthetic input default to
  `synthetic` and the demonstration service labels all its inputs `synthetic`.
- Relocation and sensitivity analysis use bounded, cached shortest-path trees and incremental
  scoring (20 000-link grid: plan 34 s -> 1.9 s, sensitivity 230 s -> 2.7 s; identical results).

### Fixed

- `resiroute export --approve-as NAME` no longer approves every recommendation; without
  `--approve` nothing is approved or published.
- The static demo no longer ships a CAP message pre-approved as `static-demo-build`.
- Demo field reports, hotspots, landslide cells, rainfall and card taps were labelled `measured`.
- ARCHITECTURE.md claimed `require_approved` guards GeoJSON layers and the decision book.

## [1.1.0] — 2026-12-06

### Added

- Serverless dashboard: when no API answers (opened from disk or hosted statically) the dashboard
  serves the same endpoints from a snapshot pre-computed by the real engine, with in-browser
  approval and a SHA-256 audit chain compatible with the Python implementation.
- `resiroute static-demo` command that writes the snapshot and the printed decision book.
- Live demo on GitHub Pages, rebuilt from the engine on every push to `main`.
- Shareable deep links (`#vehicle=…&link=…&tab=…`).
- Jury guide, API reference, roadmap and documentation index.
- Banner, logo, social preview image and reproducible dashboard screenshots.
- Code of conduct, security policy, citation metadata, issue forms, pull request checklist,
  code owners, EditorConfig, pre-commit hooks and Dependabot.
- CI: Node-based parity test of the browser backend, demo replay and container smoke test.

### Changed

- Dashboard assets use relative paths; the web directory is served at the site root.
- Responsive layout for tablets and phones; structure types shown in Turkish.
- Basemap switched to a keyless tile service.

### Fixed

- Dashboard rendered unstyled and without data when `index.html` was opened directly.
- In the serverless dashboard, Waze and SMS outputs list only the closures actually approved.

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

[1.1.0]: https://github.com/eceiremsas/WFEO-ResiRoute/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/eceiremsas/WFEO-ResiRoute/releases/tag/v1.0.0
