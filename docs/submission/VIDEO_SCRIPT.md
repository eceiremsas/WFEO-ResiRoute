# ResiRoute: video script (target 4:45)

**Deliverable:** 5-minute video, English narration, burned-in or uploaded English subtitles
([hackathon page](https://worldengineeringday.net/hackathon/): "Videos may be recorded in another
language but must include English subtitles"). Subtitle file:
[video_subtitles_en.srt](video_subtitles_en.srt). It has 50 contiguous cues that match the
timecodes below, uses at most 2 lines of 42 characters per cue, and reads at no more than 17
characters per second. These limits were checked by script for every cue, including the fallback
cues of §3 and the result cues 44–45 with the longest value the fill script can produce
("not supported", "100 %").

**Total running time: 4:45**, which leaves 15 s of margin under the official 5 minutes for titles,
transitions and export rounding. Narration is about 585 words, roughly 123 words per minute.

## Production rules

* **Screen recordings come from the real prototype only:** the online demo
  (<https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en>) or `resiroute serve`. No mock-ups, no
  AI-generated footage of the product, no AI-generated voices, and no rendered flood imagery that
  the system does not produce. The information kit says AI "must not mislead or misrepresent the
  potential or feasibility of a solution", including through "unrealistic visualisations"
  ([information kit, English PDF](https://drive.google.com/uc?export=download&id=1m5S2dHJeK7frlbzJ6c-nEWQDwMUg9jVp)).
* **Record the dashboard in English** (`#lang=en` in every URL, or the TR / EN switch in the top
  bar). Tab and panel names used below are the English labels: *Decision*, *Approval queue* (on the
  *Decision* tab), *Outputs*, *Validation*, *Measured: Istanbul*.
* **Keep the dashboard's synthetic-data label ("synthetic demo") visible** in every dashboard shot.
  When a shot shows synthetic data, add a lower-third caption: *"Synthetic demonstration data"*.
  The synthetic map is drawn on a plain background with no street basemap; keep its attribution
  "Road network: synthetic lattice (not real streets)" in frame. Only the *Measured: Istanbul* view
  has a basemap (credited to Esri, OpenStreetMap (ODbL) and the Copernicus DEM).
* **Decisions in the online demo live only in the browser tab** and are lost on reload. Record
  scene 7 in one take without reloading, or record it with `resiroute serve`.
* **News footage of the October 2026 flood:** use only material we have a licence for, or show
  headlines as cited text cards with source and date. Do not use third-party video without
  permission ("Music, stock footage and other third-party content must be copyright-free or
  appropriately licensed").
* **Music:** copyright-free only. Note the track and its licence in CHECKLIST.md (C7).
* **Measured results (cues 44–45):** fill them in from `docs/validation/istanbul-oct2026.json`
  **after** the frozen run (`python scripts/fill_results.py`). If the run is not finished before
  the deadline, use the fallback text in §3. Never record a number that is not in that file.

## 1. Scene plan

| # | Time | Scene | On screen / demo action | Cues |
|---|---|---|---|---|
| 1 | 0:00–0:17 | Hook | Text cards: "13–15 Oct 2026 · Istanbul · up to 269.5 mm (AKOM, 30 gauges)", "Şile Road, 15 Oct 00:30: vehicles swept away (İndigo Dergisi live blog)", each with source and date. Team on camera for cue 4 (4 s) | 1–4 |
| 2 | 0:17–0:48 | The idea | Animated depth ladder (from `docs/assets/banner.svg`): one water line at 0.34 m, vehicle silhouettes with limits 0.20 / 0.30 / 0.50 m; sources appear as captions (Ford Transit manual; ARR Project 10) | 5–10 |
| 3 | 0:48–1:26.5 | Demo 1: ambulance view | Browser opens `…/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0707h`. Zoom to the synthetic label. Click link L0707h; the depth ladder panel opens. Highlight the rows for ambulance (closed), car (likely closed: median depth 0.345 m, P(blocked) 0.618) and SUV (no known obstruction). Caption: "The system never says 'safe'" | 11–17 |
| 4 | 1:26.5–1:45.5 | Demo 2: car view | Switch vehicle selector to car (`#lang=en&vehicle=car&link=L0707h`). Point to the red box at the top of the *Decision* tab: "14 links open for SUV, closed or likely closed for ambulance". Likely-closed links are dashed; the hazard box reads "Flood (rainfall scenario)" | 18–20 |
| 5 | 1:45.5–2:31.5 | How it works | Architecture diagram (README "How it works" Mermaid, exported as an image). Then a short screen recording of `docs/METHODOLOGY.md` §2–4 equations, highlighted one by one: SCS-CN, ponding, `P_exceed`, status table | 21–28 |
| 6 | 2:31.5–3:02 | Decision | *Decision* tab: coverage table (86.6 → 76.2 → 100 %, dashboard demo scenario: 50-year scenario after the step-up, with field reports), map with team moves animated by the dashboard; the queue titles name the vehicle class, districts and nearest facility, not engine ids. Caption: "Synthetic team positions" | 29–33 |
| 7 | 3:02–3:39 | Human approval and outputs | *Approval queue* (on the *Decision* tab): type "Duty officer (demo)" and approve the public alert and one of its safety closures (without an approved safety closure there is no public SMS). Open *Outputs*: show CAP XML (`<sender>resiroute-demo@example.org</sender>`, `<status>Exercise</status>`, then the four `info` blocks with a `senderName` marked as an exercise example), Waze JSON, SMS (the public text starts with "TATBIKAT - ResiRoute:"; the team text names the vehicle class and both districts). Then show an unapproved output request returning 409 (terminal: `curl -i …/outputs/cap.xml` before approval, recorded with `resiroute serve` in demo mode, i.e. without `RESIROUTE_API_TOKEN`). Show the audit chain panel with `intact: true`. Hold up a printed decision-book page for cue 39 | 34–39 |
| 8 | 3:39–4:15 | Validation | *Validation* tab (synthetic tests A–E, label visible). Then `docs/VALIDATION.md` with the freeze commit hash, then the *Measured: Istanbul* tab or the measured report `docs/validation/istanbul-oct2026.md`: hypothesis rows (top 1 %: model vs B0, then model vs B1) first, then the B0/B1 table. Caption: "Preregistered before scoring" | 40–45 |
| 9 | 4:15–4:39 | Feasibility | Table from FEASIBILITY §3.5/§3.6 as a clean card: "Data licences €0 · Infrastructure + SMS < €2,200/yr (published prices) · 5-yr TCO ≈ €126k (estimate, mostly staff)". Pilot phases timeline (FEASIBILITY §2.2) | 46–49 |
| 10 | 4:39–4:45 | Close | Logo (`docs/assets/logo.svg`), repository URL, online demo URL, "WFEO Hackathon 2027 · Challenge 4" | 50 |

## 2. Narration and subtitles

The subtitle text is the narration word for word. Timecodes are `m:ss.s`.

| Cue | In | Out | Narration / subtitle |
|---:|---|---|---|
| 1 | 0:00.0 | 0:04.5 | On 13–15 October 2026, gauges measured up to 270 mm of rain in Istanbul. |
| 2 | 0:04.5 | 0:08.5 | Underpasses flooded. Cars were swept away on Şile Road. |
| 3 | 0:08.5 | 0:13.0 | We asked one engineering question: which roads could an ambulance still use? |
| 4 | 0:13.0 | 0:17.0 | We are the ResiRoute team, and this is our answer for Challenge 4. |
| 5 | 0:17.0 | 0:21.0 | A road network does not close for everyone at once. |
| 6 | 0:21.0 | 0:24.0 | It closes by vehicle class. |
| 7 | 0:24.0 | 0:30.0 | A panel-van ambulance may wade 20 cm, according to the Ford Transit manual. |
| 8 | 0:30.0 | 0:36.0 | Australian design guidance gives 30 cm for a car and 50 cm for a large SUV. |
| 9 | 0:36.0 | 0:42.0 | So the same road can be open to an SUV and closed to the ambulance. |
| 10 | 0:42.0 | 0:48.0 | Navigation apps and the tools we reviewed do not make this distinction. |
| 11 | 0:48.0 | 0:53.0 | This is our working prototype. It runs in any browser. |
| 12 | 0:53.0 | 0:59.0 | Everything you see here is synthetic and labelled as such on screen. |
| 13 | 0:59.0 | 1:05.0 | This sag in Beykoz holds a median 0.34 m of water in the simulated event. |
| 14 | 1:05.0 | 1:10.0 | The depth ladder compares that depth with each vehicle's limit. |
| 15 | 1:10.0 | 1:16.0 | Closed for the 2x4 ambulance. For a car, 62 % of draws top 0.30 m: likely closed. |
| 16 | 1:16.0 | 1:20.0 | Still no known obstruction for a large SUV. |
| 17 | 1:20.0 | 1:26.5 | Notice: the system never says "safe". Under doubt, a road counts as closed. |
| 18 | 1:26.5 | 1:32.5 | Now the same event, seen as a car. Most of these roads are open. |
| 19 | 1:32.5 | 1:39.5 | Here 14 links are open for an SUV but closed or likely closed for the ambulance. |
| 20 | 1:39.5 | 1:45.5 | A navigation app built for cars would send the ambulance into them. |
| 21 | 1:45.5 | 1:50.5 | How does it work? Four layers, all in open-source Python. |
| 22 | 1:50.5 | 1:57.5 | Plug-ins are designed for free data: EUMETSAT satellite rain, ECMWF forecasts. |
| 23 | 1:57.5 | 2:03.5 | Before the event we compute 216 flood scenarios with SCS curve numbers |
| 24 | 2:03.5 | 2:08.5 | and fill-and-spill ponding at underpasses and sags. |
| 25 | 2:08.5 | 2:15.5 | Monte Carlo sampling turns them into the probability a road is blocked, |
| 26 | 2:15.5 | 2:19.5 | for each of eight vehicle classes. |
| 27 | 2:19.5 | 2:25.5 | During the event, satellite rain only selects the nearest scenario. |
| 28 | 2:25.5 | 2:31.5 | If the observation is uncertain, we step up one return period. |
| 29 | 2:31.5 | 2:37.5 | Who loses access? Each team drives on its own vehicle class's graph. |
| 30 | 2:37.5 | 2:44.5 | Dialysis centres, care homes, maternity units and schools carry higher weights. |
| 31 | 2:44.5 | 2:51.5 | In this demo scenario, 8-minute ambulance coverage drops from 86.6 to 76.2 percent. |
| 32 | 2:51.5 | 2:57.0 | A constrained relocation search proposes three ambulance moves. |
| 33 | 2:57.0 | 3:02.0 | They restore 100 percent coverage in this synthetic scenario. |
| 34 | 3:02.0 | 3:08.0 | But nothing happens yet. The system recommends; it never commands. |
| 35 | 3:08.0 | 3:14.0 | The duty operator types a name and approves the alert and one closure. |
| 36 | 3:14.0 | 3:21.0 | Only then do CAP 1.2 alerts in four languages, a Waze feed and SMS appear. |
| 37 | 3:21.0 | 3:27.0 | Unapproved items are refused in code. The API returns HTTP 409. |
| 38 | 3:27.0 | 3:33.0 | Each decision is added to a SHA-256 hash chain, so edits are detectable. |
| 39 | 3:33.0 | 3:39.0 | Without power or internet, the printed decision book holds 18 scenarios. |
| 40 | 3:39.0 | 3:45.0 | Does the model work? Our synthetic tests show the method runs end to end. |
| 41 | 3:45.0 | 3:51.0 | They are not proof. So we set a measured test on the October event |
| 42 | 3:51.0 | 3:57.0 | and freeze it before scoring: 30 AKOM gauges, the real OSM network |
| 43 | 3:57.0 | 4:02.0 | and six reported flooded roads, each checked against an archived source. |
| 44 | 4:02.0 | 4:09.0 | Preregistered test, top 1 % of links vs. chance: not supported (p = 0.763). |
| 45 | 4:09.0 | 4:15.0 | Vs. the underpass rule: not supported. Top 20: model 17 %, rule 0 %. |
| 46 | 4:15.0 | 4:21.0 | Is it affordable? All hazard data is free: EUMETSAT, ECMWF, OSM, Copernicus. |
| 47 | 4:21.0 | 4:27.0 | Hosting and SMS at published prices cost under 2,200 euros a year. |
| 48 | 4:27.0 | 4:33.0 | We estimate a five-year cost of about 126,000 euros, mostly staff time. |
| 49 | 4:33.0 | 4:39.0 | Our next step is to propose a 12-month shadow pilot to Istanbul's AKOM. |
| 50 | 4:39.0 | 4:45.0 | ResiRoute: the right road for the right vehicle. Thank you. |

### Traceability of spoken claims

| Cue | Claim | Source |
|---|---|---|
| 1 | Up to 270 mm (269.5 mm, Beykoz, 13 Oct 00:00 – 15 Oct 07:30 TRT) | `src/resiroute/data/istanbul/rain_stations.csv`; AA via SOURCES.md |
| 2 | Underpass flooded (Pendik); vehicles swept away on Şile Yolu | SOURCES.md, event window row 8 (İndigo Dergisi live blog, archived) |
| 7–8 | 0.20 / 0.30 / 0.50 m | `core/vehicles.py`; TECHNICAL_DESIGN §1 (Ford Transit manual, ARR Project 10) |
| 13–19 | Median depth 0.345 m and P(blocked) 0.618 for a car at L0707h; 14 links open for an SUV but closed or likely closed for the 2x4 ambulance | Dashboard snapshot (`web/demo/snapshot.js`); JURY_GUIDE minutes 1–2; README "Key results" (synthetic) |
| 22 | Plug-ins designed for EUMETSAT and ECMWF data (live connectors: pilot phase 3) | TECHNICAL_DESIGN §3; FEASIBILITY §2.2 |
| 23 | 216 scenarios | `flood/scenarios.py`; README |
| 31–33 | 86.6 → 76.2 → 100 %, three ambulance moves (dashboard demo scenario) | README "Key results" (synthetic) |
| 37 | HTTP 409 | `api/app.py` (CAP and Waze endpoints), docs/API.md |
| 39 | 18 scenarios | `cli.py` decision-book default ("18-page core set") |
| 42 | 30 AKOM gauges | `rain_stations.csv` |
| 43 | Six reported flooded roads, each checked against an archived source | `flooded_points.geojson` (`verified_by`, archive URLs); SOURCES.md |
| 44–45 | Measured results; one hit = 1/6 ≈ 17 percentage points | `docs/validation/istanbul-oct2026.json` (after freezing) |
| 47–48 | < €2,200 / yr; ≈ €126k | FEASIBILITY §3.5–3.6 (published prices; staff cost is an estimate) |

## 3. Fallback for cues 44–45 (if the measured run is not finished)

Keep the same timing. Change both the narration and the SRT:

| Cue | Fallback text (subtitle lines) |
|---:|---|
| 44 | The scoring run uses the frozen file. / Its result is published whatever it is. |
| 45 | The repository shows the freeze commit / and the preregistered hypothesis. |

## 4. Recording checklist

* Screen resolution 1920×1080, browser zoom 125 % so map labels can be read.
* Open every dashboard URL with `#lang=en`.
* Record each scene separately, then edit to the timecodes above.
* Run `resiroute serve` with a fresh audit log so the chain starts at entry 0 on camera.
* Check the final cut length: target **4:45**, never more than **5:00** (CHECKLIST.md, U2).
