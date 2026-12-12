# ResiRoute: video script (target 4:35)

**Deliverable:** 5-minute video, English narration, burned-in or uploaded English subtitles
([hackathon page](https://worldengineeringday.net/hackathon/): "Videos may be recorded in another
language but must include English subtitles"). Subtitle file:
[video_subtitles_en.srt](video_subtitles_en.srt). It has 48 cues whose text and timecodes are
identical to the table in §2, uses at most 2 lines of 42 characters per cue, reads at no more than
17 characters per second and no cue exceeds 2.5 words per second. These limits and the identity of
script and SRT were checked by script for every cue.

**Total running time: 4:35**: 4 s of rain sound before the first word, narration to 4:27, then an
8 s end card. That leaves 25 s of margin under the official 5 minutes. Narration is 538 words (whitespace-separated, counted on the SRT).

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
  a basemap (OpenStreetMap tiles; credited to OpenStreetMap contributors (ODbL) and the Copernicus DEM).
* **The persona (cues 25–26) is illustrative.** "Mrs A." is a composite, not a real person, as in
  FEASIBILITY §2.4. Keep the caption *"Illustrative persona"* on screen for both cues. Film it on a
  dashboard run where the dialysis centre D1 (synthetic, Beykoz) is shown as not reached within
  8 minutes; in the v1.3 demo scenario D1 is 7.4 min away on the dry network and 17.9 min away in
  the storm. If the recording-day snapshot shows otherwise, use the disability group home E1
  (3.5 → 8.4 min) and change "dialysis three times a week" to fit.
* **Record from a v1.3 build.** Every spoken number below comes from the v1.3 engine. The online
  demo recomputes its snapshot from the engine on `main` at every deployment, and the committed
  `web/demo/snapshot.js` is regenerated with each engine change; before recording, check on screen that the *Decision* tab shows 27 links
  and 83.0 → 33.1 → 50.5 % with two moves. If it does not, record with `resiroute serve` instead.
* **Basemap.** The *Measured: Istanbul* view uses OpenStreetMap tiles (CC BY-SA cartography,
  ODbL data), which may be shown in a video with the attribution "© OpenStreetMap contributors"
  in frame. Figure 1 of the Technical Design (OpenStreetMap and Copernicus data only) remains an
  alternative for cues 38–39.
* **Decisions in the online demo live only in the browser tab** and are lost on reload. Record
  scene 6 in one take without reloading, or record it with `resiroute serve`.
* **News of the October 2026 flood:** show headlines only as cited text cards with source and date.
  Do not use third-party video or photos without a licence ("Music, stock footage and other
  third-party content must be copyright-free or appropriately licensed").
* **No music** (team decision, 2026-12-11): narration only. A rain sound, if used, must be recorded
  by the team or copyright-free, with its licence noted in CHECKLIST.md (C7).
* **Team on camera (cue 4):** names and disciplines in a lower third:
  "Rümeyda SÜRMELİ (team leader) · Ece İrem ŞAŞ · Beyzanur YAVUZ · Rümeysa Esilay SARI ·
  Muratcan AYKAN — Computer Engineering, Recep Tayyip Erdoğan University". Every person shown must accept
  WFEO's right to use and modify the video.
* **Measured results (cues 38–42)** come from the frozen, preregistered run,
  `docs/validation/istanbul-oct2026.json` (tag v1.2.0), which stays the result of record. Never
  record a number that is not in that file. A later rerun with the v1.3 code
  (`docs/validation/istanbul-oct2026-posthoc.md`) is post-hoc, not preregistered, and gives the same
  verdict on both hypotheses; it is shown only as an on-screen caption and never narrated as a
  result.

## 1. Scene plan

| # | Time | Scene | On screen / demo action | Cues |
|---|---|---|---|---|
| 1 | 0:00–0:23 | Hook | 0:00–0:04: black, sound of heavy rain only; text card "Istanbul · 14 October 2026". Cue 1: card "About 4× the October average in Beykoz · İBB AKOM". Cue 2: card "Şile road, 00:30: vehicles swept away · İndigo Dergisi live blog" and "6 people died in Istanbul · Gazete Oksijen, 19 Oct 2026". Cue 3: the depth ladder (`docs/assets/banner.svg`) with the water line rising past the ambulance. Cue 4: team on camera, names in a lower third | 1–4 |
| 2 | 0:23–0:46 | The idea | Animated depth ladder: one water line, vehicle silhouettes with limits 0.20 / 0.30 / 0.50 m; sources only as captions ("Ford Transit owner's manual", "Australian Rainfall and Runoff, Project 10") | 5–9 |
| 3 | 0:46–1:30.5 | Demo: ambulance and car view | Browser opens `…/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0605v`. Zoom to the synthetic label. Click link L0605v (a sag in Beykoz); the depth ladder panel opens. Highlight the rows for the 4x2 ambulance (likely closed: median depth 0.191 m, P(blocked) 0.463 against its 0.20 m limit, a fleet parameter) and the large SUV (no known obstruction, P 0.028). Caption: "The system never says 'safe'". Switch to `vehicle=car`; point to the box "27 links open for SUV, closed or likely closed for the 4x2 ambulance" | 10–18 |
| 4 | 1:30.5–1:53 | How it works (22.5 s) | One animated diagram, no equations on screen: a shelf of 288 flood maps ("before the storm"), a rain gauge picking one ("during the storm"), an arrow to the next worse map ("under doubt"), then the depth ladder repeated for eight vehicles | 19–22 |
| 5 | 1:53–2:36 | Who loses access | *Decision* tab: facility icons on the map. Cues 25–26: zoom on dialysis centre D1, caption "Illustrative persona". Then the coverage table (83.0 → 33.1 → 50.5 %, dashboard demo scenario: 50-year scenario after the step-up, with field reports) and the two team moves animated by the dashboard. Cue 29: zoom on Beykoz (8.9 % covered in the storm, 25.3 % after the moves) and its torrent roads. Caption: "Synthetic team positions" | 23–29 |
| 6 | 2:36–3:13 | Human approval and outputs | *Approval queue*: type "Duty officer (demo)", choose the role "Governorship / AFAD", approve one safety closure, then open the public alert: the dialog previews the SMS (Turkish only), the CAP alert (four languages) and Waze texts with the area, the named roads and a recipient estimate; type CONFIRM. Open *Outputs*: the draft alert marked "Exercise", the Waze feed and the SMS. On screen only, not spoken: an unapproved request refused with HTTP 409 (`curl -i …/outputs/cap.xml` before approval, `resiroute serve` in demo mode), and the decision-log panel with `intact: true`. Hold up a printed decision-book page for cue 35 | 30–35 |
| 7 | 3:13–3:54 | Proof and lesson | Cues 36–37: a card with the test B table on the dashboard storm (VALIDATION.md; label "Synthetic" visible): plan from the forecast 50.6 %, plan made during the storm 50.5 %, random moves 35.6 %, no moves 33.1 %; caption on cue 37: "Real ECMWF day-ahead forecast for 14 Oct 2026: a 2-year storm everywhere". Then `docs/validation/istanbul-oct2026.md`. Cues 38–39: the map of the six points (Figure 1 of the Technical Design). Cue 40 caption: "Top 1 % = 519 of 51,865 road links". Cues 41–42 caption: "Preregistered before scoring · result negative · a post-hoc rerun with the v1.3 code, not preregistered, gives the same verdict" | 36–42 |
| 8 | 3:54–4:16 | Scale and cost | World map with the Meteosat disk and OpenStreetMap coverage; then a clean card: "Data licences €0 · Printed decision book (Tier 0), Accra ≈ €1,400/yr, set-up ≈ 3 person-months · Full system, Istanbul ≈ €55,200/yr, 5-yr ≈ €389,200, set-up 4–7 person-months · Pays off over the free underpass rule only if ≈ 10 emergency vehicles/yr are kept out of flood water on roads the rule does not watch (range 9–28) (all estimates, mostly staff)" | 43–46 |
| 9 | 4:16–4:35 | Ask and close | Card: "After a 3–9-month agreement phase: 12-month shadow pilot · AKOM: a demo walkthrough with a shift lead · İSKİ / İBB: underpass inventory and SCADA levels · İl Sağlık SKKM: ambulance fleet mix". Then the logo, repository URL, online demo URL, "WFEO Hackathon 2027 · Challenge 4", held to 4:35 | 47–48 |

## 2. Narration and subtitles

The subtitle text is the narration word for word. Timecodes are `m:ss.s`. Nothing is spoken from
0:00 to 0:04 (rain sound only).

| Cue | In | Out | Narration / subtitle |
|---:|---|---|---|
| 1 | 0:04.0 | 0:09.0 | Istanbul, October 2026. Four times October's normal rain fell in a day. |
| 2 | 0:09.0 | 0:13.5 | Underpasses filled. Cars were swept away. Six people died. |
| 3 | 0:13.5 | 0:17.5 | Twenty centimetres of water stops a panel-van ambulance. |
| 4 | 0:17.5 | 0:23.0 | Which roads can it still use tonight? We built ResiRoute to answer that. |
| 5 | 0:23.0 | 0:27.0 | A road network does not close for everyone at once. |
| 6 | 0:27.0 | 0:30.0 | It closes by vehicle class. |
| 7 | 0:30.0 | 0:35.0 | A large SUV stays stable in fifty centimetres; a car in thirty. |
| 8 | 0:35.0 | 0:41.0 | So one road can be open to an SUV and closed to the ambulance. |
| 9 | 0:41.0 | 0:46.0 | The navigation tools we reviewed do not document this distinction. |
| 10 | 0:46.0 | 0:50.5 | This is our working prototype. It runs in any browser. |
| 11 | 0:50.5 | 0:55.0 | Everything here is synthetic and labelled as such on screen. |
| 12 | 0:55.0 | 1:00.5 | This synthetic dip, labelled Beykoz, holds about 19 centimetres of water. |
| 13 | 1:00.5 | 1:05.0 | The depth ladder compares that depth with each vehicle's limit. |
| 14 | 1:05.0 | 1:10.5 | The 4x2 ambulance: likely closed. Almost half the simulations exceed 20 cm. |
| 15 | 1:10.5 | 1:14.0 | Still no known obstruction for a large SUV. |
| 16 | 1:14.0 | 1:19.0 | The system never says "safe". Missing data means likely closed. |
| 17 | 1:19.0 | 1:25.5 | Here 27 roads are open for an SUV but likely closed for the ambulance. |
| 18 | 1:25.5 | 1:30.5 | A map built for cars could send the ambulance into them. |
| 19 | 1:30.5 | 1:36.5 | Before the storm, we pre-compute 288 possible floods for this network. |
| 20 | 1:36.5 | 1:42.5 | During the storm, observed rain picks the closest one. |
| 21 | 1:42.5 | 1:47.5 | If the rain is uncertain, we assume the next worse one. |
| 22 | 1:47.5 | 1:53.0 | Each road gets a chance of being blocked, for each of eight vehicles. |
| 23 | 1:53.0 | 1:59.0 | Who loses access? Each team drives on its own vehicle's map. |
| 24 | 1:59.0 | 2:06.0 | Coverage counts people; care homes, group homes and dialysis count more. |
| 25 | 2:06.0 | 2:12.0 | Take Mrs A., an illustrative person: dialysis three times a week. |
| 26 | 2:12.0 | 2:18.5 | If she collapses there tonight, a 4x2 ambulance cannot reach her in 8 minutes. |
| 27 | 2:18.5 | 2:25.0 | In this demo, 8-minute ambulance coverage falls from 83 to 33 percent. |
| 28 | 2:25.0 | 2:31.0 | Two moves made during the storm bring it back only to about half. |
| 29 | 2:31.0 | 2:36.0 | Beykoz stays largely cut off by its steep torrent roads. |
| 30 | 2:36.0 | 2:42.0 | But nothing happens yet. The system recommends; it never commands. |
| 31 | 2:42.0 | 2:48.0 | The duty officer gives a name and role and types CONFIRM for the alert. |
| 32 | 2:48.0 | 2:55.0 | Only then: a public alert in four languages, a Waze feed, crew SMS. |
| 33 | 2:55.0 | 3:01.0 | The software refuses anything a person has not approved, |
| 34 | 3:01.0 | 3:07.0 | and every decision is logged so it cannot be quietly changed. |
| 35 | 3:07.0 | 3:13.0 | When the power fails, a printed decision book holds 28 scenarios. |
| 36 | 3:13.0 | 3:19.0 | In a synthetic test, a plan from a good forecast kept 51 percent; |
| 37 | 3:19.0 | 3:25.5 | random moves kept 36. But the real forecast saw only a 2-year storm. |
| 38 | 3:25.5 | 3:31.5 | Then, before scoring, we fixed a test on six flood points reported that night: |
| 39 | 3:31.5 | 3:37.5 | three underpasses and three streets, one where a pedestrian died. |
| 40 | 3:37.5 | 3:43.0 | Among its top 519 roads, the model found one of the six places; |
| 41 | 3:43.0 | 3:49.0 | a simple rule, check underpasses where most rain fell, found two. |
| 42 | 3:49.0 | 3:54.0 | The vehicle layers work on either ranking; underpass data will sharpen ours. |
| 43 | 3:54.0 | 3:59.0 | Any city with OpenStreetMap and a disaster centre can start small: |
| 44 | 3:59.0 | 4:04.5 | a printed decision book costs about 1,400 euros a year in Accra. |
| 45 | 4:04.5 | 4:10.0 | The full system in Istanbul costs about 55,200 euros a year to run, |
| 46 | 4:10.0 | 4:16.0 | about 389,200 euros over five years, mostly staff, by our estimate. |
| 47 | 4:16.0 | 4:22.0 | Same water, different answers. Our ask: a shadow pilot with Istanbul's AKOM. |
| 48 | 4:22.0 | 4:27.0 | ResiRoute: the right road for the right vehicle. Thank you. |

### Traceability of spoken claims

| Cue | Claim | Source |
|---|---|---|
| 1 | Four times October's normal rain in a day (AKOM: Beykoz 277.1 mm, 4.1 × the October long-term average) | İBB AKOM, "Aylık toplam yağışın 4 katı bir günde düştü", <https://akom.ibb.istanbul/haberler/aylik-toplam-yagisin-4-kati-bir-gunde-dustu/> (SOURCES.md, rain table) |
| 2 | Underpasses filled; vehicles swept away on the Şile road; six people died in Istanbul (count of İstanbul Valiliği on 19 October; two on the night itself) | SOURCES.md row 8 (İndigo Dergisi live blog, 00:30); Gazete Oksijen, 15 Oct 2026 (SOURCES.md row 11); Al Jazeera, 15 Oct 2026; Gazete Oksijen, 19 Oct 2026 (toll; ERRATA E14) |
| 3, 7 | 20 cm stops a 4x2 panel-van ambulance; 30 cm car, 50 cm large SUV | `core/vehicles.py`; TECHNICAL_DESIGN §2 (Ford Transit manual; ARR Project 10) |
| 9 | The tools we reviewed do not document a vehicle-class distinction | TECHNICAL_DESIGN Annex C.1 ("not documented" does not mean "cannot") |
| 12–17 | Synthetic sag L0605v labelled Beykoz: median depth 0.191 m, spoken "about 19 centimetres"; 4x2 ambulance P(blocked) 0.463, spoken "almost half the simulations" (likely closed; 0.20 m is a fleet parameter, TECHNICAL_DESIGN §2), large SUV 0.028 (no known obstruction); 27 links open for a large SUV but likely closed for the 4x2 ambulance (street 15, sag 7, torrent 3, underpass 2) with the stricter 5 % emergency threshold; 15 when both classes use the same 10 % threshold; none "closed", so the narration says "likely closed" | `resiroute demo` on the v1.3 engine (400 draws); README "Key results" (synthetic) |
| 19–22 | 288 scenarios on the demo network (96 per rainfall pattern, 2- to 500-year storms); step up one return period under uncertainty; eight vehicle classes | `flood/scenarios.py`, `flood/selection.py`, `core/vehicles.py` |
| 24 | Coverage counts people; residents of care homes and group homes for people with disabilities, and dialysis patients, weigh more (multipliers per person, assumptions with stated basis) | `network/model.py` (`PERSON_WEIGHTS`); TECHNICAL_DESIGN §5.1 |
| 25–26 | Mrs A. | **Illustrative persona**, not a real person (FEASIBILITY §2.4); facility D1 is synthetic (7.4 min dry, 17.9 min in the storm) |
| 27–29 | 83.0 → 33.1 → 50.5 % people-weighted 8-minute ambulance coverage, spoken rounded (83, 33, "about half"); two ambulance moves, each within 20 minutes and adding at least one point; Beykoz 8.9 % in the storm, 25.3 % after the moves; torrent flow 3.1 m/s, above the 3.0 m/s limit for every vehicle class | `resiroute demo` (synthetic); README "Key results" |
| 31 | Name, role and typed CONFIRM before a public alert is approved | dashboard approval dialog (`web/app.js`, `web/i18n.js` `dlg.word`); a role that is not competent for the item is blocked (API: HTTP 403, `decision/roles.py`); the role is recorded in the audit chain |
| 33 | Unapproved items are refused | `require_approved`; HTTP 409 in `api/app.py`, docs/API.md |
| 34 | Decisions logged so they cannot be quietly changed | SHA-256 hash chain, `decision/audit.py` |
| 35 | 28 scenarios on 50 pages in the default decision book (`north_convective` at all eight return periods, the other patterns at 10, 50 and 100 years, both pump states) | `dissemination/decision_book.py` (`BOOK_RETURN_PERIODS`, `BOOK_FULL_LADDER_PATTERN`) |
| 38–39 | 30 AKOM gauges; six reported flood points (three underpasses, three streets), one of them the place where a pedestrian died (IST05, Dereboyu Caddesi) | `rain_stations.csv`; `flooded_points.geojson`; SOURCES.md |
| 36–37 | Synthetic test B on the dashboard storm (the same storm as cues 27–29): plan from a synthetic forecast at 72–124 % of the storm's depth 50.6 %, spoken 51; random moves 35.6 % (mean of 20), spoken 36; plan made during the storm 50.5 %, no moves 33.1 % (on screen only). The real ECMWF run before the October 2026 storm forecast 3-hour peaks of a 2-year storm everywhere (TECHNICAL_DESIGN §4.2, Annex D.2) | `resiroute validate` on the dashboard storm (synthetic); VALIDATION.md; README "Key results" |
| 40–41 | Top 1 % of links (519 of 51,865): model 1 of 6 points, the rule (underpasses by rain, B1) 2 of 6; neither hypothesis supported | `docs/validation/istanbul-oct2026.json` (frozen run, `primary_hypothesis`, `secondary_hypotheses`); VALIDATION.md. The post-hoc v1.3 rerun (`istanbul-oct2026-posthoc.json`) gives the same top-1 % recall (1 of 6) and the same verdict; it is not preregistered and not narrated |
| 42 | The vehicle-class, coverage and approval layers do not depend on the flood ranking; the city's underpass data is the fix for the ranking | TECHNICAL_DESIGN §4.2; FEASIBILITY §5 (first risk); VALIDATION.md "Interpretation"; PREREGISTRATION §3b |
| 43–44 | Any city with OpenStreetMap and a disaster centre can start small; Tier 0 (printed decision book) ≈ €1,376 a year in Accra, spoken as about 1,400 | TECHNICAL_DESIGN §6; FEASIBILITY §7, §7.2 (estimate at local wages; Tier 0 set-up ≈ 3 person-months per city, the full system 4–7; the person-month estimates are untested, while the unchanged engine ran on Rize's OSM network in a smoke test, `docs/validation/second-city-rize.md`) |
| 45–46 | Full system ≈ €55,209 a year to run (spoken 55,200); 5-year cost ≈ €389,171 (spoken 389,200; range €331,624–524,338) | FEASIBILITY §3.6 (estimate; staff about three quarters) |
| 47 | 12-month shadow pilot with AKOM, after a 3–9-month agreement phase | FEASIBILITY §2, §12; TECHNICAL_DESIGN §9; this is our request; no Istanbul partner has been contacted yet, and support so far is verbal (FEASIBILITY §2.4) |

## 3. Recording checklist

* Screen resolution 1920×1080, browser zoom 125 % so map labels can be read.
* Open every dashboard URL with `#lang=en`.
* Record each scene separately, then edit to the timecodes above.
* Run `resiroute serve` with a fresh audit log so the chain starts at entry 0 on camera.
* Check the final cut length: target **4:35**, never more than **5:00** (CHECKLIST.md, U2).
* After any edit to the narration, regenerate the SRT from the same cue list and re-run the
  subtitle check (identity of script and SRT, 42 characters per line, 17 characters and 2.5 words
  per second).
