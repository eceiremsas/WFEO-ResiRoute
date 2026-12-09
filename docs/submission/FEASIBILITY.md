# ResiRoute: Feasibility Study

| Field | Entry |
|---|---|
| Team name | ResiRoute |
| Challenge | Challenge 4: Resilient Urban and Territorial Transport Systems |
| Team members and roles | [TO BE FILLED BY THE TEAM] |
| Team leader | [TO BE FILLED] |
| Repository | <https://github.com/eceiremsas/WFEO-ResiRoute> |
| Live demo (no installation, English interface) | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> |

**WFEO Hackathon 2027, Challenge 4.** Written submission, part 2 of 2 (part 1:
[TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md)). The challenge asks for "technical feasibility,
estimated costs, maintenance, and practical implementation"
([challenge page](https://worldengineeringday.net/hackathon/2027-challenge-4/)).

> **Conventions.** All web sources were accessed on **2026-12-08**. Prices are quoted as published.
> Every figure we derived is marked **estimate**, together with its basis. Currency: EUR. TRY prices
> are converted at the ECB reference rate of 7 December 2026, **55.4345 TRY/EUR**
> ([ECB](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-try.en.html)).
> Between September and December 2026 the rate moved between 54.98 and 56.49, that is −0.8 % to
> +1.9 % around the rate used.
> **No partner has agreed to anything yet.** Roles below describe what we will propose to İBB/AKOM.
> They are not commitments.

---

## 1. Technical feasibility

| Question | Evidence | Status |
|---|---|---|
| Does the engine run end to end? | `resiroute demo`, `resiroute validate`; automated test suite, CI on Python 3.11–3.13 | Shown on synthetic data |
| Is it fast enough for an event? | About one second or less for selection, passability, coverage and relocation on the 168-node demo network, on a laptop (README; hardware-dependent). The full measured run (tests A–D, including the Monte Carlo ranking) took about 105 s on the Istanbul network in our runs before the freeze; that time was not recorded in any published artefact | Event-time chain at city scale is acceptance criterion P2 (§1.1) |
| Does it run on a real road network? | `network/osm.py` imports OSM via `osmnx`. The Istanbul network ships with the package: 37,780 nodes, 51,865 links, 874 underpasses, 4,061 DEM sags, 1,129 torrent links (OSM as of 2026-10-12, the day before the event; Copernicus GLO-30). It covers the box lon 28.50–29.45 E, lat 40.80–41.32 N: 38 of Istanbul's 39 districts; Silivri and the outer parts of Çatalca and Şile lie outside it | Done; hydrological attributes are class defaults until inventories arrive |
| Are the inputs available at no cost? | §3.2 | Yes, for all pilot inputs except municipal inventories (in kind from partners) |
| Are live data feeds connected? | Rainfall, forecast and hazard inputs are read from files today; parsers exist for NASA FIRMS CSV, AFAD JSON and field reports | **Not yet:** live connectors are pilot phase 3 (§2.2) |
| Does it beat a no-model baseline? | Preregistered measured test on the October 2026 event (TECHNICAL_DESIGN §4.2, Annex D.2): neither chance (B0) nor the underpass-and-rain rule (B1) is beaten in the top 1 % of links (model 1 of 6 points, B1 2 of 6) | **No, not on this event.** Underpass ranking needs İSKİ's inventory (§5, first risk) |
| Can partners publish its outputs? | CAP 1.2 and Waze CIFS are open standards; Waze for Cities is "a free data-sharing partnership between waze and municipal governments or transit agencies" ([waze.com/ccp](https://www.waze.com/ccp)) | Standards met in code; no partnership yet |

### 1.1 Scaling from the demo to Istanbul

Istanbul's road network is several orders of magnitude larger than the 168-node demonstration.
The heavy computation, the 216-scenario Monte Carlo library, is done **before** the event and
parallelises by scenario and by district. During an event, the engine only selects a scenario,
rebuilds the per-class graphs and runs relocation. At city scale, routing will move to OSRM or
pgRouting profiles per vehicle class, which take their weights from `vehicle_graph` (ARCHITECTURE
§4). **City-scale latency has not been measured yet.** It is pilot acceptance criterion P2 (§2.3).

## 2. Implementation plan: 12-month pilot with İBB AKOM

### 2.1 Roles

| Role | Organisation (proposed) | Responsibility |
|---|---|---|
| Project lead (young engineer, team leader) | ResiRoute team | Plan, partner liaison, preregistration of each test event, reporting |
| Software/GIS engineer | ResiRoute team | City network, routing profiles, feeds, hosting, security |
| Hydrology/drainage engineer | ResiRoute team (with an academic adviser) | IDF calibration, catchments, curve numbers, recalibration after events |
| Duty operators (system users) | İBB AKOM | Shadow use, feedback, approval workflow tests |
| Data owners | İSKİ (drainage, pumps), İBB Transport Dept. (underpass inventory), MGM (IDF values) | Provide inventories under a data-sharing protocol |
| Emergency services | İstanbul İl Sağlık Müdürlüğü / 112, İBB İtfaiye | Fleet mix and wading depths, stations, staging points |
| Alert authority | AFAD İstanbul / İstanbul Valiliği | Decides whether and how CAP output is ever used; owns public channels |
| IT host | İBB Bilgi İşlem (preferred) or contracted cloud | Infrastructure, backups, access control |
| Data protection officer | İBB | KVKK assessment, retention rules (§6) |

### 2.2 Phases

| Phase | Months | Work | Exit criterion |
|---|---|---|---|
| 0. Agreement | 0–1 | Memorandum with AKOM; data-sharing protocol; KVKK assessment; shadow-mode rules (no output leaves the system) | Signed protocol |
| 1. Calibration | 1–4 | MGM IDF coefficients; İSKİ drainage and pump inventory; underpass geometry; 112 fleet mix and wading depths; staging points | Illustrative parameters replaced; each replacement logged |
| 2. City network | 3–6 | OSM → PostGIS; catchments from Copernicus DEM with OSM underpass/bridge correction; OSRM/pgRouting profiles for 8 classes | P1, P2 met (§2.3) |
| 3. Live feeds | 5–8 | H SAF H60B/H90, ECMWF open ensemble, field reports from AKOM; staleness rules tested | 30 days of unattended ingestion with alarms on stale data |
| 4. Shadow operation | 7–12 | During the rain events of the pilot period, recommendations are shown next to AKOM's real decisions and never published. Each significant rain event is preregistered and scored with tests A, B, D | ≥ 3 scored events; operator feedback recorded |
| 5. Decision gate | 12 | İBB decides: stop, extend shadow mode, or move approved outputs (CIFS to Waze for Cities, CAP to AFAD) into live use | Written decision |

### 2.3 Pilot acceptance criteria (proposed, to be agreed with AKOM)

| ID | Criterion |
|---|---|
| P1 | Citywide network loaded with calibrated attributes for every inventoried underpass |
| P2 | Event-time chain (selection → relocation) under 60 s on the pilot server for the whole city (target; not yet measured) |
| P3 | On scored events, model top-1 % recall above baseline B1 (as in the preregistered hypothesis) |
| P4 | No unapproved output can leave the system (security test by İBB IT) |
| P5 | Operators rate the recommendations useful in a structured debrief after each event |

### 2.4 Stakeholders and users

**Status of contacts: no partner has been contacted yet.** Nothing below reports a conversation,
an endorsement or a quote. The roles follow from public mandates and from what each output needs.

| Group | Who | Role in ResiRoute |
|---|---|---|
| Decides | İBB / AKOM management | Whether to run the pilot and, at month 12, whether to continue (§2.2, phase 5) |
| Decides | AFAD İstanbul / İstanbul Valiliği | Whether CAP output is ever used, and through which official channel |
| Decides | İSKİ, İBB Transport Department, MGM | Whether to share inventories and IDF values |
| Operates | AKOM duty operators | Read recommendations, approve or reject them with their name |
| Operates | ResiRoute team, İBB IT | Calibration, hosting, maintenance (§2.1, §4) |
| Uses outputs | 112 dispatch (İl Sağlık Müdürlüğü), İBB İtfaiye, field crews | Vehicle-class routes, team moves, SMS |
| Uses outputs | Drivers (through Waze for Cities), bus operator İETT | Approved closures; bus-line status (suspended / disrupted) |
| Affected | Residents who depend on critical facilities | Weighted in the coverage metric (`network/model.py`, `access/coverage.py`): dialysis centres 5, care homes 4, maternity units 3, schools 3, population cells 1 + share aged 65+ |
| Affected | Arabic and Persian speakers; people with basic phones | Public alert templates in four languages; GSM-7 SMS |

**User journey (illustrative, shadow mode).** The persona is a composite, not a real person, and the
times are an example of how the system would be used, not a record of what happened.

1. **13 October, afternoon.** The day-ahead forecast selects a high scenario. The duty operator
   prints the decision-book pages for that scenario and its neighbours, in case power or the
   network fails overnight.
2. **14 October, evening.** Rain intensifies over the Asian side. The observation is flagged as
   uncertain, so ResiRoute steps up one return period. The *Decision* tab shows that 2x4 panel-van
   ambulances lose 8-minute access to two dialysis centres and a care home, while 4x4 ambulances
   and fire vehicles still reach them.
3. **Night of 14–15 October.** The operator reads three proposed ambulance moves, each with the
   coverage it adds, approves two with her name and rejects one with a note ("staging point
   occupied by the fire brigade"). The approval queue proposes closing two underpasses to civil
   traffic; she approves them. Each decision enters the audit chain.
4. **In a live deployment** (after the pilot decision, not during it) the approved closures would
   reach Waze for Cities as CIFS, crews would receive SMS, and the CAP draft would go to the alert
   authority, which decides whether to send it. **In the shadow pilot nothing leaves the system**:
   the recommendations are stored next to AKOM's actual decisions for the debrief (P5).
5. **After the event.** The event is preregistered and scored against AKOM's incident log (P3);
   recalibration happens only between events (§4).

**Planned outreach (not yet started).**

| Organisation | What we will ask | Why |
|---|---|---|
| İBB AKOM | A 30-minute walkthrough of the online demo with a duty-shift lead; whether the approval workflow matches their shift practice; interest in a shadow pilot | They are the intended operators and the pilot host |
| İSKİ | Which underpass, drain and pump attributes exist and could be shared under a protocol | Replaces the class defaults that limit the measured test (§5, first risk) |
| İstanbul İl Sağlık Müdürlüğü / 112 | Ambulance fleet mix, wading guidance, station and staging points | Replaces the conservative 2x4 threshold and the synthetic teams |
| A university hydrology group in Istanbul | Review of the scenario library, IDF calibration with MGM data, co-supervision of the recalibration | Independent technical review; the team's academic adviser role in §2.1 |

## 3. Costs

### 3.1 Unit prices used

| Item | Published price | Source |
|---|---|---|
| Cloud server, 8 vCPU / 16 GB / 320 GB (Hetzner CPX42, Falkenstein) | €69.99 / month excl. VAT | [hetzner.com/cloud/regular-performance](https://www.hetzner.com/cloud/regular-performance/) |
| Cloud server, 4 vCPU / 8 GB / 160 GB (CPX32) | €35.99 / month excl. VAT | same |
| Cloud server, 2 vCPU / 4 GB / 80 GB (CPX22) | €19.99 / month excl. VAT | same |
| Burst compute, 16 vCPU / 32 GB (CPX62) | €0.1779 / hour excl. VAT | same |
| Backups | "starting at € 1.0980" per month per instance, excl. VAT | same |
| Bulk SMS, 100,000-message standard package (Netgsm) | 14,798 TRY incl. 20 % KDV and 10 % ÖİV (≈ €266.95) | [netgsm.com.tr/fiyatlar](https://www.netgsm.com.tr/fiyatlar/) |
| Turkish minimum wage 2026, gross | 33,030 TRY / month | [alomaliye.com, 23 Dec 2025](https://www.alomaliye.com/2025/12/23/2026-yili-asgari-ucreti-2026-yili-asgari-ucret-bilgilendirme/) |
| Employer cost of minimum wage, no incentive | 40,874.63 TRY / month | same |

Hetzner is used as a **published price benchmark**. If KVKK or İBB policy requires hosting in
Turkey (§6), the pilot will run on İBB infrastructure. That cost is internal to İBB and is not
known to us. A Turkish commercial provider would have to be priced through procurement.

### 3.2 Data and licences: zero licence cost

| Data | Terms | Source |
|---|---|---|
| ECMWF open data (IFS, ENS, AIFS) | CC-BY-4.0, "made available to the public free of charge" (delivery services may be charged) | [ecmwf.int open data](https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| EUMETSAT H SAF precipitation (H60B, H90) | Free of charge under the EUMETSAT SAF data policy; free registration for the H SAF download centre, otherwise via EUMETCast/UMARF | H SAF FAQ, <https://hsaf.meteoam.it/Faq>. **Verification gap:** this page returned HTTP 404 to our fetcher on 2026-12-08. The statement comes from a search-engine index of the page and must be confirmed before the pilot. |
| Copernicus DEM GLO-30 / GLO-90 | "available worldwide with a free license"; attribution required | [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) |
| OpenStreetMap | ODbL; attribution and share-alike for the database | `network/osm.py` (`OSM_ATTRIBUTION`) |
| Waze for Cities (closure feed) | "a free data-sharing partnership" | [waze.com/ccp](https://www.waze.com/ccp) |
| Municipal inventories (İSKİ, İBB), 112 fleet data | In kind under the data-sharing protocol | to be agreed |

### 3.3 Staff-cost basis (estimate)

We found no official salary scale for engineers that we could cite. We therefore **assume** an
engineer's monthly employer cost of **3 × the 2026 minimum-wage employer cost**:
3 × 40,874.63 = 122,623.89 TRY ≈ **€2,212 per person-month**. The basis is our assumption, not a
quotation. §3.6 shows the result at 2× and 4×.

### 3.4 Itemised capex (pilot year, one-off)

| Item | Quantity | Unit cost | Cost (EUR) | Basis |
|---|---|---|---|---|
| Software/GIS engineering: city network, routing profiles, feeds | 12 person-months | €2,212 | 26,544 | estimate, §3.3 |
| Hydrology calibration: IDF, catchments, inventories | 6 PM | €2,212 | 13,272 | estimate |
| Project lead, partner liaison, preregistration and reporting | 6 PM | €2,212 | 13,272 | estimate |
| **Staff subtotal** | 24 PM | | **53,088** | |
| Operator training (8 AKOM operators × 2 days = 128 h) | 128 h | in kind | 0 to project | partner time |
| Printed decision books | per scenario set | in kind (İBB) | not priced | no quote obtained |
| Sensors, field hardware | none | — | 0 | software only by design |

### 3.5 Itemised opex (per year)

| Item | Quantity | Cost / year (EUR) | Basis |
|---|---|---|---|
| Production server CPX42 + database/web CPX32 + staging CPX22 | 3 servers × 12 months | 1,511.64 | published prices, §3.1 |
| Backups, volumes and contingency | +20 % of server cost | 302.33 | **estimate** (backups start at €1.098 per server per month) |
| Burst compute for scenario-library recomputation (CPX62) | 200 h | 35.58 | published hourly price; hours are an estimate |
| Crew and institution SMS | one 100,000-message package | 266.95 | published price; volume is an estimate: about 300 crew and officials × 20 activations × 10 messages = 60,000, plus exercises |
| Maintenance engineer (data updates, recalibration, releases) | 6 PM | 13,272 | estimate, §3.3 |
| Post-event recalibration and preregistered scoring | 1 PM | 2,212 | estimate |
| On-call | shared with AKOM's existing duty roster | in kind | §4 |
| Data licences | — | 0 | §3.2 |
| **Total opex, steady state** | | **≈ 17,601** | |

Pilot-year opex for infrastructure and SMS (hosting, burst, SMS = €2,117) is added to the capex
in year 1. Public warnings to citizens are **not** sent by commercial SMS. They go through the
alert authority's own channels and are not a ResiRoute cost (§6).

### 3.6 Five-year total cost of ownership (estimate)

| Year | Staff | Hosting, backups, burst | SMS | Total (EUR) |
|---|---:|---:|---:|---:|
| 1 (pilot) | 53,088 | 1,850 | 267 | **55,205** |
| 2 | 15,484 | 1,850 | 267 | 17,601 |
| 3 | 15,484 | 1,850 | 267 | 17,601 |
| 4 | 15,484 | 1,850 | 267 | 17,601 |
| 5 | 15,484 | 1,850 | 267 | 17,601 |
| **5-year TCO** | | | | **≈ 125,600** |

Sensitivity to the staff-cost assumption: at 2× minimum-wage employer cost the 5-year TCO is
≈ €87,300; at 4× it is ≈ €163,900. **Staff time is 88–94 % of the 5-year total.** Infrastructure and data
together are under €2,200 per year. Prices exclude VAT where the source does (Hetzner) and
include it where the source does (Netgsm). The figures do not include inflation or partner in-kind
time.

## 4. Maintenance

| Task | Frequency | Owner | Effort (estimate) |
|---|---|---|---|
| OSM network refresh, diff review of underpass/bridge tags | Monthly | Software engineer | 1 day |
| Inventory updates (new underpasses, pumps, drains) | When İSKİ/İBB report changes; at least each quarter | Hydrology engineer | 1–2 days |
| Scenario library recomputation | After any calibration change, at least yearly | Software engineer (burst server) | 1 day |
| Post-event recalibration: score the event with a new preregistration; recalibrate only between events, never on a scored event | After each significant event | Hydrology engineer + lead | 3–5 days |
| IDF review with MGM | Yearly | Hydrology engineer | 2 days |
| Feed monitoring (H SAF, ECMWF): stale data → "likely closed", alarm to on-call | Continuous, automatic | System; on-call engineer | — |
| On-call during weather warnings (MeteoUyarı yellow and above) | Event-driven | One engineer reachable, alongside AKOM's existing duty roster | Included in the maintenance PM |
| Decision-book reprint | After each recomputation | İBB | in kind |
| Audit-chain head anchoring (head hash written in the AKOM shift log at each shift change) | Each shift | Duty operator | 1 min |
| Dependency and security updates | Monthly | Software engineer | 0.5 day |

## 5. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Measured test does not beat B1 | **Occurred** on the October 2026 event (6 points) | High: hydrology adds no ranking value | Published unchanged (preregistration). Pilot phase 1 calibrates the underpass inventory; if B1 still wins on the pilot's scored events, ResiRoute uses B1 ranking for underpasses and keeps the vehicle-class, coverage and approval layers, which do not depend on it |
| Municipal inventories not shared | Medium | High | Start with OSM-derived defaults (labelled); request only the minimum fields; seek a data-sharing protocol in phase 0 |
| Satellite rainfall misses a convective burst | High | Medium | Select scenarios, do not compute millimetres; step up one return period under uncertainty; AKOM's own gauges can be added as a measured feed |
| Over-closure (too many "likely closed") reduces trust | Medium | Medium | Report the share of links per status for each event; operators can reject a recommendation, and rejections are logged and reviewed |
| Wrong vehicle threshold for the actual fleet | Medium | High | Calibrate with 112 in phase 1; keep the conservative value until then |
| Unapproved output escapes | Low | Very high | `require_approved` in every channel, HTTP 409, tests; security test P4; shadow mode publishes nothing |
| Audit log rewritten wholesale | Low | High | Anchor the head hash outside the system each shift |
| Feed or server outage during an event | Medium | High | Stale data → likely closed; printed decision book; second server in a different location |
| Key-person dependency in a student team | High | Medium | Open-source code (MIT), documentation, CI; İBB IT co-maintains from phase 2 |
| Alert fatigue or confusion with official alerts | Medium | High | ResiRoute never publishes to the public; the authority decides; default CAP `status = Exercise`, an example sender address (`resiroute-demo@example.org`) and a sender name marked as an exercise example; the public SMS starts with "TATBIKAT - ResiRoute:" and names no real authority |

## 6. Legal and ethical

* **KVKK (Law No. 6698 on the Protection of Personal Data, Resmî Gazete 7 April 2016, No. 29677;**
  [mevzuat.gov.tr](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.6698.pdf)). The pilot processes
  little personal data: operator names in the audit log and crew phone numbers for SMS. Both relate
  to employment duties. The legal basis must be confirmed by İBB's data protection officer (Art. 5
  allows processing without explicit consent in listed cases, including a controller's legal
  obligation). Art. 12 requires appropriate security measures; we provide access control, the
  audit chain and encrypted transport. Hosting outside Turkey raises cross-border transfer rules,
  which is why İBB hosting is preferred. **We are not lawyers. This is a checklist for the DPO, not
  a legal opinion.**
* **The wallet module is excluded from the pilot.** It would process fare-card data, which needs a
  separate assessment.
* **Public alerts through official channels only.** ResiRoute produces CAP 1.2 and CIFS files. Only
  the competent authority (AFAD, Valilik, AKOM) decides whether to send a public warning and through
  which channel. During the pilot nothing is sent.
* **Liability.** The system recommends and never commands. A named official approves every
  decision, and the approval is in the audit chain.
* **Licences.** OSM (ODbL) and Copernicus DEM attribution are carried in outputs. The code is MIT.
* **Honest labelling.** Synthetic, simulated, measured and estimated values are labelled in every
  output. This follows the hackathon rule that AI "must not mislead or misrepresent the potential or
  feasibility of your solution"
  ([hackathon page](https://worldengineeringday.net/hackathon/)).

## 7. Scalability to other cities

What changes for a new city, and what does not:

| Component | Transfers unchanged | Needs local work (estimate) |
|---|---|---|
| Engine, vehicle classes, status rules, approval and audit | Yes | — |
| Road network | OSM import, global | Review of underpass/bridge tags: about 1 PM |
| Rainfall | H SAF covers the Meteosat (SEVIRI) disk only (§7.1); ECMWF open data is global | Local IDF curve: about 0.5 PM with the national met service; outside the disk, a GPM IMERG rainfall plug-in (§7.1) |
| Hydrology attributes | Defaults by road class (DEM for low points); no land cover is used | Local drainage and pump inventory: 1–3 PM |
| Facilities and teams | Schema unchanged | Local lists |
| Languages | CAP `info` block per language | Translation of templates (`dissemination/i18n.py`) |
| Other hazards | Plug-ins exist (wildfire, landslide, earthquake) | Local calibration; currently synthetic only |

**Estimate:** about 3–5 person-months (≈ €6,600–11,000 at the §3.3 rate) plus about €1,850 per
year in hosting (about €2,120 with the crew SMS package) for each additional city. A shared
multi-city deployment would lower the per-city hosting cost. For cities with fewer resources, the
printed decision book and SMS work without a control room or a reliable network.

### 7.1 Transfer to the Global South: the rainfall source

**The limit.** H SAF H60B, the satellite rainfall product the design reads in Istanbul, is built on
the Meteosat SEVIRI imager. H SAF lists its coverage as the SEVIRI full disk, latitude 60°S–67.5°N
and longitude 80°W–80°E ([H60B product page](https://hsaf.meteoam.it/Products/Detail?prod=H60B);
the page returned HTTP 404 to our fetcher on 2026-12-08, so these figures come from a search-engine
index of it and must be confirmed). Europe, Africa and the Middle East are inside the disk. Cities
such as Dhaka (about 90°E), Bangkok (100°E), Jakarta (107°E), Manila (121°E) and Mexico City (99°W)
are outside it, and Lima (77°W) and Bogotá (74°W) lie near its edge.

**The alternative.** NASA's GPM IMERG estimates precipitation "over the majority of the Earth's
surface": its infrared-based estimates cover 60°N–60°S, it is "updated every half-hour", and its
Early Run "provides the lowest latency available (4 hours)"; the Late Run follows about 12–14 hours
after observation. Access is free after registration
([NASA GPM, IMERG](https://gpm.nasa.gov/data/imerg), accessed 2026-12-08). A 4-hour latency is too
slow to follow a convective burst as it happens, but it suits ResiRoute's design: rainfall only
**selects** a pre-computed scenario, and the step-up rule covers an uncertain observation
(TECHNICAL_DESIGN Annex A.1). Before the event, the ECMWF forecast (global) selects the scenario;
local gauges, where they exist, enter as a measured feed.

**What changes in the code.** Nothing in the engine. A rainfall source is an input to scenario
selection (`flood/selection.py`), which takes district rainfall depths; an IMERG reader would be one
more adapter of the same kind as the FIRMS and AFAD parsers (`hazards/adapters.py`). It is not
implemented yet; we estimate it within the 3–5 person-months per city above.

## 8. Affordability compared with alternatives

| Approach | What it gives | Cost evidence | Comparison with ResiRoute |
|---|---|---|---|
| Street-level flood sensors (NYC FloodNet) | Measured depth at one point | Hardware "below $200" per unit, "around $210" with mounting ([floodsense_sensor BOM](https://github.com/floodsense/floodsense_sensor)). NYC funded expansion from 31 to 500 locations with $7.2 million over five years ([NYU, 26 Jan 2023](https://engineering.nyu.edu/news/floodnet-tracking-system-set-large-expansion-across-all-five-boroughs-thanks-72-million-new)), about **$15,350 per added location** over five years (our division; the source does not itemise what the funding covers) | Hardware is cheap; the programme cost is dominated by installation and operation. At that programme rate, ResiRoute's 5-year TCO (≈ €126k) buys about 8 sensor locations (125,600 ÷ 15,350 = 8.2; USD and EUR not converted), but ResiRoute gives model probabilities, not measurements. **The two are complementary:** sensors can feed ResiRoute as a measured field-report source |
| Underpass sensor and camera system (Ankara, **planned**: the source says it "will be installed"; tender in January 2024) | Measurement and automatic signal closure planned at 15 underpasses (116 sensors, 116 cameras; alerts at 10, 20, 35 cm) | No cost published ([Sözcü, 8 Dec 2023](https://www.sozcu.com.tr/ankara-da-alt-gecitlerde-yeni-onlem-su-baskinini-onceden-algilayan-sistem-kurulacak-p6296)) | Point coverage with hardware at each site; ResiRoute covers every link and every vehicle class, but without direct measurement |
| Consumer navigation (Waze, Google Maps) | Closures for drivers | Free to users; Waze for Cities is free to authorities | No vehicle class and no emergency logic. ResiRoute *feeds* Waze rather than replacing it |
| Commercial flood-intelligence platforms (e.g. FloodMapp; TECHNICAL_DESIGN Annex C.1) | Flood mapping, evacuation zones and alerts | We did not obtain prices; none are cited here | Not compared on cost |

**Affordability summary (estimate):** infrastructure and data cost under **€2,200 per year** at
published prices, because all hazard inputs are free and open. The real cost is engineering time,
about 24 person-months in the pilot year and 7 per year after that, and partner time for
calibration data. No hardware is installed, so there is nothing in the field to maintain or
replace. §10 sets these costs against the benefits and gives the break-even.

## 9. Sustainability

* **Environmental:** no field hardware to manufacture, install or replace; a small server footprint
  (three small instances, §3.5). §9.1 estimates its energy use and emissions.
* **Institutional:** open source (MIT) and open standards (CAP, CIFS, GeoJSON), so the city is not
  locked in. It fits next to existing systems and does not replace them (TECHNICAL_DESIGN Annex C.1).
* **Financial:** the steady-state cost (about €17,600 a year, §3.5) is of the size of a municipal
  maintenance line. §9.2 lists funding options for the pilot year.

### 9.1 Energy and CO₂ of the server set (estimate)

The server set of §3.5 has 8 + 4 + 2 = **14 vCPU** and 16 + 8 + 4 = **28 GB** of memory, running
all year, plus 200 h a year of a 16 vCPU / 32 GB burst server. Hetzner does not publish per-server
power, so we use the coefficients of the open Cloud Carbon Footprint methodology
([cloudcarbonfootprint.org](https://www.cloudcarbonfootprint.org/docs/methodology/), accessed
2026-12-08): average 0.74 W per vCPU idle and 3.5 W at full load (its AWS averages), 50 %
utilisation when the real value is unknown, 0.392 W per GB of memory, and a data-centre PUE of
1.135. The emission factor is Türkiye's 2022 consumption-point factor for distribution-connected
users, **0.474 t CO₂ per MWh** (Ministry of Energy and Natural Resources,
[2022 emission-factor form](https://enerji.gov.tr//Media/Dizin/EVCED/tr/ÇevreVeİklim/İklimDeğişikliği/EmisyonFaktorleri/2022_Uretim_Tuketim_EF.pdf)),
because §3.1 prefers hosting on İBB infrastructure in Türkiye.

```
Power per vCPU at 50 %      = 0.74 + 0.5 × (3.5 − 0.74)          = 2.12 W
Servers, IT power           = 14 × 2.12 + 28 × 0.392             = 29.7 + 11.0 = 40.7 W
Servers, energy per year    = 40.7 W × 8,760 h                   ≈ 356 kWh
Burst server                = (16 × 2.12 + 32 × 0.392) W × 200 h ≈ 9 kWh
Total with PUE 1.135        = (356 + 9) × 1.135                  ≈ 415 kWh per year
CO₂                         = 0.415 MWh × 0.474 t/MWh            ≈ 0.20 t CO₂ per year
Upper bound (full load all year, PUE 2.0)                         ≈ 1,080 kWh ≈ 0.51 t CO₂
```

**Assumptions:** the coefficients are cloud averages, not measurements of these servers; the PUE of
an İBB server room is unknown, hence the upper bound with PUE 2.0; the operators' own workstations
and the network are not counted. Even the upper bound is about half a tonne of CO₂ a year.

### 9.2 Funding after the pilot (options, none applied for)

| Option | Fit | Status |
|---|---|---|
| İBB budget line (AKOM or Bilgi İşlem maintenance) | Steady-state cost of about €17,600 a year (§3.5) | Depends on the decision at month 12 (§2.2) |
| Horizon Europe | Türkiye is listed among the countries associated to Horizon Europe ([EU list of participating countries, V4.2, 07.10.2026](https://ec.europa.eu/info/funding-tenders/opportunities/docs/2021-2027/common/guidance/list-3rd-country-participation_horizon-euratom_en.pdf)); a pilot extension or multi-city transfer would need a consortium and a matching call | Not applied for; no call identified yet |
| EU territorial cooperation programmes (Interreg / IPA) | Multi-city transfer with neighbouring countries | Eligibility not checked |
| Development-bank resilience lending (e.g. World Bank) | As a component of a larger urban resilience programme | Not explored |
| Research grants with a university partner | Calibration and validation work (phase 1, phase 4) | Depends on the planned outreach (§2.4) |

## 10. Benefits and break-even

This section sets the costs of §3 against the benefits ResiRoute could bring. **No benefit has been
measured.** Each benefit below rests on an **assumption** about what an approved output changes,
and each assumption is labelled as one. ResiRoute only recommends. A benefit arises only when a
named official approves a recommendation and the competent authority acts on it (TECHNICAL_DESIGN
§7). During the pilot year (shadow mode, §2.2) nothing leaves the system, so **the pilot year
brings no benefit by design**.

### 10.1 Scale of the problem (reported, cited)

* **One day of the October 2026 event.** On 14 October 2026, 06:00–20:00 Turkey time, AFAD and 112
  received 2,518 calls (`src/resiroute/data/istanbul/SOURCES.md`, row 6, AA quoting İstanbul
  Valiliği). For the same period the Valilik's incident register lists 1,277 water inundations,
  47 people trapped ("mahsur kalma") and 76 vehicle-related reports
  ([Euronews, 14 Oct 2026](https://tr.euronews.com/2026/10/14/istanbulda-yagisin-bilancosu-aciklandi-1277-su-baskini-15-heyelan)).
  Two people died during the event (SOURCES.md, rows 11 and 14). The sources do not say how many
  of these cases involved vehicles driven into flooded underpasses or roads, and we claim none.
* **Vehicle damage.** For the October 2026 floods in Istanbul, Kocaeli, Antalya, Yalova, Bursa and
  Sakarya, insurers set aside 345,751,026 TRY in outstanding-claim reserves for 741 motor
  insurance (kasko) files; Istanbul alone accounts for 311,801,281 TRY. No payments had been made
  yet ([Gazete Oksijen, quoting AA, 19 Oct 2026](https://gazeteoksijen.com/ekonomi/istanbul-ve-5-ildeki-sel-ve-su-baskinlarinin-sigorta-maliyeti-2-milyar-liraya-yaklasti-293150)).

### 10.2 Unit values

| ID | Benefit unit | Value | Arithmetic and source | Label |
|---|---|---|---|---|
| V1 | One vehicle kept out of flood water | 466,601 TRY ≈ **€8,417** | 345,751,026 TRY ÷ 741 files (§10.1), at 55.4345 TRY/EUR | **Assumption:** the average kasko reserve per file equals the damage avoided when one vehicle is kept out of the water |
| V2 | One person-hour of delay avoided | 50.82 TRY ≈ **€0.917** | 30 % of hourly household income for non-work time, the World Bank default of Gwilliam (1997), as reported by [Whittington and Cook (2019), *J. Benefit-Cost Analysis* 10(S1), 51–72](https://doi.org/10.1017/bca.2018.21). Hourly income: 2026 gross minimum wage 33,030 TRY per month (§3.1) ÷ 195 h (45 h a week, [Labour Law No. 4857, Art. 63](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.4857.pdf), × 52 ÷ 12) = 169.38 TRY; × 0.30 = 50.82 TRY | **Assumption:** one gross minimum wage stands in for household income |
| — | Lives, injuries, rescuers' risk, ambulance access | not monetised | Ambulance access is measured as vulnerability-weighted coverage (TECHNICAL_DESIGN Annex A.3); on the synthetic demonstration, three proposed moves restore 8-minute ambulance coverage from 76.2 % to 100 % (dashboard scenario). Test B on Istanbul gives 96.6 % → 98.3 %, but it is **model against model, not a measurement**: the plan from the day-ahead forecast is scored on the hindcast-model passability, the teams are synthetic and placed at OSM hospitals, and the facilities are OSM hospitals only (TECHNICAL_DESIGN Annex D.2) | Not counted below |

**Why the values are probably low.** Most households earn more than one minimum wage. V1 leaves
out uninsured vehicles, towing, rescue-crew time and the loss of the vehicle's use. Lives,
injuries and ambulance access are not counted at all.

**Why they may be high.** Reserves are early estimates and may fall when claims are settled. Some
kasko files will concern parked vehicles, which no road closure could have saved (the source does
not say how many); only vehicles *driven* into water can be kept out by a closure. The low case in
§10.4 halves both unit values to cover this.

### 10.3 Break-even

**Assumption:** benefits start in year 2, after the decision gate (§2.2), and the 5-year total cost
of ownership (§3.6) must be recovered in years 2–5. No discounting and no inflation, as in §3.6.

```
Cost to recover per year (years 2–5)  = 125,600 / 4      = €31,400
Vehicles kept out of water per year   = 31,400 / 8,417   = 3.7
Person-hours of delay saved per year  = 31,400 / 0.917   = 34,254  (≈ 34,300)
One mix                               = 2 vehicles (€16,834) + 14,566 / 0.917 ≈ 15,900 person-hours
```

> **ResiRoute pays for itself within five years if, in each of years 2–5, the closures and routes
> it recommends, once approved, keep about 4 vehicles a year out of flood water, or save about
> 34,300 person-hours of delay a year, or any equivalent mix (estimate).**

For scale only, not as a claim: 34,300 person-hours is 10 minutes for each of about 205,500
person-trips in a year. On a single day of the October 2026 event the Valilik recorded 47 people
trapped and 76 vehicle-related reports (§10.1); we do not know how many of them an approved
closure could have prevented. Once the pilot year is paid for, the steady-state cost of €17,601 a
year (§3.5) breaks even at 2.1 vehicles or about 19,200 person-hours a year.

### 10.4 Sensitivity

| Case | Staff cost (§3.3) | Unit values | Cost per year, years 2–5 | Vehicles per year | Person-hours per year |
|---|---|---|---:|---:|---:|
| Low (pessimistic) | 4 × minimum-wage employer cost | V1, V2 halved (€4,209; €0.458) | 163,900 / 4 = €40,975 | 9.7 | ≈ 89,400 |
| Central | 3 × | as in §10.2 | €31,400 | 3.7 | ≈ 34,300 |
| High (optimistic) | 2 × | as in §10.2 | 87,300 / 4 = €21,825 | 2.6 | ≈ 23,800 |

The break-even therefore lies between about 3 and 10 vehicles a year kept out of flood water.

**What the measured validation changes.** The break-even concerns the whole system: vehicle-class
closures, coverage-based team moves and the approval and dissemination chain. It does not depend on
the flood model beating baseline B1. On the October 2026 event the preregistered comparison with
B1 (secondary endpoint) was not supported, so no part of the benefit can yet be credited to the
hydrological ranking of underpasses (§5, first risk). The shadow-mode pilot (§2.2, phase 4)
is where the assumptions above can first be checked: for each scored event, AKOM's real decisions
are recorded next to ResiRoute's recommendations.

## 11. Contribution to the SDGs and the Sendai Framework

Challenge 4 is framed as "Engineering responses to advance SDG 11". The table names one concrete
mechanism for each target. Target texts are quoted from the UN SDG pages (accessed 2026-12-08);
"…" marks omitted text.

| Target (UN wording) | Mechanism in ResiRoute |
|---|---|
| **11.2** "provide access to safe, affordable, accessible and sustainable transport systems for all, improving road safety … with special attention to the needs of those in vulnerable situations" ([SDG 11](https://sdgs.un.org/goals/goal11)) | Passability per vehicle class, so a road is never shown as usable to a vehicle that cannot wade it, and never labelled "safe" (TECHNICAL_DESIGN Annex A.2); bus-line status; public alerts in Turkish, English, Arabic and Persian and GSM-7 SMS for basic phones |
| **11.5** "significantly reduce the number of deaths and the number of people affected … caused by disasters … with a focus on protecting the poor and people in vulnerable situations" (same page) | Approved closures are designed to keep vehicles out of flooded underpasses (benefit not yet measured, §10); coverage is weighted by vulnerability (dialysis 5, care home 4, maternity and school 3, population cell 1 + share aged 65+) |
| **11.b** "… adopting and implementing integrated policies and plans towards … resilience to disasters, and develop and implement, in line with the Sendai Framework … holistic disaster risk management at all levels" (same page) | Fits into AKOM's existing workflow through open standards (CAP 1.2, Waze CIFS, GeoJSON); the 12-month pilot ends in a written İBB decision (§2.2) |
| **13.1** "Strengthen resilience and adaptive capacity to climate-related hazards and natural disasters in all countries" ([SDG 13](https://sdgs.un.org/goals/goal13)) | A 216-scenario library up to the 100-year storm, recalibrated after each event (§4); transfer to other cities in about 3–5 person-months (§7) |
| **9.1** "Develop quality, reliable, sustainable and resilient infrastructure … with a focus on affordable and equitable access for all" ([SDG 9](https://sdgs.un.org/goals/goal9)) | Shows which links and pumped underpasses fail under which scenario, and measures the inequality of access loss across districts with a Gini coefficient (`access/equity.py`) |
| **3.6** "By 2020, halve the number of global deaths and injuries from road traffic accidents" (the target date has passed; the aim stands); **3.8** "Achieve universal health coverage, including … access to quality essential health-care services" ([SDG 3](https://sdgs.un.org/goals/goal3)) | Closures for drivers address road deaths in floodwater; the 8-minute ambulance coverage of critical facilities, and the team moves that restore it, address access to essential care during the event |

**Sendai Framework 2015–2030.** The four Priorities for Action and two of the seven global targets
are taken from the UNISDR chart of the Framework
([archived copy](https://webarchive.unesco.org/web/20151106022702/http://www.unisdr.org/files/44983_sendaiframeworksimplifiedchart.pdf)).

| Sendai element | Mechanism in ResiRoute |
|---|---|
| Priority 1, "Understanding disaster risk" | Per-link, per-class probabilities with labelled provenance; a preregistered, falsifiable test against no-model baselines, whose negative result is published (TECHNICAL_DESIGN §4.2, Annex D.2) |
| Priority 2, "Strengthening disaster risk governance to manage disaster risk" | A named official approves every output, the competent authority alone sends public warnings, and every decision is in a SHA-256 audit chain (TECHNICAL_DESIGN §3) |
| Priority 3, "Investing in disaster risk reduction for resilience" | Zero licence cost and open source (MIT), so the investment goes into calibration data and staff, not licences (§3) |
| Priority 4, "Enhancing disaster preparedness for effective response, and to 'Build Back Better' in recovery, rehabilitation and reconstruction" | Pre-computed decision book for outages; team moves planned from the forecast before the peak; post-event recalibration (§4) |
| Target (d), "Substantially reduce disaster damage to critical infrastructure and disruption of basic services, among them health and educational facilities … by 2030" | Coverage loss of dialysis centres, maternity units, care homes and schools is the objective the relocation search restores |
| Target (g), "Substantially increase the availability of and access to multi-hazard early warning systems and disaster risk information and assessments to people by 2030" | CAP 1.2 output in four languages for the alert authority; one engine for several hazards through plug-ins |
