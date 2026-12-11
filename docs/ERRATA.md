# Errata

**Date: 2026-12-09.** This list records errors found after the preregistration was frozen
(commit 94a59df) in material that is frozen or already published: the preregistration, the
measured data set in `src/resiroute/data/istanbul/` (including `SOURCES.md`) and the frozen
report `docs/validation/istanbul-oct2026.{json,md}`. Those files stay exactly as they were frozen,
so that the preregistered run remains reproducible at tag v1.2.0; the corrections are made here
and in the documents that quote them.

The errors E1–E10 were found by an adversarial fact-check of the submission on 2026-12-09;
E11 and E12 were found by the engineering jury review that started the v1.3 improvement round
and added on 2026-12-10. Every
correction below was re-checked against the repository data or the frozen JSON; the checks are
named in each entry. External sources that were re-read for this list are cited with their URL.

**Overall effect on the frozen result.** None of the entries changes a number in the frozen
report or the verdict on either hypothesis (primary vs B0 and secondary vs B1: **not
supported**). Several of them change how the result should be read; E2 and E6 weaken the one
positive detail (the IST02 hit at rank 9), and E1 says the central rainfall assumption rests on a
wrong argument.

| # | Short title | Affects the frozen numbers? |
|---|---|---|
| E1 | Peak share 0.38: SCS Type II misquoted, MGM 104 mm unsourced | No; the assumption stays, its rationale is wrong |
| E2 | IST02: two underpass links, rank 9 is the neighbouring one | No; reading of the hit weakened |
| E3 | "Road network measured" label | No |
| E4 | Sensitivity shares in SOURCES.md | No |
| E5 | IST05, IST07 and unarchived early reports | No |
| E6 | Who checked the flooded points (`verified_by`) | No; team review done on 2026-12-11 |
| E7 | Gauge positions: label points and approximate rows | No |
| E8 | ERA5-to-gauge ratio | No |
| E9 | Frozen markdown report: test C and reason codes | No (display only) |
| E10 | Network extent: bounding box, Silivri, gauges outside | No; scope of the claim narrowed |
| E11 | Frozen network shards: sag and street defaults cannot hold water; every underpass pumped | No; explains part of the result |
| E12 | Frozen model: whole-storm ponding balance, hyetograph not used | No; explains part of the result |
| E13 | PREREGISTRATION: Beykoz range of press totals | No (rationale text only) |
| E14 | Death toll: two on the night, six in Istanbul by 19 October | No (context text only) |

---

## E1. Peak share 0.38: the SCS Type II argument is wrong and the MGM figure has no source

* **Location:** `docs/PREREGISTRATION.md` §4 ("Why 0.38"), repeated in
  `docs/DATA_AND_LIMITATIONS.md` §4 and `docs/submission/TECHNICAL_DESIGN.md` (assumption table).
* **What it says:** "MGM's Beykoz station recorded 104 mm in its wettest 3 h out of 274.4 mm for
  the event, a share of 0.38" and "The SCS Type II design distribution puts about 0.40 of a 24 h
  depth in its wettest 3 h".
* **What is correct:**
  * The SCS Type II 24-hour distribution puts about **0.59** of the 24 h depth in its wettest 3 h,
    not 0.40. With the TR-55 cumulative values P(10.5 h) ≈ 0.204 and P(13.5 h) ≈ 0.799 the window
    10.5–13.5 h holds ≈ 0.595. A share near 0.38 is roughly the wettest **30 minutes** of the
    curve (11.5–12.0 h: 0.283 → 0.663).
  * The "104 mm in 3 h" has **no source**. The only cited MGM source (AA, 16 Oct 2026,
    https://www.aa.com.tr/tr/gundem/istanbul-sonbaharin-ilk-iki-ayinda-aldigi-yagistan-fazlasini-iki-gunde-gordu/4090741,
    `SOURCES.md` rain-gauge table) gives Beykoz 274.4 mm over 48 h and no 3-hour value. No file in
    the repository, and no commit since the sentence was written (53cb7d9), cites one.
* **Evidence:** `git log -S"104 mm"` finds only 53cb7d9, which adds the sentence without a
  source; the fact-check read the AA article. The TR-55 values are those quoted by the fact-check
  (USDA SCS 1986, *Urban Hydrology for Small Watersheds*, TR-55); the NRCS PDF refused an
  automated download when this list was written, so they were not re-read here.
