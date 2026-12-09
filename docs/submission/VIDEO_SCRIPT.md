# ResiRoute: video script (target 4:35)

**Deliverable:** 5-minute video, English narration, burned-in or uploaded English subtitles
([hackathon page](https://worldengineeringday.net/hackathon/): "Videos may be recorded in another
language but must include English subtitles"). Subtitle file:
[video_subtitles_en.srt](video_subtitles_en.srt). It has 48 cues whose text and timecodes are
identical to the table in §2, uses at most 2 lines of 42 characters per cue, reads at no more than
17 characters per second and no cue exceeds 2.5 words per second. These limits and the identity of
script and SRT were checked by script for every cue.

**Total running time: 4:35**: 4 s of rain sound before the first word, narration to 4:27, then an
8 s end card. That leaves 25 s of margin under the official 5 minutes. Narration is 527 words.

## Production rules

* **Screen recordings come from the real prototype only:** the online demo
  (<https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en>) or `resiroute serve`. No mock-ups, no
  AI-generated footage of the product, no AI-generated voices, and no rendered flood imagery that
  the system does not produce. The hackathon says AI "must not mislead or misrepresent the
  potential or feasibility of your solution", including through "unrealistic visualizations"
  ([hackathon page](https://worldengineeringday.net/hackathon/)).
* **Record the dashboard in English** (`#lang=en` in every URL, or the TR / EN switch in the top
  bar). Tab and panel names used below are the English labels: *Decision*, *Approval queue* (on the
  *Decision* tab), *Outputs*, *Validation*, *Measured: Istanbul*.
* **Keep the dashboard's synthetic-data label ("synthetic demo") visible** in every dashboard shot.
  When a shot shows synthetic data, add a lower-third caption: *"Synthetic demonstration data"*.
  The synthetic map uses real district names on invented roads; keep its attribution "Road
  network: synthetic lattice (not real streets)" in frame. Only the *Measured: Istanbul* view has
  a basemap (credited to Esri, OpenStreetMap (ODbL) and the Copernicus DEM).
* **The persona (cues 25–26) is illustrative.** "Mrs A." is a composite, not a real person, as in
  FEASIBILITY §2.4. Keep the caption *"Illustrative persona"* on screen for both cues. Film it on a
  dashboard run where the dialysis centre D1 (synthetic, Beykoz) is shown as not reached within
  8 minutes; the v1.2.0 snapshot has such runs (D1 at 11.4 min). If the recording-day snapshot has
  none, use the care home C2 and change "dialysis three times a week" and "her centre" to fit.
  <!-- SYNC: model numbers -->
* **Decisions in the online demo live only in the browser tab** and are lost on reload. Record
  scene 6 in one take without reloading, or record it with `resiroute serve`.
* **News of the October 2026 flood:** show headlines only as cited text cards with source and date.
  Do not use third-party video or photos without a licence ("Music, stock footage and other
  third-party content must be copyright-free or appropriately licensed").
* **Music and rain sound:** copyright-free only. Note each track and its licence in CHECKLIST.md
  (C7).
* **Team on camera (cue 4):** names and disciplines in a lower third:
  "[TEAM: name, discipline, university] · [TEAM: …] · [TEAM: …]". Every person shown must accept
  WFEO's right to use and modify the video.
* **Measured results (cues 37–42)** come from the frozen run, `docs/validation/istanbul-oct2026.json`
  (tag v1.2.0). Never record a number that is not in that file. <!-- SYNC: model numbers -->

## 1. Scene plan

| # | Time | Scene | On screen / demo action | Cues |
|---|---|---|---|---|
| 1 | 0:00–0:23 | Hook | 0:00–0:04: black, sound of heavy rain only; text card "Istanbul · 14 October 2026". Cue 1: card "More than 4× the October average in Beykoz · İBB AKOM". Cue 2: card "Şile road, 00:30: vehicles swept away · İndigo Dergisi live blog" and "2 people died · Gazete Oksijen, 15 Oct 2026". Cue 3: the depth ladder (`docs/assets/banner.svg`) with the water line rising past the ambulance. Cue 4: team on camera, names in a lower third | 1–4 |
| 2 | 0:23–0:46 | The idea | Animated depth ladder: one water line, vehicle silhouettes with limits 0.20 / 0.30 / 0.50 m; sources only as captions ("Ford Transit owner's manual", "Australian Rainfall and Runoff, Project 10") | 5–9 |
| 3 | 0:46–1:30.5 | Demo: ambulance and car view | Browser opens `…/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0707h`. Zoom to the synthetic label. Click link L0707h; the depth ladder panel opens. Highlight the rows for ambulance (closed), car (likely closed: median depth 0.345 m, P(blocked) 0.618) and SUV (no known obstruction). Caption: "The system never says 'safe'". Switch to `vehicle=car`; point to the red box "14 links open for SUV, closed or likely closed for ambulance" <!-- SYNC: model numbers --> | 10–18 |
| 4 | 1:30.5–1:53 | How it works (22.5 s) | One animated diagram, no equations on screen: a shelf of 216 flood maps ("before the storm"), a rain gauge picking one ("during the storm"), an arrow to the next worse map ("under doubt"), then the depth ladder repeated for eight vehicles | 19–22 |
| 5 | 1:53–2:36 | Who loses access | *Decision* tab: facility icons on the map. Cues 25–26: zoom on dialysis centre D1, caption "Illustrative persona". Then the coverage table (86.6 → 76.2 → 100 %, dashboard demo scenario: 50-year scenario after the step-up, with field reports) and the team moves animated by the dashboard. Caption: "Synthetic team positions" <!-- SYNC: model numbers --> | 23–29 |
| 6 | 2:36–3:13 | Human approval and outputs | *Approval queue*: type "Duty officer (demo)" and approve the public alert and one of its safety closures. Open *Outputs*: the draft alert marked "Exercise", the Waze feed and the SMS. On screen only, not spoken: an unapproved request refused with HTTP 409 (`curl -i …/outputs/cap.xml` before approval, `resiroute serve` in demo mode), and the decision-log panel with `intact: true`. Hold up a printed decision-book page for cue 35 <!-- SYNC: public text --> | 30–35 |
| 7 | 3:13–3:54 | Proof and lesson | *Validation* tab (synthetic tests, label visible). Then the *Measured: Istanbul* tab or `docs/validation/istanbul-oct2026.md`. Cues 38–39: the map of the six points (Figure 1 of the Technical Design). Cue 40 caption: "Rank 9 is an underpass link within 75 m of the reported point; the link the sources name ranks 83." Cues 41–42 caption: "Preregistered before scoring · result negative" <!-- SYNC: model numbers --> | 36–42 |
| 8 | 3:54–4:16 | Scale and cost | World map with the Meteosat disk and OpenStreetMap coverage; then a clean card: "Data licences €0 · Hosting + SMS < €2,200/yr (published prices) · 5-yr cost ≈ €126k (estimate, mostly staff)" <!-- SYNC: cost (owned by the cost agent) --> | 43–46 |
| 9 | 4:16–4:35 | Ask and close | Card: "12-month shadow pilot · İSKİ underpass data · 112 fleet mix · one AKOM shift lead". Then the logo, repository URL, online demo URL, "WFEO Hackathon 2027 · Challenge 4", held to 4:35 | 47–48 |

## 2. Narration and subtitles

The subtitle text is the narration word for word. Timecodes are `m:ss.s`. Nothing is spoken from
0:00 to 0:04 (rain sound only).

| Cue | In | Out | Narration / subtitle |
|---:|---|---|---|
| 1 | 0:04.0 | 0:09.0 | Istanbul, October 2026. Four times October's normal rain fell in a day. |
| 2 | 0:09.0 | 0:13.5 | Underpasses filled. Cars were swept away. Two people died. |
| 3 | 0:13.5 | 0:17.5 | Twenty centimetres of water stops a standard ambulance. |
| 4 | 0:17.5 | 0:23.0 | Which roads can it still use tonight? We built ResiRoute to answer that. |
| 5 | 0:23.0 | 0:27.0 | A road network does not close for everyone at once. |
| 6 | 0:27.0 | 0:30.0 | It closes by vehicle class. |
| 7 | 0:30.0 | 0:35.0 | A large SUV stays stable in fifty centimetres; a car in thirty. |
| 8 | 0:35.0 | 0:41.0 | So one road can be open to an SUV and closed to the ambulance. |
| 9 | 0:41.0 | 0:46.0 | The navigation tools we reviewed do not document this distinction. |
| 10 | 0:46.0 | 0:50.5 | This is our working prototype. It runs in any browser. |
| 11 | 0:50.5 | 0:55.0 | Everything here is synthetic and labelled as such on screen. |
| 12 | 0:55.0 | 1:00.5 | This synthetic sag, labelled Beykoz, holds a median 0.35 m of water. |
| 13 | 1:00.5 | 1:05.0 | The depth ladder compares that depth with each vehicle's limit. |
| 14 | 1:05.0 | 1:10.5 | 2x4 ambulance: closed. Car: likely closed, 62 % of draws above 0.30 m. |
| 15 | 1:10.5 | 1:14.0 | Still no known obstruction for a large SUV. |
| 16 | 1:14.0 | 1:19.0 | The system never says "safe". Missing data means likely closed. |
| 17 | 1:19.0 | 1:25.5 | Here 14 roads are open for an SUV but closed or likely closed for the ambulance. |
| 18 | 1:25.5 | 1:30.5 | A map built for cars could send the ambulance into them. |
| 19 | 1:30.5 | 1:36.5 | Before the storm, we pre-compute 216 possible floods for the city. |
| 20 | 1:36.5 | 1:42.5 | During the storm, observed rain picks the closest one. |
| 21 | 1:42.5 | 1:47.5 | If the rain is uncertain, we assume the next worse one. |
| 22 | 1:47.5 | 1:53.0 | Each road gets a chance of being blocked, for each of eight vehicles. |
| 23 | 1:53.0 | 1:59.0 | Who loses access? Each team drives on its own vehicle's map. |
| 24 | 1:59.0 | 2:06.0 | Dialysis centres, care homes, maternity units and schools count most. |
| 25 | 2:06.0 | 2:12.0 | Take Mrs A., an illustrative person: dialysis three times a week. |
| 26 | 2:12.0 | 2:18.5 | Tonight, a standard ambulance cannot reach her centre in 8 minutes. |
| 27 | 2:18.5 | 2:25.0 | In this demo, 8-minute ambulance coverage drops from 86.6 to 76.2 percent. |
| 28 | 2:25.0 | 2:31.0 | A relocation search proposes three ambulance moves. |
| 29 | 2:31.0 | 2:36.0 | They restore full coverage in this synthetic scenario. |
| 30 | 2:36.0 | 2:42.0 | But nothing happens yet. The system recommends; it never commands. |
| 31 | 2:42.0 | 2:48.0 | The duty officer types a name and approves the alert and one closure. |
| 32 | 2:48.0 | 2:55.0 | Only then do a draft public alert, a Waze feed and crew SMS appear. |
| 33 | 2:55.0 | 3:01.0 | The software refuses anything a person has not approved, |
| 34 | 3:01.0 | 3:07.0 | and every decision is logged so it cannot be quietly changed. |
| 35 | 3:07.0 | 3:13.0 | When the power fails, a printed decision book holds 18 scenarios. |
| 36 | 3:13.0 | 3:19.0 | Does it work? Our synthetic tests show the method runs end to end. |
| 37 | 3:19.0 | 3:25.5 | So, before scoring, we fixed a test on the real October night: |
| 38 | 3:25.5 | 3:31.5 | 30 rain gauges, Istanbul's road map and six reported flood points, |
| 39 | 3:31.5 | 3:37.5 | three underpasses and three streets, one where a man on foot died. |
| 40 | 3:37.5 | 3:43.0 | Near the flooded İncirli underpass, the model ranked a road 9th of 51,865. |
| 41 | 3:43.0 | 3:49.0 | But a simple rule, check underpasses where most rain fell, found one place more. |
| 42 | 3:49.0 | 3:54.0 | We published that. The fix is the city's underpass data. |
| 43 | 3:54.0 | 3:59.0 | Any city with OpenStreetMap and a disaster centre can run it: |
| 44 | 3:59.0 | 4:04.5 | free data, a laptop, and a printed book when the power fails. |
| 45 | 4:04.5 | 4:10.0 | Hosting and SMS at published prices cost under 2,200 euros a year. |
| 46 | 4:10.0 | 4:16.0 | We estimate about 126,000 euros over five years, mostly staff time. |
| 47 | 4:16.0 | 4:22.0 | Our ask: one rainy season in shadow mode with Istanbul's AKOM. |
| 48 | 4:22.0 | 4:27.0 | ResiRoute: the right road for the right vehicle. Thank you. |

### Traceability of spoken claims

| Cue | Claim | Source |
|---|---|---|
| 1 | Four times October's normal rain in a day (AKOM: Beykoz 277.1 mm, 4.1 × the October long-term average) | İBB AKOM, "Aylık toplam yağışın 4 katı bir günde düştü", <https://akom.ibb.istanbul/haberler/aylik-toplam-yagisin-4-kati-bir-gunde-dustu/> (SOURCES.md, rain table) |
| 2 | Underpasses filled; vehicles swept away on the Şile road; two people died | SOURCES.md row 8 (İndigo Dergisi live blog, 00:30); Gazete Oksijen, 15 Oct 2026 (SOURCES.md row 11); Al Jazeera, 15 Oct 2026 |
| 3, 7 | 20 cm stops a 2x4 panel-van ambulance; 30 cm car, 50 cm large SUV | `core/vehicles.py`; TECHNICAL_DESIGN §2 (Ford Transit manual; ARR Project 10) |
| 9 | The tools we reviewed do not document a vehicle-class distinction | TECHNICAL_DESIGN Annex C.1 ("not documented" does not mean "cannot") |
| 12–17 | Synthetic sag labelled Beykoz, median depth 0.345 m, car P(blocked) 0.618; 14 links open for an SUV but closed or likely closed for the 2x4 ambulance | Dashboard snapshot (`web/demo/snapshot.js`); README "Key results" (synthetic) <!-- SYNC: model numbers --> |
| 19–22 | 216 scenarios; step up one return period under uncertainty; eight vehicle classes | `flood/scenarios.py`, `flood/selection.py`, `core/vehicles.py` |
| 24 | Dialysis, care homes, maternity and schools carry the highest weights | `network/model.py` (`FACILITY_WEIGHTS`); TECHNICAL_DESIGN §5.1 |
| 25–26 | Mrs A. | **Illustrative persona**, not a real person (FEASIBILITY §2.4); facility D1 is synthetic |
| 27–29 | 86.6 → 76.2 → 100 %, three ambulance moves (dashboard demo scenario) | README "Key results" (synthetic) <!-- SYNC: model numbers --> |
| 33 | Unapproved items are refused | `require_approved`; HTTP 409 in `api/app.py`, docs/API.md |
| 34 | Decisions logged so they cannot be quietly changed | SHA-256 hash chain, `decision/audit.py` |
| 35 | 18 scenarios in the decision book | `cli.py` decision-book default |
| 38–39 | 30 AKOM gauges; six reported flood points (three underpasses, three streets), one of them the place where a pedestrian died (IST05, Dereboyu Caddesi) | `rain_stations.csv`; `flooded_points.geojson`; SOURCES.md |
| 40 | A road near the İncirli underpass ranked 9th of 51,865 | `docs/validation/istanbul-oct2026.json`, `first_hit_rank.model.IST02` = 9 on link w1510748507 within the 75 m radius; the nearest link (w875501178) ranks 83 (`points[IST02].nearest_rank`), stated in the on-screen caption <!-- SYNC: model numbers --> |
| 41 | The rule (underpasses by rain) found one place more: 2 of 6 against 1 of 6 in the top 1 % of links | `docs/validation/istanbul-oct2026.json` (`secondary_hypotheses`); VALIDATION.md <!-- SYNC: model numbers --> |
| 42 | The fix is the city's underpass data | VALIDATION.md "Interpretation"; PREREGISTRATION §3b |
| 43–44 | Any city with OpenStreetMap and a disaster centre can run it | TECHNICAL_DESIGN §6; FEASIBILITY §7 (transfer effort is an estimate, not yet tested on a second city) |
| 45–46 | < €2,200 / yr; ≈ €126k over five years | FEASIBILITY §3.5–3.6 (published prices; staff cost is an estimate) <!-- SYNC: cost (owned by the cost agent) --> |
| 47 | Shadow pilot with AKOM | FEASIBILITY §2; this is our request, no partner has agreed yet |

## 3. Recording checklist

* Screen resolution 1920×1080, browser zoom 125 % so map labels can be read.
* Open every dashboard URL with `#lang=en`.
* Record each scene separately, then edit to the timecodes above.
* Run `resiroute serve` with a fresh audit log so the chain starts at entry 0 on camera.
* Check the final cut length: target **4:35**, never more than **5:00** (CHECKLIST.md, U2).
* After any edit to the narration, regenerate the SRT from the same cue list and re-run the
  subtitle check (identity of script and SRT, 42 characters per line, 17 characters and 2.5 words
  per second).
