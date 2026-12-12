# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added (2026-12-12)

- `main.py` at the repository root: `python main.py` starts the dashboard and API (same as
  `resiroute serve`) and opens the browser; any arguments are passed to `resiroute` unchanged.
  Started with an interpreter that lacks the dependencies (such as an editor's Run button using
  the system Python), it reruns itself with the project's `.venv` interpreter.
- The printed decision book opens with the engineer's rule (B1) as a watch list: underpasses,
  then sags, then steep links by waterways, grouped by district, with pump dependence. Same
  links and kind order as the B1 ranking of the measured validation; the default book is now
  50 pages (`b1_watch_list` in `dissemination/decision_book.py`).
- `scripts/second_city_rize.py`: second-city smoke test on Rize's real OSM network.
- Submission PDF diagrams are rendered as images (Mermaid CLI) instead of printed as code.

### Documentation (2026-12-12)

- Jury brief: people without a car first; UN SDGs and ethics; how the team worked. Tier 0 is
  described as pairing the engineer's rule with the printed decision book (it does not replace
  the model's layers).
- B1 described consistently: underpasses first, then sags and steep streamside roads. The
  cost-benefit credit is for links beyond B1's underpass list (FEASIBILITY §10).
- Video cue 17: the 27 links are "likely closed" for the 4x2 ambulance, none "closed".
- CRITERIA_MAP maps the five Zealous judging criteria; README export example passes `--role`.

### Maintenance (2026-12-12)

- `python -m resiroute` runs the CLI (`src/resiroute/__main__.py`).
- `requirements-lock.txt`: exact versions of the environment in which the submission was built and
  tested (Windows, Python 3.14); a record for reproduction, not used by CI.
- Removed three unused functions (`sms.move_destination`, `hydrology.runoff_volume_m3`,
  `observed.nearest_station`); helpers used across modules and by scripts are public
  (`suite.miss_reason`, `measured.load_network`, `measured.git_commit`).

### Added (2026-12-11)

- Optional live rain forecast: the dashboard's Istanbul tab can load the ECMWF IFS 0.25° hourly
  forecast for the AKOM gauge positions from Open-Meteo (on request, 10 s timeout; a failure
  leaves the frozen view unchanged), with the next 24 h, the highest 3-hour total and its share
  of the 14 October 3-hour peak (itself an assumption). `resiroute live-forecast` writes the same
  forecast in the format of `forecast_day1_hourly.csv`. Labelled simulated; it drives no
  recommendation and is not part of the frozen test. Missing hours are never counted as dry;
  de-accumulation rounding down to -0.1 mm is read as 0 mm. İBB open data is not used because it
  sends no CORS headers.

### Documentation (2026-12-11, final source check)

- Death toll corrected (ERRATA E14): two people died on the night, both on foot; İstanbul
  Valiliği counted six deaths in Istanbul by 19 October as the missing were found. README,
  TECHNICAL_DESIGN, JURY_BRIEF, CRITERIA_MAP, FEASIBILITY and video cue 2 updated.
- IST05: age 34 confirmed by three sources; sex not stated by any source, so "pedestrian" stays
  (ERRATA E5).
- CHECKLIST C11: ECB rate re-checked (55.4666 on 10 Dec, +0.06 %); costs unchanged.

## [1.3.0] — 2026-12-11

Improvement round after the engineering, feasibility, practitioner and impact jury reviews. The
frozen measured run of 1.2.0 stays the result of record (reproducible at tag v1.2.0); the
Istanbul test was rerun on the new code as a labelled post-hoc analysis, not preregistered, and
neither hypothesis is supported there either.

### Review fixes (2026-12-11)

- Approvals need a competent role everywhere (API 403, `resiroute export --role`, static
  dashboard), so a public CAP never names a body that no operator declared. With
  `RESIROUTE_API_TOKEN` set, reads of recommendations and of the audit without the token withhold
  operator names. At most 64 computed runs stay in memory. The engine's own name is refused
  regardless of case.
- Every link covered by a stale flood assessment is "likely closed", streets included; a stale
  feed of another hazard marks any link it touches as not current.
- Public channels carry the exercise mark: CAP headline and description start with
  TATBİKAT/EXERCISE (status Exercise), the CAP sender is ResiRoute rather than an agency name, and
  Waze CIFS descriptions start with "TATBİKAT / EXERCISE (ResiRoute)".
