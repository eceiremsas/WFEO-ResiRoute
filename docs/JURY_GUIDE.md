# Jury guide — ResiRoute in five minutes

No installation is needed: everything below runs in the browser on the
[live demo](https://eceiremsas.github.io/WFEO-ResiRoute/).

| Minute | Look at | What it shows |
|---|---|---|
| 1 | [Ambulance view of the sag in Beykoz](https://eceiremsas.github.io/WFEO-ResiRoute/#vehicle=ambulance_2x4&link=L0707h) | The **depth ladder**: 0.34 m of water closes the road to a 2x4 panel-van ambulance (0.20 m), makes it likely closed for a car and leaves it open for a large SUV. |
| 2 | [Same road, car view](https://eceiremsas.github.io/WFEO-ResiRoute/#vehicle=car&link=L0707h) and the red box top right | 14 links are open for an SUV but closed for the ambulance. A navigation app built for cars would send the ambulance into them. |
| 3 | *Karar* tab | Ambulance coverage of critical facilities drops from 86.6 % to 76.2 %; three proposed team moves restore 100 %. Access loss is concentrated in Beykoz (Gini 0.75). |
| 4 | *Onay kuyruğu*: type a name, approve the public alert and one closure, then open *Dağıtım* | Nothing is published before a named person approves it. CAP 1.2, Waze and SMS appear only for what was approved; each decision is appended to a SHA-256 hash chain. |
| 5 | [*Doğrulama* tab](https://eceiremsas.github.io/WFEO-ResiRoute/#tab=validation) | Tests A–E with every missed point explained. The same engine runs a wildfire scenario (test E). |

## Questions juries usually ask

**Is this real data?** No. The road network, team positions and the rainfall replay are synthetic
and labelled as such on every screen and output. Thresholds, equations and the validation design
are those of the technical proposal; [`DATA_AND_LIMITATIONS.md`](DATA_AND_LIMITATIONS.md) lists
what must be calibrated before operational use.

**Why probabilities instead of a flood map?** Free satellites cannot see water inside an
underpass. ResiRoute uses satellite rainfall to select a pre-computed scenario and expresses the
remaining uncertainty as P(blocked); under doubt a road counts as closed and is never called safe.

**What happens without power or internet?** The printed decision book (on the *Dağıtım* tab)
holds the closures and team moves for 18 scenarios in advance; SMS fall-backs are 160 GSM-7
characters.

**Can it be trusted with lives?** It recommends and never commands. The engine cannot approve its
own recommendations, every channel refuses unapproved content in code, and the audit chain makes
any later edit detectable.

**How does it scale?** The network loader reads OpenStreetMap; routing weights per vehicle class
export to OSRM or pgRouting; the scenario library is computed before the event, so only selection
and relocation run during it (0.2–0.4 s on the demo network).