* **Effect on the frozen result:** none on the numbers; 0.38 remains the frozen assumption of
  the preregistered run and is not changed after the fact. Its rationale, however, does not hold:
  the one design-curve argument, read correctly, points to a **higher** share. If the true
  wettest-3-hour share was higher than 0.38, the model was given too little rain and is biased
  towards **under-prediction** (fewer links exceeding the car threshold). The preregistered
  sensitivity run with share 0.45 (top-1 % recall 33 %, the same as B1) is the only bound on
  this; no run above 0.45 exists, and any such run would be post-hoc.

## E2. IST02: the rank-9 hit is on the neighbouring underpass link; the identified link ranks 83

* **Location:** `src/resiroute/data/istanbul/SOURCES.md`, IST02 row and the paragraph on the
  independent second search; every document that cites "rank 9 of 51,865".
* **What it says:** "OSM way 875501178 under D-100" and "the only road underpass on İncirli
  Caddesi in OSM is way 875501178".
* **What is correct:** the frozen network has **two** underpass links under the D-100 at the
  İncirli junction within IST02's 75 m radius. They are contiguous (they share node n909194429):
  * `w1510748507-0`, 12.2 m, named **İncirli Caddesi** (district Bakırköy). This is the model's
    **rank 9** link and the one that makes IST02 a hit.
  * `w875501178-0`, 30.9 m, named **İzzettin Çalışlar Caddesi** in the network. This is the link
    SOURCES identifies and the point's nearest link; it ranks **83** (B1: 160).
  The statement that 875501178 is the only road underpass on İncirli Caddesi is contradicted by
  the frozen network itself.
* **Nearest-link metric:** the frozen JSON also scores each point by its single nearest link
  (`A_model.nearest_link`, "only the single nearest modelled link of each point counts"). On that
  metric the model's **recall@20 is 0 %** (recall@50 0 %, recall@100 17 %, top 1 % 17 %); B1's is
  0 % at 20, 50 and 100 and 33 % in the top 1 %. The markdown report prints only the top-1 % and
  top-5 % values of this metric.
* **Evidence:** `A_model.top[8]` = `w1510748507-0`; `A_model.points[IST02]`: `nearest_link`
  `w875501178-0`, `nearest_rank` 83, `nearest_rank_B1` 160, 31 candidates of which 2 underpasses;
  link names and districts from `network-0{0,1}.json.gz`.
* **Effect on the frozen result:** none on the numbers. The preregistered snapping rule counts
  every candidate link within the point's radius, so IST02 is a hit under the protocol. But the
  hit is on a 12 m link adjacent to the one the source check identified, so "its one hit is its
  9th link of 51,865" must always be read with "a candidate link within 75 m; the nearest link
  ranks 83; nearest-link recall@20 = 0 %".

## E3. "Road network measured"

* **Location:** frozen report `labels.data`, `labels.network` and `labels.data_tr`; quoted in the
  data-label line of `docs/VALIDATION.md`.
* **What it says:** "road network measured"; the Turkish label reads "yol ağı measured", with the
  English word left untranslated (should be "ölçülmüş").
* **What is correct:** only the network **topology and geometry** (OpenStreetMap ways, state of
  2026-10-12) are measured. Sags, torrent links and slopes are **simulated** from the Copernicus
  GLO-30 DEM, and every catchment, curve number, drainage capacity, pond area and pump value is a
  class-default **assumption** (all 874 underpasses are `pumped: true`).
* **Evidence:** `metadata.json` `provenance` = {network: measured, hydrology_from_dem: simulated,
  default_attributes: assumption, stations_teams: synthetic}; every underpass in the shards has
  `pumped: true`.
* **Effect on the frozen result:** none; labelling only.

## E4. Sensitivity shares in SOURCES.md

* **Location:** `src/resiroute/data/istanbul/SOURCES.md`, "Hourly profile and forecast", Limits
  paragraph (line 168).
* **What it says:** "The preregistered sensitivity runs with fixed shares 0.3, 0.5 and 0.7 test
  this upward uncertainty."
* **What is correct:** the preregistered fixed-share sensitivity runs use **0.30 and 0.45**
  (around the primary 0.38), plus the ERA5 profile rule. There is no 0.5 or 0.7 run.