- The measured Istanbul view uses OpenStreetMap tiles instead of Esri tiles, whose terms were not
  cleared. The dashboard opens from disk again: the same-origin MapLibre files carry no SRI
  attribute (Chrome cannot check SRI on `file://`); their hashes are pinned in the tests.
- Panel wording: test B is coverage on the hindcast-model passability (not observed), the six
  points are reported, the CAP area is the outline of the district's road nodes, and the Istanbul
  tab explains that only the network's topology and geometry are measured (ERRATA E3).
- `web/demo/snapshot.js`, `karar-kitabi.pdf` are regenerated from this engine and a test keeps
  the committed snapshot in step with the generator's keys; `istanbul.js` gets its test B place
  names without rerunning the frozen case.
- Documentation: CHECKLIST section references, README numbers (530 tests, 20-minute move limit,
  weights ±50 %, thresholds ±20 %), `validate --dataset` only at tag v1.2.0, CONTRACTS C9/C10,
  API role and 403, video and jury guide details; dependency upper bounds; `setup-node@v5` with Node 22.

### Hydraulics

- 5-minute storage routing of the hyetograph through every underpass and sag
  (`S_k = max(0, S_{k-1} + (Q_in,k - D) dt)`, depth from the peak storage); torrent links convey
  the peak 5-minute excess. Replaces the whole-storm balance and `PEAK_TO_MEAN_RUNOFF`.
- Street links carry their bypass flow along the kerbs (ODOT gutter-flow equation, n 0.016,
  Sx 0.02); vehicles are exposed to the depth at the wheel track 0.75 m from the kerb.
- Sag and street class defaults of the frozen Istanbul shards are corrected at model input
  (`flood/defaults.py`: inlet capacity `C i(T, 10 min) A`, sag carriageway storage); the shards and
  their fingerprint are unchanged.
- Monte Carlo: city-wide and per-link rainfall factors, catchment and side-slope spreads, a
  common-mode drainage factor and inlet blockage, each listed with its basis (`UNCERTAINTIES`).
- Scenario library to 500 years (96 scenarios per pattern; 288 on the demo); selection warns when
  an observation exceeds the library. The IDF is stated as illustrative, not fitted.

### Vehicles

- Wading (manufacturer) and stability (ARR) limits kept apart; the ARR envelope and the 0.10 m
  flow-hazard floor are applied in the engine. The 4x4 ambulance depth cites the 2013 Sprinter
  4x4 press release (secondary copy); the fire-vehicle flow limit is the ARR large-4WD envelope
  (assumption) instead of the unsourced 0.99 m²/s.
- Likely-closed threshold 0.10 for civilian and 0.05 for emergency classes (was 0.3), so a link
  whose P90 depth exceeds the vehicle limit is never "no known obstruction".
- "4x2 ambulance" in texts (European usage); the code key stays `ambulance_2x4`.

### Transport and access

- Directed routing graphs from OSM `oneway` (the frozen Istanbul shards stay undirected).
- Storm-time speeds: Pregnolato depth function on the median depth, FHWA rain factor, a storm
  congestion factor (default 1.0).
- Emergency vehicles never use a link with P >= 0.3 and pay P x 900 s below it (assumptions,
  with a sensitivity report); routes report their reliability.
- Coverage counts people (`PERSON_WEIGHTS`, with a stated basis; new `disability_home` kind);
  expected coverage over the Monte Carlo draws, if teams re-route and if they keep the planned
  route (two estimates, not bounds).
- A relocation move must add at least one point of coverage (`MIN_MOVE_GAIN`) and take at most
  20 minutes (`MAX_REPOSITION_TIME_S`, an assumption); a proposed closure must also cost at least
  one point.
- Vehicle-class gap reported both by label (27 links on the demo) and at the same depth threshold
  (15 links); all of them are "likely closed", none "closed".
- Test B is also run on the dashboard storm, so the forecast plan and the plan made during the
  storm are compared on one storm (50.6 % against 50.5 %).
- OSM importer for 112 stations and vulnerable facilities (`network/osm.py`, `with_demand()`);
  not run for Istanbul.

### Validation

- Test B scores counterfactual plans (no moves, 20 random, dry, forecast, hindcast) and reports
  the value of the forecast; test D skips runs that cannot change the plan and adds seeded random
  weight perturbations.
