# Jury guide — ResiRoute in six minutes

No installation is needed: everything below runs in the browser on the
[live demo](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en).

**Language.** The links below open the dashboard in English (`#lang=en`). The **TR / EN** switch
in the top bar changes the language at any time and keeps the rest of the view; without a
`lang` setting the dashboard follows the browser language.

| Minute | Look at | What it shows |
|---|---|---|
| 1 | [Ambulance view of a synthetic sag labelled Beykoz](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0707h) | The **depth ladder**: a simulated median depth of 0.345 m closes the road to a 2x4 panel-van ambulance (0.20 m), makes it likely closed for a car and leaves it open for a large SUV. |
| 2 | [Same road, car view](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&vehicle=car&link=L0707h) and the red box at the top of the *Decision* tab | 14 links are open for an SUV but closed or likely closed for the ambulance. A navigation app built for cars would send the ambulance into them. |
| 3 | *Decision* tab | In the stepped-up 50-year replay with field reports, ambulance coverage of critical facilities drops from 86.6 % to 76.2 %; three proposed ambulance moves restore 100 %. (Test B on the *Validation* tab uses a different scenario, so its figures differ.) All of the access loss falls in the synthetic district labelled Beykoz (Gini 0.75, the maximum possible with four districts). |
| 4 | *Approval queue*: type a name, approve the public alert and one of its safety closures, then open *Outputs*. Under *Public alert (CAP) from approved items*, tick the closure and type the name of the person issuing the alert | Nothing is published before a named person approves it. The CAP 1.2 message is built only from the closures you tick, and only once the issuer is named; Waze and SMS likewise carry only what was approved. With the alert approved but none of its safety closures, no public SMS is produced and the tab says why. Public texts are marked as exercise material: the SMS starts with "TATBIKAT - ResiRoute:", the CAP sender is `resiroute-demo@example.org` with `status` Exercise. Each decision is appended to a SHA-256 hash chain; in the online demo it lives only in your tab and is lost when you reload the page. |
| 5 | [*Validation* tab](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&tab=validation) | Synthetic tests A–E with every missed point explained. The same engine runs a wildfire scenario (test E). |
| 6 | [*Measured: Istanbul* tab](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&tab=istanbul) | The real event of 13–15 October 2026. The map shows the modelled links coloured by rank (red: top 20), every reported flooded point (filled: caught, red ring: missed, with the reason) and the rain gauges with their measured totals, over an Esri basemap. The panel compares recall with a random ranking (B0) and an "underpass + rain" rule (B1), with a 95 % bootstrap interval. The preregistered hypotheses are that the model's recall in the top 1 % of links beats B0 (primary) and B1 (secondary); **neither is supported** (model 1 of 6 points, B1 2 of 6). The model's one hit is its 9th link of 51,865, but that is a neighbouring candidate link within the point's 75 m radius; the link nearest the point ranks 83, so on the nearest link alone the model's recall@20 is 0 %. It also reports test B: team moves planned from the day-ahead forecast only and scored on the model's own hindcast passability (model against model, not observed closures); that forecast saw only a 2-year storm (3-hour peaks 6.7–14.4 mm against 31–102 mm measured), and the facilities are OSM hospitals with synthetic ambulance stations placed at hospitals. The yellow box labels every layer as measured, simulated or synthetic, and the SHA-256 identifies the preregistration, frozen before the flooded points met the model. Errors found after the freeze are listed in [ERRATA.md](ERRATA.md). The tab's data is loaded only when you first open it, so it may take a moment. |

If the *Measured: Istanbul* tab is missing, the deployed build predates the release that adds the
measured case; the other five steps are unaffected.

## Questions juries usually ask

**Is this real data?** Steps 1–5 use a synthetic road network, team positions and rainfall
replay, labelled as such on every screen and output; district names such as Beykoz are labels on
the synthetic lattice, not real places on a map. The lattice is drawn on a plain background
without a street map ("Road network: synthetic lattice (not real streets)"), so it cannot be read
as a map of Istanbul; the flood input is labelled "Flood (rainfall scenario)". Step 6 uses
measured gauge totals, news-reported flooded points (one of the six, IST05, is a pedestrian
incident; the six were checked against archived sources by an AI assistant, and the team's own
review is outstanding) and the OpenStreetMap road geometry inside a bounding box that leaves out
Silivri; its low points are simulated from a DEM, its hydraulic attributes are class-default
assumptions and its team positions are synthetic. Each layer is labelled separately. Thresholds,
equations and the validation design are those of the technical proposal;
[`DATA_AND_LIMITATIONS.md`](DATA_AND_LIMITATIONS.md) lists what must be calibrated before
operational use.

**Does the flood model work on real data?** Not yet shown. On the October 2026 event, under a
protocol frozen before scoring, the model's ranking beat neither chance nor the simple rule
"check the underpasses where it rained most"; the result is published unchanged in
[VALIDATION.md](VALIDATION.md#measured-istanbul-1315-october-2026). With six points this is a
small sample, and every underpass still carries OSM class defaults: the pilot's first data request
is İSKİ's underpass inventory. The vehicle-class closures, coverage, approval and dissemination
do not depend on that ranking.

**Why probabilities instead of a flood map?** Free satellites cannot see water inside an
underpass. ResiRoute uses satellite rainfall to select a pre-computed scenario and expresses the
remaining uncertainty as P(blocked); under doubt a road counts as closed and is never called safe.

**Can I use it without a mouse?** Yes. The *Decision* tab lists the closed and likely-closed
links of the vehicle class on the map; each entry opens that link's depth ladder, whose text
alternative reads out every vehicle's verdict.

**What happens without power or internet?** The printed decision book (on the *Outputs* tab)
holds the closures and team moves for 18 scenarios in advance; SMS fall-backs are 160 GSM-7
characters.

**Can it be trusted with lives?** It recommends and never commands. The engine cannot approve its
own recommendations, every channel refuses unapproved content in code, and the audit chain makes
any later edit detectable.

**How does it scale?** The network loader reads OpenStreetMap (the measured Istanbul network has
51,865 links); routing weights per vehicle class could be exported to OSRM or pgRouting (exporter
not yet implemented); the scenario library is computed before the event, so only selection and
relocation run during it (about one second or less on a laptop for the demo network, hardware-dependent;
city-scale timing is not yet measured).