* **Evidence:** `preregistration.json` `sensitivity.fixed_peak_share` = [0.3, 0.45]; the frozen
  report lists `peak_share=0.3` and `peak_share=0.45` only.
* **Effect on the frozen result:** none.

## E5. IST05 and IST07 sources; two early reports could not be archived

* **Location:** `SOURCES.md` flooded-point table; documents that call the six points "flooded
  roads" checked against an archived source.
* **What it says / what is correct:**
  * **IST05** (Dereboyu Caddesi) is a **pedestrian incident**. SOURCES summarises it as "a person
    fell into floodwater … and died". Gazete Oksijen's entry of 15 Oct 01:52 TRT says S.Y.,
    crossing the road, slipped ("ayağının kayması sonucu düşerek"), hit the head on the kerb
    ("başını kaldırıma çarptı") and could not get out of the water pooled on the road ("Yoldaki
    su birikintisinden çıkamayan S.Y."). It meets the preregistered inclusion rule (water on the
    carriageway), as SOURCES says, but it is not a report of a road impassable to vehicles.
    **Age and sex (checked 2026-12-11):** the age 34 is stated by Gazete Oksijen (15 Oct) and by
    Posta/DHA ("S.Y. (34)"); Evrensel (18 Oct) gives the full name and the same age. No source
    states the person's sex in words, so the documents keep "34-year-old pedestrian" and do not
    repeat the name (CHECKLIST C8).
  * **IST07** (Şile Otoyolu): the source (Posta/DHA, 14 Oct 22:09 TRT) says vehicles were
    **trapped** ("Yolda ilerlemekte güçlük çeken bazı araçlar suda mahsur kaldı"), not swept away.
    The "vehicles swept away on Şile Road" wording in the video script comes from a different
    source (İndigo live blog, 15 Oct 00:30, `SOURCES.md` event-window row 8) and must not be read
    as describing IST07.
  * **Unarchived early reports:** for IST01 and IST03 the earliest reports (Net Haber, 17:24 and
    12:15 TRT) **could not be archived** and are not used; later archived reports (AA, İHA via
    Ensonhaber) are the sources of record. SOURCES' opening note ("One page could not be archived
    (row 4)") understates this.
* **Evidence:** https://gazeteoksijen.com/turkiye/istanbulda-dun-neler-yasandi-41-yilin-en-siddetli-yagisinda-2-kisi-hayatini-kaybetti-292720
  and https://www.posta.com.tr/gundem/sile-yolunda-araclar-mahsur-kaldi-nevzat-demir-tesislerinin-onu-kilitlendi-3051764,
  both re-read on 2026-12-09; SOURCES IST01 and IST03 rows.
* **Effect on the frozen result:** none on the numbers; IST05 and IST07 are misses for every
  ranking. The six points should be described as "six reported flooded points (three underpasses,
  three streets, one of them a pedestrian incident)". Whether IST05 should count is not re-decided
  after the freeze.

## E6. Who checked the flooded points: `verified_by`

* **Location:** `flooded_points.geojson` (`verified_by` on all six points); `SOURCES.md` lines
  78–82; `PREREGISTRATION.md` §4, inclusion table ("Checked by hand against the source"); the
  v1.2.0 entry of `CHANGELOG.md` (corrected there); documents that say each point was "checked by
  hand" or that the team checked all data.
* **What it says:** `verified_by` = "Claude for B. Yavuz (archived-source and OSM check,
  2026-12-08)"; elsewhere "checked by hand against its archived source and against OSM".
* **What is correct:** the archived-source and OSM checks of the six points were **delegated to
  an AI assistant (Claude)** by the technical lead; they were **not** done by a team member.
  `verified_by` records this correctly; documents that say "by hand" or "by the team" do not.
* **Effect on the frozen result:** none on the numbers.
* **Team review (2026-12-11):** Ece İrem ŞAŞ reviewed the six points (archived copy, quoted sentence, event
  date, OSM position), using the record in `docs/submission/G7_POINT_CHECK.md`; all six match. The
  only difference noted is the publication time of IST01: the archived AA page says 20:54 TRT, the
  data 20:45 TRT; both are inside the event window. `verified_by` in the frozen file is not changed,
  because its SHA-256 is fixed in the preregistration.