- The measured report prints the test C result (display bug of the frozen report; ERRATA E9).
- Post-hoc rerun of the Istanbul analysis (`scripts/posthoc_istanbul.py`,
  `docs/validation/istanbul-oct2026-posthoc.*`), labelled post-hoc, after the frozen run, not
  preregistered: top-1 % recall 17 % (B0 21 %, B1 33 %), recall@20 0 %, the model too wet at
  sags and underpasses, no test B move worth proposing.
- Synthetic suite on the new model: recall@20 44 % (was 50 %); test B forecast plan 71.7 %
  against 38.9 % without moves, 45.4 % dry plan and 46.6 % random plans; test C now favours no
  correction (44 % vs 56 %); demo coverage 83.0 % → 33.1 % → 50.5 % with two moves (was 86.6 % → 76.2 % → 100 %,
  point-weighted on the lumped model). The 71.7 % of test B is a different storm (the 25-year
  replay) and is not comparable with the dashboard figure.

### Operator interface and outputs

- Operator headline, grouped approval queue, institution and role on every decision, and a
  public-alert dialog with a preview of every channel, area, named roads and recipient estimate,
  confirmed by typing ONAY / CONFIRM; name and role go into the audit chain.
- Crew and public texts name streets and places; public SMS with TRT time, 6-hour validity and no
  transit advice; CAP lifecycle Alert / Update / All clear / Cancel with references.
- Decision book with street names and a mini-map: 28 scenarios on 48 pages by default
  (`north_convective` at all eight return periods, the other patterns at 10, 50 and 100 years,
  both pump states), ordered so that the next page is the step-up; page 1 holds the paper depth
  ladder and a table of 180-minute district totals.
- Competent roles (`decision/roles.py`): İl Sağlık SKKM (112) approves ambulance moves, İBB
  İtfaiye fire-crew moves, Emniyet or İBB Ulaşım closures, corridors and reopenings on city
  roads, KGM on motorways and trunk roads, Valilik / AFAD the public alert; AKOM coordinates and
  approves nothing. A role that is not competent is blocked in the dashboard and refused by the
  API with HTTP 403; the role is written to the audit chain. The role is self-asserted (no
  sign-on) and optional in the API.
- The CAP note reads "Approved by <role> (exercise role; decision R…)"; the operator's name stays
  in the internal audit only.
- Public SMS shortens long district lists with "+N ilce"; team SMS carry the approval time and
  "3 sa gecerli". A proposal can be approved for 3 hours after it is made.
- Live selection reports the duration it matched (180 minutes by default);
  `select_scenario_by_duration` matches 30-, 60- and 180-minute maxima and keeps the most severe
  (43 mm in 30 minutes then selects a 30-minute scenario). The demo feeds 3-hour totals only.
- The dashboard shows the status thresholds (likely closed from P 0.10 for civilian and 0.05 for
  emergency classes, closed from 0.80) and all eight classes, pedestrian included, in the
  vehicle selector and the depth ladder.
- MapLibre and fonts bundled for offline use (licences included).

### Documentation

- Feasibility study costed as a Turkish public buyer would (pilot about €126,200, recurring about
  €55,200 a year, 5-year TCO about €389,200), break-even against the free B1 rule, tiers for cities
  with few resources, competent authorities and the KVKK data inventory.
- Technical design, methodology, validation, data and limitations rewritten for the v1.3 model;
  errata E11 and E12 for the frozen network defaults and the frozen ponding balance.

## [1.2.0] — 2026-12-09

Measured validation on the Istanbul flood of 13–15 October 2026 (preregistration frozen, one
measured run: neither the primary nor the secondary hypothesis is supported, see
`docs/validation/istanbul-oct2026.md`), bilingual dashboard and WFEO submission documents.

### Added

- Measured validation (`resiroute.validation.measured`): tests A–D on observed event data with
  recall@20/50/100 and recall in the top 1 % / 5 % of links, a bootstrap interval, a random
  baseline (B0) and an "underpasses ordered by zone rain" baseline (B1), every miss explained,
  sensitivity runs, test B from the day-ahead forecast only and test D on observed passability.
- Loaders with schema checks for flooded points, gauge totals and hourly rainfall; point-to-link
  snapping; Thiessen rainfall zones; peak-3 h rainfall from gauge totals and an hourly profile.
