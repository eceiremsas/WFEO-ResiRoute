# ResiRoute: 5-minute video script

**Deliverable:** 5-minute video, English narration, burned-in or uploaded English subtitles
([hackathon page](https://worldengineeringday.net/hackathon/): "Videos may be recorded in another
language but must include English subtitles"). Subtitle file:
[video_subtitles_en.srt](video_subtitles_en.srt). It has 50 cues, matches the timecodes below, uses
at most 2 lines of 42 characters per cue, and reads at no more than 17 characters per second.

**Total running time: 5:00.** Narration is about 560 words, roughly 115 words per minute, which
leaves room for pauses during the demo.

## Production rules

* **Screen recordings come from the real prototype only:** the live demo
  (<https://eceiremsas.github.io/WFEO-ResiRoute/>) or `resiroute serve`. No mock-ups, no
  AI-generated footage of the product, and no rendered flood imagery that the system does not
  produce. The hackathon rules say AI "must not mislead or misrepresent the potential or
  feasibility of a solution" and forbid "unrealistic visualisations"
  ([information kit](https://worldengineeringday.net/hackathon/)).
* **Keep the dashboard's synthetic-data label ("sentetik demo") visible** in every dashboard shot. When a shot shows
  synthetic data, add a lower-third caption: *"Synthetic demonstration data"*.
* **The dashboard UI is in Turkish.** Add an English caption for each tab when it first appears:
  *Karar* = Decision, *Onay kuyruğu* = Approval queue, *Dağıtım* = Distribution,
  *Doğrulama* = Validation.
* **News footage of the October 2026 flood:** use only material we have a licence for, or show
  headlines as cited text cards with source and date. Do not use third-party video without
  permission ("Music, stock footage and other third-party content must be copyright-free or
  appropriately licensed").
* **Music:** copyright-free only. Note the track and its licence in CHECKLIST.md.
* **Measured results (cues 44–45):** fill them in from `docs/validation/istanbul-oct2026.json`
  **after** the frozen run. If the run is not finished before the deadline, use the fallback text
  in §3. Never record a number that is not in that file.

## 1. Scene plan

| # | Time | Scene | On screen / demo action | Cues |
|---|---|---|---|---|
| 1 | 0:00–0:17 | Hook | Text cards: "13–15 Oct 2026 · Istanbul · up to 269.5 mm (AKOM, 30 gauges)", "Şile Road, 15 Oct 00:30: vehicles swept away (İndigo Dergisi live blog)", each with source and date. Team on camera for cue 4 (5 s) | 1–4 |
| 2 | 0:17–0:49 | The idea | Animated depth ladder (from `docs/assets/banner.svg`): one water line at 0.34 m, vehicle silhouettes with limits 0.20 / 0.30 / 0.50 m; sources appear as captions (Ford Transit manual; ARR Project 10) | 5–10 |
| 3 | 0:49–1:30 | Demo 1: ambulance view | Browser opens `…/WFEO-ResiRoute/#vehicle=ambulance_2x4&link=L0707h`. Zoom to the synthetic label. Click link L0707h; the depth ladder panel opens. Highlight the rows for ambulance (closed), car (likely closed) and SUV (no known obstruction). Caption: "The system never says 'safe'" | 11–17 |
| 4 | 1:30–1:50 | Demo 2: car view | Switch vehicle selector to car (`#vehicle=car&link=L0707h`). Point to the red box top right: "14 links open for SUV, closed for ambulance" | 18–20 |
| 5 | 1:50–2:40 | How it works | Architecture diagram (README "How it works" Mermaid, exported as an image). Then a short screen recording of `docs/METHODOLOGY.md` §2–4 equations, highlighted one by one: SCS-CN, ponding, `P_exceed`, status table | 21–28 |
| 6 | 2:40–3:12 | Decision | *Karar* tab: coverage table (86.6 → 76.2 → 100 %), map with team moves animated by the dashboard. Caption: "Synthetic team positions" | 29–33 |
| 7 | 3:12–3:49 | Human approval and outputs | *Onay kuyruğu*: type "Duty officer (demo)" and approve the public alert and one closure. Open *Dağıtım*: show CAP XML (scroll to the four `info` blocks), Waze JSON, SMS. Then show an unapproved output request returning 409 (terminal: `curl -i …/outputs/cap.xml` before approval, recorded with `resiroute serve`). Show the audit chain panel with `intact: true`. Hold up a printed decision-book page for cue 39 | 34–39 |
| 8 | 3:49–4:25 | Validation | *Doğrulama* tab (synthetic tests A–E, label visible). Then `docs/PREREGISTRATION.md` with the freeze commit hash, then the measured report `docs/validation/istanbul-oct2026.md`: recall@20, CI, B0/B1 table. Caption: "Preregistered before scoring" | 40–45 |
| 9 | 4:25–4:50 | Feasibility | Table from FEASIBILITY §3.5/§3.6 as a clean card: "Data licences €0 · Infrastructure + SMS < €2,200/yr (published prices) · 5-yr TCO ≈ €126k (estimate, mostly staff)". Pilot phases timeline (FEASIBILITY §2.2) | 46–49 |
| 10 | 4:50–5:00 | Close | Logo (`docs/assets/logo.svg`), repository URL, live demo URL, "WFEO Hackathon 2027 · Challenge 4" | 50 |

## 2. Narration and subtitles

The subtitle text is the narration word for word. Timecodes are `m:ss.s`.

| Cue | In | Out | Narration / subtitle |
|---:|---|---|---|
| 1 | 0:00.0 | 0:04.5 | On 13–15 October 2026, gauges measured up to 270 mm of rain in Istanbul. |
| 2 | 0:04.5 | 0:08.5 | Underpasses flooded. Cars were swept away on Şile Road. |
| 3 | 0:08.5 | 0:13.0 | We asked one engineering question: which roads could an ambulance still use? |
| 4 | 0:13.0 | 0:17.0 | We are the ResiRoute team, and this is our answer for Challenge 4. |
| 5 | 0:17.0 | 0:22.0 | A road network does not close for everyone at once. |
| 6 | 0:22.0 | 0:25.0 | It closes by vehicle class. |
| 7 | 0:25.0 | 0:31.0 | A panel-van ambulance may wade 20 cm, according to the Ford Transit manual. |
| 8 | 0:31.0 | 0:37.0 | Australian design guidance gives 30 cm for a car and 50 cm for a large SUV. |
| 9 | 0:37.0 | 0:43.0 | So the same road can be open to an SUV and closed to the ambulance. |
| 10 | 0:43.0 | 0:49.0 | Navigation apps and the tools we reviewed do not make this distinction. |
| 11 | 0:49.0 | 0:54.0 | This is our working prototype. It runs in any browser. |
| 12 | 0:54.0 | 1:00.0 | Everything you see here is synthetic and labelled as such on screen. |
| 13 | 1:00.0 | 1:06.0 | This sag in Beykoz holds 0.34 m of water in the simulated event. |
| 14 | 1:06.0 | 1:12.0 | The depth ladder compares that depth with each vehicle's limit. |
| 15 | 1:12.0 | 1:18.0 | Closed for the 2x4 ambulance. Likely closed for a car. |
| 16 | 1:18.0 | 1:23.0 | Still no known obstruction for a large SUV. |
| 17 | 1:23.0 | 1:30.0 | Notice: the system never says "safe". Under doubt, a road counts as closed. |
| 18 | 1:30.0 | 1:36.0 | Now the same event, seen as a car. Most of these roads are open. |
| 19 | 1:36.0 | 1:43.0 | In this scenario 14 links are open for an SUV but closed for the ambulance. |
| 20 | 1:43.0 | 1:50.0 | A navigation app built for cars would send the ambulance into them. |
| 21 | 1:50.0 | 1:56.0 | How does it work? Four layers, all in open-source Python. |
| 22 | 1:56.0 | 2:03.0 | Hazard plug-ins read free data: EUMETSAT satellite rain, ECMWF forecasts. |
| 23 | 2:03.0 | 2:10.0 | Before the event we compute 216 flood scenarios with SCS curve numbers |
| 24 | 2:10.0 | 2:16.0 | and fill-and-spill ponding at underpasses and sags. |
| 25 | 2:16.0 | 2:23.0 | Monte Carlo sampling turns them into the probability a road is blocked, |
| 26 | 2:23.0 | 2:27.0 | for each of eight vehicle classes. |
| 27 | 2:27.0 | 2:34.0 | During the event, satellite rain only selects the nearest scenario. |
| 28 | 2:34.0 | 2:40.0 | If the observation is uncertain, we step up one return period. |
| 29 | 2:40.0 | 2:46.0 | Who loses access? Each team drives on its own vehicle class's graph. |
| 30 | 2:46.0 | 2:53.0 | Dialysis centres, care homes, maternity units and schools carry higher weights. |
| 31 | 2:53.0 | 3:00.0 | Here, 8-minute ambulance coverage drops from 86.6 to 76.2 percent. |
| 32 | 3:00.0 | 3:07.0 | A constrained relocation search proposes three ambulance moves. |
| 33 | 3:07.0 | 3:12.0 | They restore 100 percent coverage in this synthetic scenario. |
| 34 | 3:12.0 | 3:18.0 | But nothing happens yet. The system recommends; it never commands. |
| 35 | 3:18.0 | 3:24.0 | The duty operator types a name and approves the alert and one closure. |
| 36 | 3:24.0 | 3:31.0 | Only then do CAP 1.2 alerts in four languages, a Waze feed and SMS appear. |
| 37 | 3:31.0 | 3:37.0 | Unapproved items are refused in code. The API returns HTTP 409. |
| 38 | 3:37.0 | 3:43.0 | Each decision is added to a SHA-256 hash chain, so edits are detectable. |
| 39 | 3:43.0 | 3:49.0 | Without power or internet, the printed decision book holds 18 scenarios. |
| 40 | 3:49.0 | 3:55.0 | Does the model work? Our synthetic tests show the method runs end to end. |
| 41 | 3:55.0 | 4:01.0 | They are not proof. So we fix a measured test on the October event |
| 42 | 4:01.0 | 4:07.0 | and freeze it before scoring: 30 AKOM gauges, the real OpenStreetMap network, |
| 43 | 4:07.0 | 4:12.0 | and road flooding reports, each checked against an archived source. |
| 44 | 4:12.0 | 4:19.0 | Recall at 20 was {{RESULT:A.recall_at_k.20}}, interval {{RESULT:A.ci95}}. |
| 45 | 4:19.0 | 4:25.0 | Against the underpass-and-rain baseline: {{RESULT:hypothesis_supported}}. |
| 46 | 4:25.0 | 4:31.0 | Is it affordable? All hazard data is free: EUMETSAT, ECMWF, OSM, Copernicus. |
| 47 | 4:31.0 | 4:38.0 | Hosting and SMS at published prices cost under 2,200 euros a year. |
| 48 | 4:38.0 | 4:44.0 | We estimate a five-year cost of about 126,000 euros, mostly staff time. |
| 49 | 4:44.0 | 4:50.0 | Our next step is to propose a 12-month shadow pilot to Istanbul's AKOM. |
| 50 | 4:50.0 | 5:00.0 | ResiRoute: the right road for the right vehicle. Thank you. |

### Traceability of spoken claims

| Cue | Claim | Source |
|---|---|---|
| 1 | Up to 270 mm (269.5 mm, Beykoz, 13 Oct 00:00 – 15 Oct 07:30 TRT) | `src/resiroute/data/istanbul/rain_stations.csv`; AA via SOURCES.md |
| 2 | Underpass flooded (Pendik); vehicles swept away on Şile Yolu | SOURCES.md, event window row 8 (İndigo Dergisi live blog, archived) |
| 7–8 | 0.20 / 0.30 / 0.50 m | `core/vehicles.py`; proposal §5 sources |
| 13–19 | 0.34 m at L0707h; 14 differential links | JURY_GUIDE minutes 1–2; README "Key results" (synthetic) |
| 23 | 216 scenarios | `flood/scenarios.py`; README |
| 31–33 | 86.6 → 76.2 → 100 %, three ambulance moves | README "Key results" (synthetic) |
| 37 | HTTP 409 | `api/`, docs/API.md |
| 39 | 18 scenarios | `cli.py` decision-book default ("18-page core set") |
| 42 | 30 AKOM gauges | `rain_stations.csv` |
| 44–45 | Measured results | `docs/validation/istanbul-oct2026.json` (after freezing) |
| 47–48 | < €2,200 / yr; ≈ €126k | FEASIBILITY §3.5–3.6 (published prices; staff cost is an estimate) |

## 3. Fallback for cues 44–45 (if the measured run is not finished)

Keep the same timing. Change both the narration and the SRT:

| Cue | Fallback text (subtitle lines) |
|---:|---|
| 44 | The scoring run uses the frozen file. / Its result is published whatever it is. |
| 45 | The repository shows the freeze commit / and the preregistered hypothesis. |

## 4. Recording checklist

* Screen resolution 1920×1080, browser zoom 125 % so map labels can be read.
* Record each scene separately, then edit to the timecodes above.
* Run `resiroute serve` with a fresh audit log so the chain starts at entry 0 on camera.
* Check the final cut length: **≤ 5:00** (CHECKLIST.md).