## E7. Gauge positions: label points and approximate rows

* **Location:** `SOURCES.md`, "Coordinates" paragraph (lines 149–150).
* **What it says:** "Five are district label points and may be several kilometres off; two
  (Çatalca Radar Sahası, Kartal İstanbul Bölge) are district placeholders."
* **What is correct:** **nine** rows of `rain_stations.csv` are OSM district label points (two
  of them, Çatalca Radar Sahası and Kartal İstanbul Bölge, are placeholders for sites not found),
  and **19 of the 30** gauge positions are marked approximate.
* **Evidence:** `rain_stations.csv` `location_note`: 9 rows contain "OSM label point", 19 begin
  with "approximate".
* **Effect on the frozen result:** none on the inputs as frozen; approximate positions move
  Thiessen zone boundaries, not the measured totals.

## E8. ERA5-to-gauge ratio

* **Location:** `SOURCES.md` (line 166) and `PREREGISTRATION.md` §4.
* **What it says:** ERA5 sums "are 2 to 4 times smaller than the gauge totals" ("2–4 times").
* **What is correct:** the ratio gauge total / ERA5 sum over the accumulation period ranges from
  **0.81 to 4.4**. Five gauges (Hadımköy 0.81, Terkos 0.85, Arnavutköy Terkos Barajı 0.86,
  Çatalca 0.87, Çatalca Radar Sahası 0.92) have a total smaller than the ERA5 sum; Beykoz has the
  largest ratio (4.4).
* **Evidence:** `rain_stations.csv` totals divided by the sum of `rain_profile_hourly.csv` for
  2026-10-12T21Z–2026-10-15T04Z at each gauge (0.80–4.28 if the hour starting 04Z is counted
  whole). Read-only check, not a model run.
* **Effect on the frozen result:** none; the profile rule is only a sensitivity run.

## E9. Frozen markdown report: test C prints "None"; one reason code for all misses

* **Location:** `docs/validation/istanbul-oct2026.md`.
* **What it says:** under "C. Sensitivity to the OSM tunnel/bridge correction" the report prints
  "- None"; all five missed points carry the reason code `not_low_point` ("not a modelled low
  point (local drain blockage not represented)").
* **What is correct:** test C ran (`C_dem_correction.status` = ok): recall@20 17 % with the
  correction, 0 % without, IST02 lost without it. The reason code is inaccurate for IST01 (it has
  an underpass link, which the model leaves dry under the zone rain) and IST03 (no
  underpass-tagged link within its radius in OSM as of 12 October).
* **Evidence:** frozen JSON `C_dem_correction` and `A_model.missed`; candidate kinds in
  `A_model.points`.
* **Effect on the frozen result:** none; a display bug in `to_markdown` and a coarse reason code.
  The JSON is the record. Already noted in `docs/VALIDATION.md`.
* **Status:** the display bug is fixed in the code after the freeze (commit 3186775,
  "fix(validation): print the test C result in the measured report"); a report written by the
  current code prints the test C values. The frozen report itself is left unedited. The reason
  code is unchanged.

## E10. Network extent: a bounding box, not the whole province

* **Location:** documents that call the measured network "citywide" or "38 districts" without
  qualification.
* **What is correct:** the network is the Istanbul road network inside the box lon 28.50–29.45 E,
  lat 40.80–41.32 N (`metadata.json` bbox; node extents lon 28.50005–29.44998, lat
  40.813–41.320), restricted to Istanbul districts. It contains **38 of Istanbul's 39 districts**:
  **Silivri** is absent, and most of **Çatalca** and **Şile** and the west of Büyükçekmece lie
  outside the box. 1,805 links were dropped as outside the province (Kocaeli).
* **Gauges:** **6 of the 30** gauges lie outside the box: Şile, Şile Darlık köyü, Şile İsaköy,
  Çatalca, Çatalca Radar Sahası (co-located with Çatalca and merged with it into one zone) and
  Arnavutköy Terkos Barajı. Assigning each link midpoint to its nearest gauge (a read-only
  approximation of the Thiessen zoning) gives no links to Şile Darlık and Şile İsaköy, and
  43 (Şile), 250 (Çatalca) and 47 (Terkos) edge links to the others. The fact-check's statement
  that all six zones are empty is therefore too strong.
* **Evidence:** `metadata.json` (`bbox`, `counts.districts` = 38,
  `fallback_counts.links_dropped_outside_province` = 1805); district names in the shards;
  `rain_stations.csv` coordinates. All six flooded points lie inside the box.
* **Effect on the frozen result:** none on the numbers; the measured test covers the network
  inside the box only, and claims about "the city" must say so.

## E11. Frozen network shards: the sag and street defaults cannot hold water; every underpass is pumped

* **Location:** `src/resiroute/data/istanbul/network-*.json.gz` (class defaults written by
  `scripts/build_istanbul_network.py` at v1.2.0); `metadata.json`; `DATA_AND_LIMITATIONS.md` §3.
* **What it says:** every sag link carries a 16,000 m² catchment, curve number 88, a drain of
  0.18 m³/s and a 3,300 m² pond growing by 1,500 m² per metre of depth; every street link a
  5,000 m² catchment, a drain of 0.2 m³/s and a 15,000 m² pond; every one of the 874 underpasses is
  pumped at 0.15 m³/s.
* **What is correct:** these values cannot produce depth under any rain the frozen run used. In
  3 hours the sag drain removes 1,944 m³ and the street drain 2,160 m³. On wet soil (AMC III) the
  runoff of the largest gauge-derived 3-hour peak (Beykoz, 102.4 mm) is about 1,380 m³ from a sag
  catchment and about 430 m³ from a street catchment, so under the frozen whole-storm balance
  (E12) no sag or street can hold water. A street "pond" three times the catchment it drains is not
  a physical storage. Treating all 874 underpasses as pumped is a class default, not a record: the
  İSKİ SCADA case study cited in the technical design names 62 monitored underpasses on major
  roads.
* **Evidence:** `flood/defaults.py` (`FROZEN_CLASS_DEFAULTS`, the values in the shards); runoff
  computed with the repository's own `scs_cn_runoff_mm` and `adjust_cn_for_moisture` (CN 88 →
  94.4 under AMC III; 102.4 mm → 86.3 mm of runoff). Read-only computation, no run on the flooded
  points. The engineering jury review raised the same point (finding A3, A9).