- Preregistration (`data/istanbul/preregistration.json`, `docs/PREREGISTRATION.md`) in canonical
  JSON whose SHA-256 is embedded in the report; machine-readable `hypothesis_test` (model recall in
  the top 1 % above the random baseline B0; B1 secondary) with a paired bootstrap interval of the difference; network fingerprint
  (`network_sha256`) and input file hashes (`inputs_sha256`).
- Data set `istanbul-oct2026`: event window sources, 30 AKOM gauge totals for one stated
  accumulation period, ERA5 hourly profile, one ECMWF IFS 0.25° forecast run issued 2026-10-13
  00:00 UTC (with `issued_at`), 6 reported flooded road points (3 underpasses, 3 streets), each
  checked against an archived source and OSM by an AI assistant at the technical lead's request
  (`verified_by`, `SOURCES.md`; a hand review by the team is still outstanding, ERRATA E6), and the
  road network
  (OSM as of 2026-10-12, the day before the event, Copernicus GLO-30 DEM: 37,780 nodes, 51,865 links, 874 underpasses,
  4,061 DEM sags, 1,129 torrent links in 38 districts; two gzip shards).
- `scripts/fetch_rain_timing.py` (Open-Meteo ERA5 profile and single-run forecast, with
  `--forecast-run`, `--only` and retries) and `scripts/fill_results.py`, which writes the
  measured results into the documentation from the report JSON (`--check`, `--dry-run`).
- `resiroute validate --dataset NAME [--data-dir DIR] [--network FILE] [--draft]` runs the
  measured validation; plain `resiroute validate` keeps the synthetic suite.
- `python -m resiroute.static_istanbul` builds `web/demo/istanbul.js` for the dashboard tab
  "Measured: Istanbul, 13–15 Oct 2026" (links by rank, flooded points with hit or miss and reason,
  gauges, recall against B0/B1, tests B–E, per-layer labels, preregistration SHA-256).
- Dashboard in Turkish and English (`web/i18n.js`, `#lang=en|tr`, TR/EN switch), skip link, ARIA
  tabs with arrow keys, labelled inputs and visible focus.
- CAP from approved items in the serverless dashboard: snapshot keys `outputs.cap_template`
  (placeholders `{{operator}}`, `{{n}}`, `{{districts}}`), `outputs.cap_alert_id`,
  `outputs.cap_closed_links` and `outputs.sms_public_template`; the operator ticks approved
  closures and names the issuer, and the issue is written to the audit chain.
- `resiroute export --approve R0001 R0004 ...` approves exactly the listed recommendations, and
  only with `--run-fingerprint HEX`: the listing call prints `Run fingerprint: <12 hex>` and
  approves nothing; a missing or mismatching fingerprint is refused with exit status 2.
- `--audit-path FILE` for `serve` and `export`: the SHA-256 audit log is persisted as JSON Lines,
  verified when it is loaded (a broken chain is refused with exit status 2) and recommendation ids
  continue after the highest id in it. Without it the log stays in memory and `serve` says so.
- `RESIROUTE_API_TOKEN`: when set, approve and reject require `Authorization: Bearer <token>`
  (401 otherwise); `/api/health` reports `decisions_require_token`. Unset means demo mode.
- Decision tab: a list of the closed and likely-closed links for keyboard and screen-reader users,
  each opening the link's depth ladder.
- Long-duration scenario libraries (`ScenarioLibrary(durations=(180, 360, 720, 1440))`).
- `max_candidates` option for `plan_relocation`, `sensitivity_analysis` and `run_scenario`.
- WFEO Challenge 4 submission: technical design, feasibility study with sourced costs and 5-year
  TCO, criteria map, video script with English subtitles and submission checklist
  (`docs/submission/`).
- Data and limitations: measured Istanbul inputs, what remains synthetic, and one definition of
  the provenance labels.

### Changed

- Every hazard plug-in takes `provenance`; plug-ins with possibly synthetic input default to
  `synthetic` and the demonstration service labels all its inputs `synthetic`.
- Relocation and sensitivity analysis use bounded, cached shortest-path trees and incremental
  scoring (20 000-link grid: plan 34 s -> 1.9 s, sensitivity 230 s -> 2.7 s; identical results).
- Measured data sets are loaded through `resiroute.network.datasets` (contract C2).
- The measured validation refuses an unfrozen preregistration unless `--draft` is given (the
  report is then labelled DRAFT), refuses a network or input file whose hash differs from the
  preregistration, and records the code commit and network fingerprint.
