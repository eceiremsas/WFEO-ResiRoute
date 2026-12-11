# Jury guide — ResiRoute in six minutes

No installation is needed: everything below runs in the browser on the
[live demo](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en).

**Language.** The links below open the dashboard in English (`#lang=en`). The **TR / EN** switch
in the top bar changes the language at any time and keeps the rest of the view; without a
`lang` setting the dashboard follows the browser language.

| Minute | Look at | What it shows |
|---|---|---|
| 1 | [Ambulance view of a synthetic sag labelled Beykoz](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0605v) | The **depth ladder**: the simulated median depth is 0.19 m, just under the 0.20 m limit of a 4x2 panel-van ambulance, but 46 % of the draws exceed it, so the road is likely closed for that ambulance (P 0.46). A large SUV shows no known obstruction (P 0.03). |
| 2 | [Same road, car view](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&vehicle=car&link=L0605v) and the box at the top of the *Decision* tab | 15 of the 296 links are open for a large SUV but likely closed for the 4x2 ambulance when both use the same 10 % threshold; 27 with the stricter 5 % threshold for emergency vehicles. A navigation app built for cars would send the ambulance into them. The 0.20 m van limit is a fleet parameter (a Mercedes Sprinter 4x2 is rated 0.50 m). |
| 3 | *Decision* tab | In the stepped-up 50-year replay with field reports, the share of people an ambulance reaches within 8 minutes falls from 83.0 % to 33.1 % (26.5–30.9 % averaged over 100 simulated floods). Two proposed ambulance moves, each adding at least one point and taking at most 20 minutes, bring it back to 50.5 %. The synthetic district labelled Beykoz (8.9 % covered in the storm, 25.3 % after the moves) stays largely cut off by steep torrent roads where the water flows at 3.1 m/s, above the 3.0 m/s ARR limit for passenger vehicles, which ResiRoute also applies to emergency vehicles. No fire-crew move adds a full point, so none is proposed. |
| 4 | *Approval queue*: type a name, choose the role named on the group, approve one safety closure, then the public alert; then open *Outputs*. Under *Public alert (CAP) from approved items*, tick the closure and type the name of the person issuing the alert | Nothing is published before a named person approves it. The queue is grouped by type, ambulance moves first, and each group names the authority that decides it: Governorship / AFAD for the public alert, the police with İBB's transport department for closures (the highways directorate on its own roads), the provincial health command centre (SKKM) for ambulance moves, the İBB fire brigade for fire-crew moves; AKOM coordinates and approves nothing. Try a role that is not named on the group: the dashboard blocks it (the API refuses it with HTTP 403). The role is self-asserted in the demo; a pilot needs per-user sign-on. Public outputs name the approving role and the decision ID, never the person; the CAP note reads "Approved by <role> (exercise role; decision R…)". Before the public alert is approved, a dialog previews the SMS, the CAP message and the Waze feed with the area, the named roads and an estimated number of recipients, and you must type CONFIRM. The CAP 1.2 message is built only from the closures you tick, and only once the issuer is named; Waze and SMS likewise carry only what was approved. With the alert approved but none of its safety closures, no public SMS is produced and the tab says why. The public SMS gives the issue time in Turkish time, a 6-hour validity, the districts and named roads closed and the advice not to enter water by car or on foot; it gives no metro advice. Public texts are marked as exercise material: the SMS starts with "TATBIKAT-ResiRoute", the CAP sender is `resiroute-demo@example.org` with `status` Exercise, the sender name "ResiRoute exercise message (not an official agency)" and a headline that starts with "EXERCISE:"; Waze descriptions start with "TATBİKAT / EXERCISE (ResiRoute)". The CAP area is the outline of the district's road nodes, not its official boundary. Each decision, with the name and role, is appended to a SHA-256 hash chain; in the online demo it lives only in your tab and is lost when you reload the page. |
| 5 | [*Validation* tab](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&tab=validation) | Synthetic tests A–E with every missed point explained. Test B, on the dashboard storm of step 3: a plan made the day before from a synthetic forecast reaches 50.6 %, the plan made during the storm 50.5 %, a plan that ignores the flood 38.9 %, 20 random plans 35.6 % and no moves 33.1 %. The two flood-aware plans tie; the day-ahead plan moves teams before the roads close. The synthetic forecast knows where the storm falls; on the real night (step 6) the forecast did not. The same engine runs a wildfire scenario (test E). |
| 6 | [*Measured: Istanbul* tab](https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&tab=istanbul) | The real event of 13–15 October 2026. The map shows the modelled links coloured by rank (red: top 20), every reported flooded point (filled: caught, red ring: missed, with the reason) and the rain gauges with their measured totals, over an OpenStreetMap basemap. The panel compares recall with a random ranking (B0) and an "underpass + rain" rule (B1), with a 95 % bootstrap interval. The preregistered hypotheses are that the model's recall in the top 1 % of links beats B0 (primary) and B1 (secondary); **neither is supported** (model 1 of 6 points, B1 2 of 6). The model's one hit is its 9th link of 51,865, but that is a neighbouring candidate link within the point's 75 m radius; the link nearest the point ranks 83, so on the nearest link alone the model's recall@20 is 0 %. It also reports test B: team moves planned from the day-ahead forecast only and scored on the model's own hindcast passability (model against model, not observed closures); that forecast saw only a 2-year storm (3-hour peaks 6.7–14.4 mm against 31–102 mm measured), and the facilities are OSM hospitals with synthetic ambulance stations placed at hospitals. The yellow box labels every layer as measured, simulated or synthetic, and the SHA-256 identifies the preregistration, frozen before the flooded points met the model. Errors found after the freeze are listed in [ERRATA.md](ERRATA.md). The tab shows the frozen run, which stays the result of record. A later rerun with the v1.3 code is post-hoc and not preregistered ([report](validation/istanbul-oct2026-posthoc.md)): both hypotheses are still not supported, the İncirli hit falls from rank 9 to 127, and test B no longer finds any move worth a full point: the real ECMWF forecast saw a 2-year storm, so under the v1.3 rules the Istanbul plan finds no move worth a point; the frozen run's +1.7 points came from repositioning unoptimised synthetic teams. The tab's data is loaded only when you first open it, so it may take a moment. |