* **Effect on the frozen result:** none on the numbers. It explains why no sag, street or torrent
  link exceeded the car limit in the frozen run and why the three street points could not be
  found. Since v1.3 the sag and street defaults are corrected at model input
  (`flood/defaults.py`); the shards and their fingerprint are unchanged, so the frozen run stays
  reproducible. The pumped-underpass default is not corrected: that needs İSKİ's inventory. The
  post-hoc rerun (`docs/validation/istanbul-oct2026-posthoc.md`, not preregistered) shows the
  corrected model is too wet at sags and underpasses.

## E12. Frozen model: a whole-storm ponding balance; the hyetograph was described but not used

* **Location:** the model code at tag v1.2.0 (`flood/montecarlo.py`, `flood/hydrology.py`), which
  the preregistration pins by code fingerprint; the v1.2.0 `docs/METHODOLOGY.md` §1–2 and
  `docs/submission/TECHNICAL_DESIGN.md` Annex A.1, which present the 5-minute alternating-block
  hyetograph as part of the flood model; the reason code of every miss in the frozen report (E9).
* **What it says:** design rainfall "with a 5-minute alternating-block hyetograph"; ponding
  `V_in = Q·A_catchment − D_capacity·t`.
* **What is correct:** at v1.2.0 the hyetograph was computed but not used by the depth model.
  Ponding subtracted the drain or pump capacity over the whole storm duration from the whole
  runoff volume, and torrent flow used the storm-mean runoff times a constant
  `PEAK_TO_MEAN_RUNOFF = 2.0`. The peak storage of a routed store, `max_k S_k`, is larger whenever
  the inflow peak exceeds the drainage for part of the storm, so the frozen model under-predicted
  ponding at realistic intensities. The miss reason "local drain blockage not represented" is
  therefore at best partial: under the frozen model the low points could not fill.
* **Evidence:** `git show v1.2.0:src/resiroute/flood/montecarlo.py` (`v_in = runoff_m3 -
  drain_s * duration_s`; `peak_excess = ... * PEAK_TO_MEAN_RUNOFF - drain_s`). The engineering
  jury review raised the same point (findings A1, A2).