- Test B drops forecast rows issued after the cut-off and states whether the issue time was
  verified; the hypothesis moved from the top 5 % to the top 1 % of links.
- Flooded points need a web-archive snapshot and a recorded verification (`verified_by`).
- `docs/VALIDATION.md` separates the measured Istanbul section from the synthetic replay.
- The GitHub Pages build copies `i18n.js` and, when present, `demo/istanbul.js`. Pages deploys
  only after CI passed on `main`; a manual run lints and tests first.
- Public texts are marked as exercise material and name no agency: the public SMS starts with
  "TATBIKAT - ResiRoute:" instead of "AFAD UYARI", the CAP sender is `resiroute-demo@example.org`
  and every `senderName` is a generic directorate marked as an exercise example.
- The team SMS names the vehicle class and both districts; queue titles, corridor lists and the
  event panel show names instead of engine ids.
- The decision book's SMS draft uses the public SMS wording (`public_alert_text`).
- The synthetic map has no basemap and is credited "Road network: synthetic lattice (not real
  streets)"; the Istanbul view credits Esri, OpenStreetMap (ODbL) and the Copernicus DEM. The
  flood hazard is labelled "Flood (rainfall scenario)".
- The dashboard loads `demo/istanbul.js` on first use of its tab and skips the `/api/health`
  probe on known static hosts; MapLibre is loaded with Subresource Integrity hashes.
- Corridor-priority closures screen candidates with an exact travel-time lower bound and evaluate
  at most 200 on networks with more than 2,000 links (`max_candidates="auto"`); on the Istanbul
  network the screen leaves 49 of 25,433 links (1.4 s, one measurement).
- Run ids carry `~moves=N` when `max_moves` is not 3 and `~sensitivity` when sensitivity is on.
- Approve/reject bodies are validated: operator 2–80 characters, note at most 1,000 (422).
- Audit entry details are restricted to `str`, `list[str]` and integers within ±(2^53 − 1).
- The decision book is served as a named download (`Content-Disposition`).
- Ruff is pinned to 0.17.6 in the `dev` extra.
- The server's SMS output returns `public_blocked: true` and `public_blocked_reason` when the
  public alert is approved but none of its safety closures is, instead of silently omitting the
  public text.
- The offline dashboard's public SMS names only the districts of approved safety closures
  (snapshot key `outputs.sms_districts`, template placeholders `{{districts}}` and `{{n}}`),
  shortened with "vd." to stay within 160 GSM-7 characters; older snapshots still work.

### Fixed

- `resiroute export --approve-as NAME` no longer approves every recommendation; without
  `--approve` nothing is approved or published.
- The static demo no longer ships a CAP message pre-approved as `static-demo-build`, nor a public
  SMS that counted every proposed closure; public SMS and CAP count only approved safety closures.
- Demo field reports, hotspots, landslide cells, rainfall and card taps were labelled `measured`.
- ARCHITECTURE.md claimed `require_approved` guards GeoJSON layers and the decision book.
- The synthetic validation text described the ranking as "median depth"; it is car `P_exceed`,
  then depth P90, then link id.
- Event window times without a UTC offset are rejected.
- CAP answers 409 and the SMS has no public text when the approved alert has no approved safety
  closure; the static demo produces no public SMS then either (it offered "0 yol kapali").
- A link without flood data that other hazards' evidence (e.g. a verified field report) already
  closes is now closed, not likely closed; safety closures list closed links first and unknown
  P(block) last.
- Coverage sums use `math.fsum`, so results agree across Python 3.11–3.13.
- A missing preregistered input file is an error in the measured validation, also with `--draft`.
- CLI errors exit with status 2 on one line; unencodable console characters print as `?`.
- The static-demo banner says that decisions are lost when the page is reloaded.
- Depth-ladder thresholds are drawn at their depth, with the P90 label right of the gauge.
- The printed decision book no longer prints a public SMS draft ("0 yol kapali") for a scenario
  without safety closures; it states that no public SMS is produced.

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

[Unreleased]: https://github.com/eceiremsas/WFEO-ResiRoute/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/eceiremsas/WFEO-ResiRoute/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/eceiremsas/WFEO-ResiRoute/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/eceiremsas/WFEO-ResiRoute/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/eceiremsas/WFEO-ResiRoute/releases/tag/v1.0.0