If the *Measured: Istanbul* tab is missing, the deployed build predates the release that adds the
measured case; the other five steps are unaffected.

## Questions juries usually ask

**Is this real data?** Steps 1–5 use a synthetic road network, team positions and rainfall
replay, labelled as such on every screen and output; district names such as Beykoz are labels on
the synthetic lattice, not real places on a map. The lattice is drawn on a plain background
without a street map ("Road network: synthetic lattice (not real streets)"), so it cannot be read
as a map of Istanbul; the flood input is labelled "Flood (rainfall scenario)". Step 6 uses
measured gauge totals, news-reported flooded points (one of the six, IST05, is a pedestrian
incident; the six were checked against archived sources by an AI assistant and reviewed by
Ece İrem ŞAŞ on 2026-12-11) and the OpenStreetMap road geometry inside a bounding box that leaves out
Silivri and most of Çatalca and Şile; its low points are simulated from a DEM, its hydraulic attributes are class-default
assumptions and its team positions are synthetic. Each layer is labelled separately. Thresholds,
equations and the validation design are those of the technical proposal;
[`DATA_AND_LIMITATIONS.md`](DATA_AND_LIMITATIONS.md) lists what must be calibrated before
operational use.

**Does the flood model work on real data?** Not yet shown. On the October 2026 event, under a
protocol frozen before scoring, the model's ranking beat neither chance nor the simple rule
"check the underpasses where it rained most"; the result is published unchanged in
[VALIDATION.md](VALIDATION.md#measured-istanbul-1315-october-2026). A post-hoc rerun with the
v1.3 code, not preregistered, gives the same verdict and shows the model is now too wet, mostly
at road sags, whose v1.3 default fills to car depth with 4.5 mm of excess runoff. With six points this is a small sample, and every underpass still carries OSM class
defaults: the pilot's first data request is İSKİ's underpass inventory. The vehicle-class closures, coverage, approval and dissemination
do not depend on that ranking.

**Why probabilities instead of a flood map?** Free satellites cannot see water inside an
underpass. ResiRoute uses satellite rainfall to select a pre-computed scenario and expresses the
remaining uncertainty as P(blocked), conditional on the selected scenario; a road counts as
likely closed from P ≥ 0.10 for civilian vehicles and P ≥ 0.05 for emergency vehicles, and is
never called safe.

**Can I use it without a mouse?** Yes. The *Decision* tab lists the closed and likely-closed
links of the vehicle class on the map; each entry opens that link's depth ladder, whose text
alternative reads out every vehicle's verdict.

**What happens without power or internet?** The printed decision book (on the *Outputs* tab)
holds the closures and team moves for the pre-computed scenarios in advance; SMS fall-backs are 160 GSM-7
characters. The dashboard itself runs without internet: the map library and fonts are bundled, and
only the optional basemap tiles of the Istanbul view need a connection.

**Can it be trusted with lives?** It recommends and never commands. The engine cannot approve its
own recommendations, every channel refuses unapproved content in code, and the audit chain makes
any later edit detectable.

**How does it scale?** The network loader reads OpenStreetMap (the measured Istanbul network has
51,865 links); routing weights per vehicle class could be exported to OSRM or pgRouting (exporter
not yet implemented); the scenario library is computed before the event, so only selection and
relocation run during it (about one second or less on a laptop for the demo network, hardware-dependent).
On the Istanbul network one Monte Carlo flood run with 400 draws takes 16–19 s (hardware-dependent); the
in-event selection and relocation at city scale are not yet timed.