* **Effect on the frozen result:** none on the numbers; the frozen run is what was preregistered
  and stays the result of record. Since v1.3 the hyetograph is routed in 5-minute steps
  (`S_k = max(0, S_{k−1} + (Q_in,k − D)Δt)`). The post-hoc rerun with the corrected model, which
  is not preregistered, does not change the verdict on either hypothesis.

## E13. PREREGISTRATION: the range of Beykoz totals quoted in the press

* **Location:** `docs/PREREGISTRATION.md`, table "Event window and inputs", row "Gauge totals"
  ("Beykoz 242–273 mm").
* **What it says / what is correct:** the range omits two totals the same document and
  `SOURCES.md` cite: 274.4 mm (MGM Beykoz station, used in the "Why 0.38" rationale) and 277.1 mm
  (İBB AKOM, 16 stations, `SOURCES.md` comparison rows). The press totals for Beykoz span
  242–277.1 mm.
* **Effect on the frozen result:** none. The row only explains why one accumulation period is
  used for every gauge; the frozen run uses the AKOM report in `rain_stations.csv` (269.5 mm).
  Found in the review of 2026-12-11.

## E14. Death toll: two on the night, at least six by 19 October

* **Location:** README, TECHNICAL_DESIGN (executive summary and §1), JURY_BRIEF, CRITERIA_MAP,
  FEASIBILITY §10.1, VIDEO_SCRIPT cue 2 and `video_subtitles_en.srt` cue 2. `SOURCES.md` rows 11
  and 14 are correct for the time they were written and stay as frozen.
* **What it says / what is correct:** the documents said "two people died, both on foot". That
  was the count on the morning of 15 October. As the missing were found, the count rose: a worker
  fell into a flooded well at a school building site in Beykoz on 15 October
  ([Posta, 15 Oct 2026](https://www.posta.com.tr/gundem/istanbulu-sel-vurdu-can-kaybi-4e-cikti-3052300)); a 67-year-old man swept away in Ayazağa died
  ([Evrensel, 18 Oct 2026](https://www.evrensel.net/haber/6005462/selde-hayatini-kaybeden-dursun-un-torunu-afad-ekipler-gelemez-dedi)); others swept away in Ayazağa were found in the Golden Horn,
  one of whom had been swept away with his vehicle ([NTV, 18 Oct 2026, updated 20 Oct](https://www.ntv.com.tr/turkiye/galeri-istanbuldaki-sel-faciasinda-can-kaybi-5e-yukseldi-1746803)).
  On 19 October İstanbul Valiliği counted **six deaths in Istanbul** with one person still missing
  ([Gazete Oksijen, 19 Oct 2026](https://gazeteoksijen.com/turkiye/istanbuldaki-sel-felaketinde-olenlerin-sayisi-6ya-yukseldi-293094)). Later press counts that add Kocaeli are not used,
  because they do not separate the two provinces. "Both on foot" is true only of the two deaths
  on the night itself; the documents now say so.
* **Effect on the frozen result:** none; the deaths are context, not inputs. The vehicle case
  supports the project's premise, but the sources do not say where that vehicle entered the water,
  so no flooded point is added and nothing is claimed about it. Found in the source check of
  2026-12-11.
* **Archived copies (checked 2026-12-11):**
  [Posta, 15 Oct](http://web.archive.org/web/20261015185507/https://www.posta.com.tr/gundem/istanbulu-sel-vurdu-can-kaybi-4e-cikti-3052300) ·
  [NTV, 18 Oct](http://web.archive.org/web/20261018172957/https://www.ntv.com.tr/turkiye/galeri-istanbuldaki-sel-faciasinda-can-kaybi-5e-yukseldi-1746803) ·
  [Evrensel, 18 Oct](http://web.archive.org/web/20261102185019/https://www.evrensel.net/haber/6005462/selde-hayatini-kaybeden-dursun-un-torunu-afad-ekipler-gelemez-dedi) ·
  [Gazete Oksijen, 19 Oct](http://web.archive.org/web/20261210233556/https://gazeteoksijen.com/turkiye/istanbuldaki-sel-felaketinde-olenlerin-sayisi-6ya-yukseldi-293094) (the count of six; saved by the team on 2026-12-11).
