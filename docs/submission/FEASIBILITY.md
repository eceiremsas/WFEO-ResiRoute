# ResiRoute: Feasibility Study

| Field | Entry |
|---|---|
| Team name | ResiRoute |
| Challenge | Challenge 4: Resilient Urban and Territorial Transport Systems |
| Team members and roles | Rümeyda SÜRMELİ (team leader; registered the team and makes the submission) · Ece İrem ŞAŞ (project coordinator: repository and integration, core, hazard, flood, network and engine modules, CI and releases) · Beyzanur YAVUZ (technical lead: measured Istanbul validation, operator dashboard, tests, written submission and video script) · Rümeysa Esilay SARI (death-toll correction and source archives, live forecast option, submission PDF builder, abstract draft) · Muratcan AYKAN (source research, video recording and editing, presentation) |
| Team leader | Rümeyda SÜRMELİ |
| Project coordinator | Ece İrem ŞAŞ |
| Repository | <https://github.com/eceiremsas/WFEO-ResiRoute> |
| Live demo (no installation, English interface) | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> |

**WFEO Hackathon 2027, Challenge 4.** Written submission, part 2 of 2 (part 1:
[TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md)). The challenge asks for "technical feasibility,
estimated costs, maintenance, and practical implementation"
([challenge page](https://worldengineeringday.net/hackathon/2027-challenge-4/)).

**In one paragraph.** On 14 October 2026 Istanbul had its heaviest rain in 41 years: two people
died on foot that night (six in Istanbul by 19 October, ERRATA E14), 47 were trapped, and insurers reserved 312 M TRY (about €5.6 M) for motor claims in
Istanbul alone (§10.1). ResiRoute tells a disaster centre which roads each emergency vehicle can
still use and who has lost 8-minute ambulance access, and it proposes team moves and closures that
the competent official approves. This study shows how it could run in Istanbul without new
hardware: a 12-month shadow pilot hosted by AKOM, after a 3–9-month agreement phase, that
publishes nothing (§2); about €55,200 a year to run once live and €389,200 over five years, mostly
staff (§3); funding from GovTech İstanbul and an İBB service contract, with a bridge the team must
still secure (§2.5); and a printed-book version for low-resource cities at about €1,400 a year
(§7.2). On the one real event, our flood ranking did not beat the free rule of checking the
underpasses, so the economic case credits it nothing: ResiRoute pays for itself over that rule only
if it keeps about ten vehicles a year out of water on roads the rule does not watch (§10). No
partner has agreed yet; we ask AKOM for a first conversation (§12).

> **Conventions.** All web sources were accessed on **2026-12-08**. Prices are quoted as published.
> Every figure we derived is marked **estimate**, together with its basis. Currency: EUR. TRY prices
> are converted at the ECB reference rate of 7 December 2026, **55.4345 TRY/EUR**
> ([ECB](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-try.en.html)).
> Between September and December 2026 the rate moved between 54.98 and 56.49, that is −0.8 % to
> +1.9 % around the rate used.
> **No partner has agreed to a pilot or signed anything yet** (verbal support so far: §2.4). Roles below describe what we will propose to İBB/AKOM.
> They are not commitments.

---

## 1. Technical feasibility

| Question | Evidence | Status |
|---|---|---|
| Does the engine run end to end? | `resiroute demo`, `resiroute validate`; automated test suite, CI on Python 3.11–3.13 | Shown on synthetic data |
| Is it fast enough for an event? | About one second or less for selection, passability, coverage and relocation on the 168-node demo network, on a laptop (README; hardware-dependent). The full measured run (tests A–D, including the Monte Carlo ranking) took about 105 s on the Istanbul network in our runs before the freeze (not recorded in any published artefact); with the v1.3 hydraulics one Monte Carlo run on Istanbul takes 16–19 s and the whole post-hoc analysis about 270 s (`docs/validation/istanbul-oct2026-posthoc.md`) | Event-time chain at city scale is acceptance criterion P2 (§1.1) |
| Does it run on a real road network? | `network/osm.py` imports OSM via `osmnx`. The Istanbul network ships with the package: 37,780 nodes, 51,865 links, 874 underpasses, 4,061 DEM sags, 1,129 torrent links (OSM as of 2026-10-12, the day before the event; Copernicus GLO-30). It covers the box lon 28.50–29.45 E, lat 40.80–41.32 N: 38 of Istanbul's 39 districts; Silivri and the outer parts of Çatalca and Şile lie outside it | Done; hydrological attributes are class defaults until inventories arrive |
| Are the inputs available at no cost? | §3.2 | Open hazard data, OSM and the DEM, yes; MGM data are sold (small allowance budgeted); municipal inventories come in kind from partners |
| Are live data feeds connected? | Rainfall, forecast and hazard inputs are read from files today; parsers exist for NASA FIRMS CSV, AFAD JSON and field reports | **Not yet:** live connectors are pilot phase 3 (§2.2) |
| Does it beat a no-model baseline? | Preregistered measured test on the October 2026 event (TECHNICAL_DESIGN §4.2, Annex D.2): neither chance (B0) nor the underpass-and-rain rule (B1) is beaten in the top 1 % of links (model 1 of 6 points, B1 2 of 6) | **No, not on this event.** Underpass ranking needs İSKİ's inventory (§5, first risk) |
| Can partners publish its outputs? | CAP 1.2 and Waze CIFS are open standards; Waze for Cities is "a free data-sharing partnership between waze and municipal governments or transit agencies" ([waze.com/ccp](https://www.waze.com/ccp)) | Standards met in code; no partnership yet |

### 1.1 Scaling from the demo to Istanbul

Istanbul's road network is several orders of magnitude larger than the 168-node demonstration.
The heavy computation, the Monte Carlo scenario library (96 scenarios per rainfall pattern; one
run takes 16–19 s on the Istanbul network), is done **before** the event and
parallelises by scenario and by district. During an event, the engine only selects a scenario,
rebuilds the per-class graphs and runs relocation. At city scale, routing will move to OSRM or
pgRouting profiles per vehicle class, which take their weights from `vehicle_graph` (ARCHITECTURE
§4). **City-scale latency has not been measured yet.** It is pilot acceptance criterion P2 (§2.3).

### 1.2 Why flood tools go unused, and what we built against it

A tool can work and still go unused. Morss et al. found that flood managers work under
"regulatory, institutional, political, resource, and other constraints" and give other concerns
priority over sophisticated model output
([Morss et al. 2005, BAMS 86(11)](https://doi.org/10.1175/BAMS-86-11-1593)). Leskens et al.
studied how flood-model information moves inside flood disaster organisations
([Leskens et al. 2014, Environ. Model. Softw. 53](https://research.utwente.nl/en/publications/why-are-decisions-in-flood-disaster-management-so-poorly-supporte/)),
and the project behind that paper concluded that the traditional exchange through static maps
is inadequate ([University of Twente, 2015](https://utwente.nl/en/news/2015/12/442345/traditional-emergency-policies-fall-short-during-floods)).
We cannot interview AKOM before the deadline, so we took these documented barriers as
requirements and built each answer into the software:

| Documented barrier | What ResiRoute does about it | Where |
|---|---|---|
| A static flood map that no one owns and no one must act on | One question per user ("which roads can *my* vehicle use?"), and each proposal goes to the one body competent to approve it | §2.1; TECHNICAL_DESIGN §3 |
| Uncertainty that is either hidden or overwhelming | Three statuses from a probability, with a rule that no road is ever called "safe"; missing data means "likely closed" | TECHNICAL_DESIGN Annex A.2 |
| No track record, so no reason to trust the model | A test fixed before scoring, against a free no-model rule, published even though the model did not beat it; the rule is kept as the fallback ranking | TECHNICAL_DESIGN §4.2, Annex D; §7.2 Tier 0 |
| No time to run a model during the event | Heavy computation before the event; during it, only scenario selection and re-planning | §1.1 |
| Few resources, power cuts | A laptop, no licence fees, a printed decision book that works without power | §3.2, §7.2 |

### 1.3 Precedents: each building block already runs in a public agency

None of the sources below tested ResiRoute. Each shows that one of its building blocks has been
accepted by a public body or rests on published engineering guidance, which is the evidence a team
without a partner can offer.

| Building block | Precedent | What it shows for ResiRoute |
|---|---|---|
| Proposing ambulance moves to a dispatcher | A Dutch ambulance dispatch centre ran two proactive relocation policies in a real-time decision-support tool for a 12-week pilot and then adopted them permanently ([van Buuren et al. 2018, Interfaces 48(3)](https://doi.org/10.1287/inte.2017.0936)) | Dispatch centres accept relocation advice from software when a person decides; our team moves are the same kind of advice |
| Running in shadow before anyone relies on it | The "silent trial": a model runs on real cases in real time while its users cannot see its output; in the published case it exposed dataset drift before any patient was affected ([Kwong et al. 2022, Front. Digit. Health 4](https://doi.org/10.3389/fdgth.2022.929508)) | Our 12-month shadow pilot follows the same pattern: nothing leaves the system until the go/no-go gate (§2.2–2.3) |
| A city desk publishing road closures during storms | Austin's Flood Early Warning System monitors rainfall, water levels and hundreds of low-water crossings around the clock and publishes closures on ATXfloods.com ([City of Austin](https://www.austintexas.gov/page/atx-flood-safety)) | A municipal desk can run a per-road closure service in real storms; ResiRoute adds the vehicle class and the approval step |
| Vehicle thresholds without an in-house hydraulics expert | A review of flood-vehicle stability research found the Australian Rainfall and Runoff criterion the most safety-conservative one available ([Martínez-Gomariz et al. 2018, J. Flood Risk Manag. 11](https://doi.org/10.1111/jfr3.12262)); experiments on inundated roads treat a vehicle's stability and its ability to keep driving as separate questions ([Kramer et al. 2016, Int. J. Disaster Risk Reduct. 17](https://doi.org/10.1016/j.ijdrr.2016.04.003)) | Our car and SUV limits use that ARR criterion (`core/vehicles.py`); the ambulance limit is a driving limit from the manufacturer, set lower than ARR stability, consistent with that distinction |
| Who commands and who shares information | ISO 22320:2018 (incident management) lists unity of command and information sharing among its principles ([ISO](https://www.iso.org/standard/67851.html)) | Each output has one competent approver; all bodies share one picture, one audit chain and a split approval queue (§2.1) |

### 1.4 Technology readiness

On the EU Horizon 2020 scale of nine technology readiness levels
([General Annex G](https://ec.europa.eu/research/participants/data/ref/h2020/wp/2014_2015/annexes/h2020-wp1415-annex-g-trl_en.pdf)),
we rate ResiRoute as follows. This is our own assessment.

| Part | Level today | Basis | Target |
|---|---|---|---|
| Decision chain (vehicle-class status, coverage, moves, approval, outputs, audit) | **TRL 4**, technology validated in lab | Runs end to end on the synthetic network; automated tests and CI; live demo | TRL 6 at the end of the shadow pilot (demonstrated in AKOM, the relevant environment) |
| Flood ranking | **TRL 4** | Run on the real Istanbul network with measured rain (relevant environment), but not validated there: it did not beat the free rule | TRL 5 only once it beats B1 on the pilot's scored events (P3, §2.3) |
| Printed decision book with the B1 rule (Tier 0) | **TRL 4** | The book is generated by the software today (`resiroute decision-book`, 28 scenarios on 50 pages) and opens with the B1 watch list, the same links the validation code ranks first; not yet used by an operator | Used in the first pilot exercise, usable even if the flood ranking never passes P3 |

The path to TRL 6 needs no new invention: data the partners already hold (§2.2, phase 1) and an
acceptance test in the shadow pilot (§2.3).

## 2. Implementation plan: 12-month shadow pilot, coordinated by İBB AKOM

### 2.1 Who decides what: the institutional map

ResiRoute produces four kinds of output. Each one belongs to a different authority in Türkiye, and
**no single body can approve all of them**. AKOM (İBB's Disaster Coordination Centre, a municipal
unit) is the pilot host and the coordinating viewer, not the approver of ambulance moves or of
public alerts. The approval queue is therefore split by competent authority: each recommendation
type goes to the officer of the body that may legally decide it.

| Output | Competent approver | Legal basis (source read) | Executing agency | ResiRoute's role |
|---|---|---|---|---|
| Ambulance team moves (staging) | Ministry of Health: the provincial health command-control centre (*Sağlık Komuta Kontrol Merkezi*, SKKM) of İstanbul İl Sağlık Müdürlüğü | Ambulance regulation of the Ministry of Health (*Ambulanslar ve Acil Sağlık Araçları ile Ambulans Hizmetleri Yönetmeliği*, RG 8 Jan 2025, No. 32776): the SKKM, inside the provincial 112 call centre, receives health emergency calls and dispatches and directs ambulances (Art. 4, Art. 16) ([text](https://www.alomaliye.com/2025/01/08/ambulanslar-ve-acil-saglik-araclari-ile-ambulans-hizmetleri-yonetmeligi-2025/)) | 112 health teams | Proposes moves with the coverage each one adds; the SKKM officer approves or rejects |
| Call taking and inter-agency dispatch coordination | Ministry of Interior: **İstanbul İl 112 Acil Çağrı ve Koordinasyon Müdürlüğü**, attached to the Valilik | Presidential Decree No. 201 (RG 31 Oct 2026, No. 33416) created the *112 Acil Çağrı ve Koordinasyon Genel Müdürlüğü* in the Ministry of Interior and turned the 81 provincial 112 centres into directorates under the governors ([Yeni Asır, 31 Oct 2026](https://www.yeniasir.com.tr/gundem/2026/10/31/bakan-ciftci-duyurdu-112-acil-cagri-sisteminde-yeni-donem-basliyor)); paramedic and EMT posts stay with the Ministry of Health ([memurlar.net](https://www.memurlar.net/haber/1182662/)) | 112 call centre | Receives the same picture; no approval role in the pilot |
| Fire and rescue team moves | İBB İtfaiye Daire Başkanlığı | Law 5216 Art. 7(u): the metropolitan municipality runs "itfaiye ve acil yardım hizmetleri" and makes disaster plans "il düzeyinde yapılan plânlara uygun olarak" ([Law 5216](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.5216.pdf)) | İBB İtfaiye | Proposes moves; the İtfaiye duty officer approves |
| Road and underpass closures on İBB roads | İBB Ulaşım Dairesi / UKOME for traffic arrangements; the police traffic teams close the road on site | Law 5216 Art. 7(f) (traffic arrangements given to municipalities) and Art. 9 (UKOME uses the powers of the provincial traffic commission inside the metropolitan boundary). On 25 July 2026 "trafik ekipleri" closed the Güngören underpass in both directions ([GZT](https://www.gzt.com/gundem/gungorende-yagisin-ardindan-alt-gecidi-su-basti-4244703)); the statute under which the police close a road (Law 2918) is **to be confirmed in phase 0** | İstanbul Emniyet Müdürlüğü traffic teams; İBB and İSKİ crews for pumping | Proposes closures per vehicle class; İBB's officer approves; the approved closure goes to the police liaison desk in AKOM |
| Closures on motorways and state roads | Karayolları Genel Müdürlüğü (KGM), 1st Regional Directorate, İstanbul | KGM's 1st Region is responsible for 792 km of motorway and 2,043 km of state road ([KGM 1st Region](https://www.kgm.gov.tr/Sayfalar/KGM/SiteTr/Bolgeler/1Bolge/Bolge1.aspx)) | KGM with the police | Each link carries its road owner; closures on KGM links go to KGM, not to İBB |
| Closures on local streets | The district municipality (ilçe belediyesi) | Main roads are İBB's under Law 5216 Art. 7(g); the remaining streets are district roads (**assumption** from the scope of Art. 7(g), to be confirmed) | District municipality with the police | Forwarded as information through AKOM |
| Public alerts (CAP) | AFAD İstanbul İl Müdürlüğü under the governor (Valilik) | Presidential Decree No. 4 (RG 15 Jul 2018, No. 30479), Part 2: AFAD coordinates the bodies that prepare for, respond to and recover from disasters (Art. 30), and the provincial AFAD directorates are attached to the governor, who is responsible for disaster and emergency management in the province (Art. 52) ([mevzuat.gov.tr, CBK 4](https://www.mevzuat.gov.tr/MevzuatMetin/19.5.4.pdf)) | AFAD / Valilik channels | Drafts the CAP message in four languages; never sends it |
| Coordination of all of the above | AKOM (İBB) below the disaster threshold; the AFAD-led provincial coordination above it | Law 5216 Art. 7(u); TAMP (below) | — | One shared picture, the audit chain, and the split approval queue |

**Mandate: where ResiRoute sits in the national disaster-response plan.**

* **Law 5902** set up AFAD. Most of its articles were repealed by Decree-Law 703 in 2018, and the
  mevzuat.gov.tr text records that the Constitutional Court annulled that repeal on 7 Dec 2023
  (E. 2021/125, K. 2023/213) ([Law 5902](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.5902.pdf)).
  AFAD's current organisation is in Presidential Decree No. 4 (above). Two articles of 5902 that
  stand matter here: Art. 15 lets AFAD commission research and projects outside the procurement
  law 4734, and Additional Art. 1(5) obliges a metropolitan municipality to spend at least one
  thousandth of its last realised budget expenditure on disaster and civil-defence investment
  projects that AFAD approves (§2.5).
* **TAMP** (Türkiye Afet Müdahale Planı), in force by Presidential Decision No. 6053 (RG 15 Sep 2022,
  No. 31954). Its basis is the *Afet ve Acil Durum Müdahale Hizmetleri Yönetmeliği* (RG 24 Feb 2022,
  No. 31760). It organises response into service groups, each with a lead partner and support
  partners ([summary and decision](https://www.alomaliye.com/2022/09/15/turkiye-afet-mudahale-plani/)).
* **İstanbul İl Afet Müdahale Planı.** At provincial level the plan defines the roles of the
  service groups and coordination units for Istanbul; TAMP has 28 service groups at national and 26
  at local level (AFAD İstanbul, [Marmara University chapter](https://mupress-source.marmara.edu.tr/169-chapter-tamp-plani-ve-istanbul-uygulamasi_1786620631.pdf)).
  İstanbul's local operational plans were updated at a meeting chaired by a deputy governor on 9 April 2026
  ([Aile ve Sosyal Hizmetler İl Müdürlüğü](https://aile.gov.tr/istanbul/haberler/turkiye-afet-mudahale-plani-tamp-kapsaminda-istanbul-yerel-duzey-operasyonel-planlarinin-guncellenmesine-iliskin-calismalar-gerceklestirilmistir/)).
* **What follows for ResiRoute.** Each output must be written into the operation plan of the
  service group that owns it (health, fire, transport, security and traffic). We could not read the
  current list of Istanbul service groups and their lead partners (the TAMP annex in the Official
  Gazette is a scanned image); **mapping each output to its service group with AFAD İstanbul is a
  phase 0 deliverable**. Below a declared disaster, AKOM coordinates İBB's own response; above it,
  the governor and AFAD coordinate, and ResiRoute's outputs reach the same approvers through the
  provincial coordination centre.

**Who runs the pilot.**

| Role | Organisation (proposed) | Responsibility |
|---|---|---|
| Contractor and developer | A company founded by the team in a university technopark, with the academic adviser's university as research partner (§2.5) | Software, calibration, hosting operations, on-call, reporting |
| Project lead (team leader) | ResiRoute team | Plan, partner liaison, preregistration of each test event, reporting |
| Software/GIS engineer | ResiRoute team | Network, routing profiles, feeds, hosting, security |
| Hydrology/drainage engineer | ResiRoute team (with an academic adviser) | IDF calibration, catchments, curve numbers, recalibration after events |
| Pilot host and coordinating viewer | İBB AKOM | Shadow use, feedback, debrief, liaison with the approvers above |
| Approvers (shadow) | SKKM (İl Sağlık), İBB İtfaiye, İBB Ulaşım with the police liaison, KGM 1st Region | Record what they would have decided; never act on ResiRoute in the pilot |
| Data owners | İSKİ (drainage, pumps, underpass SCADA levels), İBB Ulaşım (underpass inventory), AKOM (rain gauges), MGM (IDF values, sold through its revolving fund, §3.2), 112 (AVL and dispatch logs for after-event comparison) | Provide data under a protocol |
| Alert authority | AFAD İstanbul / İstanbul Valiliği | Decides whether and how CAP output is ever used; owns public channels |
| IT host | İBB Bilgi İşlem (preferred) or a domestic provider (§3.1) | Infrastructure, backups, identity provider |
| Named İBB counterpart | İBB Bilgi İşlem, from month 3 | Receives the knowledge transfer (§3.5); co-maintains from go-live |
| Data protection officer | İBB | KVKK assessment, VERBİS entry, retention rules (§6) |

### 2.2 Phases

The pilot year starts only when phase 0 is signed. In Turkish metropolitan practice, protocols
between İBB, İSKİ (a separate legal entity), a ministry's provincial directorate and the governor's
office, together with a DPO opinion, take months, and some need a council (Meclis) or Encümen
decision. We therefore plan **3–9 months for phase 0 (6 months central)**, so the decision gate
falls **15–21 months** after the first letter, not 12.

| Phase | Months (central) | Work | Exit criterion |
|---|---|---|---|
| −1. Letters of intent | −3–0 | AKOM walkthrough of the demo; letters of intent from AKOM and the academic adviser's university; written confirmation of the verbal support in §2.4; GovTech İstanbul problem filed by İBB (AKOM) by 30 April 2027; company founded; bridge financing checked (§2.5) | Signed letters; funding route and bridge chosen |
| 0. Agreement | 0–6 (3–9) | Protocol with AKOM; data-sharing protocols (İSKİ, İBB Ulaşım, AKOM gauges, 112 logs); output-to-service-group mapping with AFAD İstanbul (§2.1); KVKK assessment and VERBİS entry (§6); shadow-mode rules (no output leaves the system); named İBB counterpart | Signed protocols. Start with AKOM-only data; use the İSKİ inventory only once signed |
| 1. Calibration | +1–4 | MGM IDF coefficients; İSKİ drainage and pump inventory; underpass geometry; 112 fleet mix and wading depths; staging points | Illustrative parameters replaced; each replacement logged |
| 2. Network | +3–6 | OSM → PostGIS (all 39 districts, closing the gap of the test network); catchments from Copernicus DEM with OSM underpass/bridge correction; OSRM/pgRouting profiles for 8 classes; road owner (İBB, KGM, district) per link | P1, P2 met (§2.3) |
| 3. Live feeds and security | +5–8 | H SAF H60B/H90, ECMWF open ensemble, AKOM gauges, field reports; staleness rules; per-user accounts through İBB's identity provider; self-hosted basemap tiles (§6); penetration test | 30 days of unattended ingestion with alarms on stale data; P4 |
| 4. Shadow operation | +7–12 | During rain events the recommendations are recorded next to the real decisions of each approver and never published. A team member sits in AKOM on event nights as shadow analyst; 112 AVL/dispatch logs are compared after each event. Each significant rain event is preregistered and scored. The share of recommended closures that each approver would have executed is recorded per district, as the measure of over-closure. Placed to cover the July–October rain season (§2.3) | P3, P5 data collected (§2.3) |
| 5. Decision gate | +12 | İBB, with the approvers of §2.1, decides by the go/no-go matrix of §2.3 | Written decision |
| Go-live (year 2, only if the gate says so) | +13–18 | Production hardening, high availability, 112 MDT/CAD and police liaison integration, Waze for Cities onboarding, CAP channel agreement with AFAD, DPIA update for live crew SMS, handover to İBB Bilgi İşlem (§3.5) | Signed go-live acceptance |

### 2.3 Pilot acceptance criteria and the go/no-go matrix (proposed, to be agreed with AKOM)

| ID | Criterion | Pass threshold | If it fails |
|---|---|---|---|
| P1 | Calibrated network | ≥ 95 % of the underpasses in the İSKİ/İBB inventory carry calibrated depth, drain and pump attributes by month +6; every replaced default logged | Class defaults stay, labelled; P3 cannot pass on uncalibrated links |
| P2 | Event-time speed | Selection → relocation for all 39 districts on the pilot server (8 vCPU / 16 GB, §3.4): median ≤ 60 s and maximum ≤ 180 s over all updates of the scored events (not yet measured) | Must be fixed before go-live (per-district precomputation or a larger server); does not block the gate itself |
| P3 | Skill over B1 | Ground truth: **AKOM's own incident log** (water-inundation reports with place and time) and **İSKİ SCADA alarms** at the 62 monitored underpasses, preregistered per event before the data are opened. Pooled over all scored events: at least **30 flooded points**; model top-1 % recall at least **10 percentage points above B1**, and the lower end of the 95 % interval of the paired difference (bootstrap over events) above zero | Fewer than 30 points by month +12: **undecided**, not failed; the shadow phase continues for the ranking through a second rain season (below). Enough points and below the threshold: **failed** |
| P4 | Nothing unapproved leaves | Zero unapproved outputs in the external penetration test and in the decision-log check at every shift; no critical or high finding open at the gate | No go-live |
| P5 | Approvers find it useful | After each event, approvers rate usefulness on a 5-point scale; ≥ 70 % of ratings are 4 or 5, from at least two approver bodies (§2.1) and at least 10 ratings | Redesign and extend the shadow phase, or stop |
| P6 | Available when it matters | ResiRoute fresh (data less than 15 minutes old) during ≥ 99 % of MeteoUyarı warning hours | Fix before go-live; the printed book and B1 list remain the fallback |

**Why this ground truth, and is 30 points reachable?** The October 2026 test used 6 points, because
only news reports we could verify and archive were usable. Official incident logs are far larger:
for one day of that event the Valilik's register lists 1,277 water inundations (§10.1). If even a few per cent of
such reports carry a street address, one significant event gives more than 30 points. Whether the
log holds usable locations is checked on the 2026 log in phase 0, before P3 is frozen. SCADA
alarms are objective and time-stamped, but cover underpasses only, so they cannot show skill on
streets and sags. Rain events cluster in summer and autumn (the Güngören flood of 25 July 2026 and
the event of 14 October 2026), so phase 4 is placed to cover July–October; if phase 0 ends late,
the shadow phase moves to the next season rather than running through a dry one.

**Statistical power of P3.** A recall estimated from n flooded points has a standard error of about
√(p(1 − p)/n). At p ≈ 0.3 the 95 % interval is ±37 percentage points for one event of 6 points,
±16 points for 30 points and ±9 points for 100 points. The pilot can therefore detect only a large
difference between the model and B1; hence the +10-point threshold and the interval condition.

**Second rain season (only if P3 is undecided at month +12).** Months +13–24, run next to the
limited go-live: AKOM and SKKM keep scoring events; 2 PM lead and 1 PM hydrology, €10,595 excluding
KDV (0.59 M TRY; €12,714 with KDV if İBB pays, +3.3 % on the 5-year TCO). This is research work, so
it is the part a university-led TÜBİTAK 1001 project could fund instead (§2.5).

**Go/no-go matrix at the gate.**

| P4 | P5 | P3 | Decision |
|---|---|---|---|
| fail | any | any | No go-live. Extend shadow or stop |
| pass | fail | any | Extend shadow by six months once, then stop if P5 still fails |
| pass | pass | undecided (< 30 points) | Limited go-live as in the next row, plus the second rain season for P3; decision on the passability layer at month +24, by the two rows below |
| pass | pass | fail | **Limited go-live:** vehicle-class closures in the conservative direction only ("closed" and "likely closed"; no "likely passable" output reaches drivers or crews), coverage moves, and the **B1 ranking** for underpasses. The hydrology calibration is kept because it improves the inventory B1 also uses; hydrology maintenance falls from 2 to 1 PM a year |
| pass | pass | pass | Full go-live (§3.5, go-live block) |

### 2.4 Stakeholders and users

**Status of contacts (12 December 2026).** No Istanbul body named in §2.1 has been contacted, and
no partner has agreed to a pilot. Before submission the team presented ResiRoute to the people
below. All of them gave a positive view of the project and said they would support it. **All of
this feedback is verbal:** there is no written statement, letter of intent or institutional
commitment yet, and no one below speaks for their institution. Where we give no name, we did not
record one, and we name only the institution and the person's level.

| Person | Title and role | Institution | What they told us (verbal, before 12 December 2026) |
|---|---|---|---|
| Prof. Dr. Yusuf Yılmaz | Rector | Recep Tayyip Erdoğan University (RTEÜ), Rize | Positive view; will support the project |
| Dr. Öğr. Üyesi (Asst. Prof. Dr.) Mehmet Sevri | Head of the Department of Computer Engineering | RTEÜ | Positive view; will support the project |
| Dr. Öğr. Üyesi (Asst. Prof. Dr.) Tuğçem Partal | Deputy Head of Department | RTEÜ | Positive view; will support the project |
| Arş. Gör. (Res. Asst.) Muhammed Fatih Yentimur | Research assistant, Department of Computer Engineering | RTEÜ | Positive view; will support the project |
| Senior management staff (not named here) | — | Rize İl Afet ve Acil Durum Müdürlüğü (AFAD Rize) | Positive view; will support the project |
| Senior management staff (not named here) | — | Rize İl Sağlık Müdürlüğü (provincial health directorate, which runs 112 ambulance services in Rize) | Positive view; will support the project |
| Rıfat Sarı | Mayor | Altınözü Municipality, Hatay | Positive view; will support the project |

Titles: the rector's appointment and the mayor's office are public record; the academic titles
Dr. Öğr. Üyesi of Mehmet Sevri and Tuğçem Partal appear in the university's AVESİS and DergiPark
profiles; the administrative roles and the research assistant's title are as given by the team.

**What this shows and what it does not.** It is a first signal that a university, two provincial
directorates in Rize (disaster management and the 112 health service) and a municipality in
Hatay see value in the tool. Rize, with frequent Black Sea flash floods and landslides, is where we
ran the first second-city smoke test (§7); Hatay is the candidate for the next
(TECHNICAL_DESIGN §5.4). It does not replace an
Istanbul partner: phase −1 (§2.2) turns these conversations into written letters and asks AKOM
for its own. The roles in the table below follow from the public mandates in §2.1.

| Group | Who | Role in ResiRoute |
|---|---|---|
| Decides | İBB / AKOM management | Whether to host the pilot and, at the gate, whether to continue (§2.2) |
| Decides | İl Sağlık Müdürlüğü (SKKM), İBB İtfaiye, İBB Ulaşım / UKOME, KGM 1st Region | Whether their officers use the recommendations for their own outputs (§2.1) |
| Decides | AFAD İstanbul / İstanbul Valiliği | Whether CAP output is ever used, and through which official channel; place of the tool in the İstanbul İl Afet Müdahale Planı |
| Decides | İSKİ, İBB Ulaşım, MGM, İl 112 Acil Çağrı ve Koordinasyon Müdürlüğü | Whether to share inventories, gauge and SCADA data, IDF values, dispatch logs |
| Operates | AKOM duty operators (coordinating view); SKKM, İtfaiye and İBB Ulaşım duty officers (approvers); police liaison desk in AKOM (closure execution) | Read recommendations; each approver approves or rejects with their own account |
| Operates | ResiRoute company, İBB Bilgi İşlem | Calibration, hosting, maintenance, on-call (§3.5, §4) |
| Uses outputs | 112 health teams, İBB İtfaiye crews, field crews | Vehicle-class routes, team moves; SMS only as third channel after the 112 mobile data terminals and radio |
| Uses outputs | Drivers, bus operator İETT, Metro İstanbul (station entrances and replacement buses) | Approved closures through Waze for Cities (feeds Google Maps), İBB's variable message signs and its own traffic channels; Yandex Navigasyon is also widely used in Türkiye (we have no verified market-share figure) and we found no public closure-feed programme for it, so it is a phase-0 question. The share of drivers reached is **unknown** and is a pilot measurement |
| Affected | Residents who depend on critical facilities | Counted as people weighted by expected ambulance use (`PERSON_WEIGHTS` in `network/model.py`, TECHNICAL_DESIGN §5.1): care-home residents × 6.41, dialysis patients × 3, people in disability group homes × 2.31, women in maternity units × 2, residents × (1 + 1.31 × share aged 65+) |
| Affected | Arabic and Persian speakers; people with basic phones | Draft public alert (CAP) in Turkish, English, Arabic and Persian (Arabic and Persian need native-speaker review). Public and crew SMS are in Turkish only: one 160-character GSM-7 message. An Arabic SMS would need UCS-2 (70 characters a message); we leave it out by design and say so to AFAD |
| Represents | Dialysis patients' and disability associations | Review of the person weights (TECHNICAL_DESIGN §5.1) and of how group homes are listed; asked in phase 0 |
| Relays | Muhtarlar (neighbourhood heads) | The usual night-time channel in a neighbourhood; they receive approved public alerts through the district or AKOM, never recommendations |
| Relays | Mobile operators and BTK | Public SMS and cell broadcast reach phones only through the operators; how AFAD's channel works for a CAP draft is a phase 0 question with AFAD (we have not read the rules) |
| Supports | Kızılay and AFAD volunteers | Receive approved public alerts and closures; no approval role |

**User journey (illustrative, shadow mode).** The persona is a composite, not a real person, and the
times are an example of how the system would be used, not a record of what happened. ResiRoute
supports each competent authority; AKOM coordinates.

1. **13 October, afternoon.** The day-ahead forecast selects only a low scenario (on the real
   13 October the ECMWF forecast saw a 2-year storm; under the v1.3 rules, post-hoc, the
   Istanbul plan finds no move worth a point, and the frozen run's +1.7 points came from
   repositioning unoptimised synthetic teams).
   Because forecasts under-read convective cells, the AKOM duty operator prints the decision-book
   pages for that scenario and the two above it, in case power or the network fails overnight, and
   sends the same pages to the SKKM and the İtfaiye duty desk.
2. **14 October, evening.** Rain intensifies over the Asian side. The observation is flagged as
   uncertain, so ResiRoute steps up one return period. The shared picture shows that 4x2
   panel-van ambulances lose 8-minute access to two dialysis centres and a care home, while 4x4
   ambulances and fire vehicles still reach them.
3. **Night of 14–15 October.** The **SKKM duty officer** of the health directorate sees three
   proposed ambulance moves in her own queue, each with the coverage it adds; she approves two and
   rejects one with a note ("staging point occupied by the fire brigade"). The **İBB Ulaşım
   officer** in AKOM sees two proposed underpass closures for cars and 4x2 vans on İBB roads and
   approves them; the police liaison desk in AKOM passes them to the traffic teams. A third
   proposed closure lies on a KGM state road, so it goes to the KGM 1st Region duty officer. The
   AKOM operator follows all queues and the coordination log. Each decision enters the audit chain
   under the approver's own account.
4. **In a live deployment** (after the gate, not during the pilot) approved closures would reach
   Waze for Cities as CIFS and İBB's message signs, crews would get the move on their 112 terminal
   or radio first and by SMS as a fallback, and the CAP draft would go to AFAD İstanbul, which
   decides whether to send it. **In the shadow pilot nothing leaves the system**: the
   recommendations are stored next to each approver's actual decisions for the debrief (P5).
5. **After the event.** The event is preregistered and scored against AKOM's incident log and the
   112 dispatch log (P3); recalibration happens only between events (§4).

**Planned outreach (not yet started).**

| Organisation | What we will ask | Why |
|---|---|---|
| İBB AKOM | A 30-minute walkthrough of the online demo with a duty-shift lead; whether the split approval queue matches their coordination practice; interest in hosting a shadow pilot; read-only access to AKOM's rain-gauge feed (station, time, rainfall) | Pilot host; the gauges are the best measured feed |
| İstanbul İl Sağlık Müdürlüğü (SKKM) | Ambulance fleet mix, wading guidance, station and staging points; an SKKM observer on event nights; AVL and dispatch logs after events, under protocol | Approver of ambulance moves; replaces the conservative 4x2 threshold and the synthetic teams |
| İstanbul İl 112 Acil Çağrı ve Koordinasyon Müdürlüğü | How a shared picture could reach the call centre without adding load | Coordinates dispatch since Decree 201 |
| İBB İtfaiye | Fleet and stations; a duty officer for the debrief | Approver of fire moves |
| İBB Ulaşım / UKOME, İstanbul Emniyet traffic, KGM 1st Region | Who receives an approved closure and how (radio, AKOM liaison desk, UKOME protocol); underpass inventory | Executing agencies of closures |
| İSKİ | Underpass, drain and pump attributes; read-only SCADA water levels (underpass, time, level) | Replaces the class defaults that limit the measured test (§5, first risk) |
| AFAD İstanbul | Mapping of each output to the service groups of the İstanbul İl Afet Müdahale Planı; CAP channel rules | Mandate (§2.1) |
| A university hydrology group in Istanbul | Review of the scenario library, IDF calibration with MGM data, co-supervision of the recalibration; research partner for the funding route (§2.5) | Independent technical review; the academic adviser role |

### 2.5 Who pays, who contracts, and how it is bought

**The amounts to be moved** (from §3, including overhead and contingency; excluding KDV, because
procurement thresholds are set without KDV): pilot year **5.84 M TRY** (€105,379), go-live year
**4.52 M TRY**, steady state **2.57 M TRY a year** (at 55.4345 TRY/EUR).

**Procurement thresholds that apply** (Law 4734, values in force 1 Feb 2026 – 31 Jan 2027, set by
Kamu İhale Tebliği No. 2026/1, RG 22 Jan 2026, No. 33145,
[text](https://www.lexpera.com.tr/resmi-gazete/metin/kamu-ihale-tebligi-no-2026-1-33145); article
wording from [Law 4734](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.4734.pdf)). The 2027 values
will be published in early 2027 and are not known yet.

| Route in Law 4734 | Limit, excl. KDV | Fits |
|---|---:|---|
| Art. 22(d) direct procurement, bodies inside a metropolitan boundary | 1,021,827 TRY | Hosting, penetration test, legal review, MGM data as separate small purchases; **not** the staff work |
| Art. 21(f) negotiated procedure without announcement (at least three invited bidders) | 3,406,508 TRY | The steady-state service contract (2.57 M TRY a year) |
| Art. 19 open procedure | no upper limit | The pilot year (5.84 M TRY) or the go-live year (4.52 M TRY), if İBB buys them itself |
| Art. 3(f) exception | — | Purchases for R&D projects that national R&D institutions run or support (e.g. a TÜBİTAK project) fall outside 4734. R&D that a public body finances in full and uses only for itself does **not** |

**Contracting entity.** The team founds a company in a university technopark, with the academic
adviser's university as research partner. A company is needed both to receive a GovTech grant and
to bid for İBB service contracts; the university leads any TÜBİTAK project. The team has no legal
entity today; founding it is a phase −1 task.

**Year 1: who pays (sources checked on 2026-12-09 and 2026-12-10).**

| Option | What the source says | Role |
|---|---|---|
| **GovTech İstanbul (İSTKA)** | İBB, the district municipalities, İSKİ, İETT and İstanbul Valiliği may submit a problem until 31 May 2027, in monthly periods; municipal companies may not. Selected startups receive up to 500,000 TRY for a solution concept (four weeks) and up to 5 M TRY for an MVP (four months, extendable by three). The MVP grant is **paid after the institution accepts the product**; the institution has no financial obligation, may use the MVP free of charge, and the startup keeps the IP ([ShiftDelete, 23 Oct 2026](https://shiftdelete.net/govtech-istanbul-destek-programi); portal [govtech.istanbul](https://govtech.istanbul/)). Startup eligibility rules were not published in what we read | **Primary** for phases 0–3 |
| **İBB service contract** (Law 4734 Art. 21(f)) | Limit 3,406,508 TRY excl. KDV (table above) | **Co-funding** for phase 4 (shadow operation) |
| **TÜBİTAK 1001** | The project leader must hold a doctorate and be on the staff of the host (a university, a public body, or a private organisation where the leader has worked for at least six months); up to 3,000,000 TRY, up to 36 months ([TÜBİTAK 1001](https://tubitak.gov.tr/tr/destekler/akademik/ulusal-destek-programlari/1001-bilimsel-ve-teknolojik-arastirma-projelerini-destekleme-programi)). Routine data collection and infrastructure projects are not funded, and **no member of the project team may have a project with the same or similar content running, finished or proposed at TÜBİTAK or another institution** ([1001: points to check before applying](https://tubitak.gov.tr/sites/default/files/2024-04/1001_basvurudan_once.pdf)) | **Research only, separate from the pilot budget** (below) |
| İBB–university protocol paid from İBB's budget | R&D financed in full by İBB for its own use is not exempt (Art. 3(f)) | Not used in year 1 |
| TÜBİTAK 1505 / 1711 | 1505: the customer must be a capital company ([TÜBİTAK 1505](https://tubitak.gov.tr/tr/destekler/sanayi/ulusal-destek-programlari/1505-universite-sanayi-isbirligi-destek-programi)); 1711: the 2026 call closed in September and the customer is a company ([2026 call](https://tubitak.gov.tr/tr/duyuru/1711-yapay-zeka-ekosistem-2026-yili-cagrisi-acildi)) | Not used: İBB is not a company |

**Cost allocation: each work package has one payer** (pilot year, excl. KDV, with the 10 %
contingency, at €3,345.73 per software or lead PM and €3,903.35 per hydrology PM; arithmetic in
§3.5).

| Work package (§3.5) | M TRY | Paid by |
|---|---:|---|
| Routing profiles 4 PM, live feeds 3 PM, security and offline 2 PM, network 3 PM | 2.225 | GovTech (MVP) |
| Hydrology calibration 6 PM | 1.298 | GovTech (MVP) |
| Protocols, liaison, KVKK file 3 PM | 0.556 | GovTech (concept stage, then MVP) |
| Pilot hosting and burst; penetration test | 0.470 | GovTech (MVP) |
| **GovTech total** (cap 0.5 + 5.0 = 5.5 M TRY) | **4.550** | |
| Shadow operation 4 PM, training 1.5 PM; legal work, decision books, MGM data | 1.292 | İBB, Art. 21(f) service contract (1.55 M TRY with KDV) |
| **Pilot year** | **5.842** | = €105,379 (§3.5) |

**No cost is claimed from two programmes.** The pilot budget assigns nothing to TÜBİTAK 1001. Because
of the similarity rule above, team members on the GovTech project cannot also sit on a 1001
project with similar content. A 1001 project is therefore possible only as **the university
hydrology group's own research**, led by its doctoral researcher, on a distinct question: for
example, how well probabilistic passability matches incident logs and SCADA alarms over two rain
seasons. Its outputs would be licensed MIT to the project. The second rain season of P3 (§2.3,
0.59 M TRY) is the only pilot cost such a project could replace; if it does, İBB does not pay it.

**Cash flow and bridge.** GovTech pays only after acceptance, so the company pre-finances the work.
The concept-stage work (0.556 M TRY) is repaid after four weeks except 0.056 M TRY. The MVP work
(3.993 M TRY) runs at about **0.57 M TRY a month for seven months** (phases 1–3, months +1 to +8,
which needs the three-month extension) and is repaid at acceptance. Peak exposure:
3.993 + 0.056 = **4.05 M TRY (about €73,000)**, just before acceptance. The bridge is **not
secured**. Named options:

* TÜBİTAK BiGG Yatırım (1812): in the 2026-1 pre-seed call, 1,350,000 TRY for 3 % equity, after an
  accelerator programme ([TÜBİTAK, 2 Mar 2026](https://tubitak.gov.tr/tr/duyuru/1812-yatirim-tabanli-girisimcilik-destek-programi-2026-1-tohum-oncesi-yatirim-cagrisi-basvuruya-acildi)).
  The 2027 calls are not yet published, and the timing may not fit. It would leave 2.70 M TRY open.
* Founders' or angel equity, or a bank working-capital loan against the signed GovTech contract
  (no bank asked; interest not budgeted).

**Rule:** if, at the end of phase −1, the bridge covers less than the peak, the MVP scope is cut to
what the bridge covers (software first, hydrology last), and the rest of phases 1–3 moves to the
İBB service contract in the next budget year. The shadow phase (months +7–12) falls in 2028 at the
earliest, so its contract needs a line in İBB's 2028 budget, adopted in November 2027; İBB's 2027
budget is already adopted.

**Phase −1 calendar (proposed; no Istanbul partner contacted yet).** January 2027: request the AKOM walkthrough.
February: walkthrough; letters of intent from AKOM and the adviser's university. March: company
founded; technopark application; bridge options checked. **By 30 April 2027:** İBB (AKOM) files the
problem on govtech.istanbul, one monthly period before the 31 May 2027 deadline, which stays as
the fallback. If İBB does not file by 31 May 2027, GovTech is closed to us and the pilot needs the
İBB route of Art. 19 (open procedure) in a later budget year.

**Year 2 onwards: budget owner.** İBB (AKOM, or Bilgi İşlem for hosting), bought as a yearly service
contract under Art. 21(f) and the go-live block under Art. 19. For scale, the steady state of
3.06 M TRY a year including KDV is about 0.0005 % of İBB's 2027 budget of 565 billion TRY
([NTV, 21 Nov 2026](https://www.ntv.com.tr/gundem/ibbnin-565-milyar-liralik-2027-butcesi-kabul-edildi-1751833)).
A second route to check with AFAD: Law 5902 Additional Art. 1(5) requires a metropolitan
municipality to spend at least one thousandth of its last realised budget expenditure on
AFAD-approved disaster investment projects; whether a software go-live qualifies is not known.
If neither İBB nor AFAD takes the cost at the gate, the exit plan of §5 applies.

**Procurement points for the yearly service.** (1) A yearly Art. 21(f) contract renewed for four
years needs the appropriation programmed for each year (Law 4734 Art. 62(a)); continuing services
for the next year may be tendered before the current year ends (Art. 62(b)). (2) The incumbent
wrote the system, so the three invited bidders could look pro forma. The MIT licence, the open
standards and the run-books (§3.5, §4) let any qualified firm bid; the technical specification
must describe the service, not the team. (3) Hosting, the penetration test, legal review and MGM
data are different services, bought separately under Art. 22(d); Art. 5 forbids splitting a
purchase to stay below a threshold, so each must be a distinct need, not a slice of the staff
contract.

## 3. Costs

**Headline (estimate, procurement view, including 20 % KDV, overhead and 10 % contingency): the
system costs about €55,200 a year to run (3.06 M TRY), after a pilot year of about €126,200 and a
go-live year of about €97,300; the 5-year total cost of ownership is about €389,200.** Staff time
is about three quarters of it. Infrastructure, data and SMS are a small share; they are not the
headline. §3.6 gives the range (€332k–524k) and §10 sets the cost against the benefit.

### 3.1 Unit prices used

| Item | Published price | Source |
|---|---|---|
| **Domestic** cloud server, Türkiye location: 8 cores / 16 GB / 130 GB NVMe ("Cloud Server 8"); 5 cores / 8 GB ("Cloud Server 4"); 3 cores / 4 GB ("Cloud Server 2") | 1,169.99 / 689.99 / 449.99 TRY a month; the page does not say whether KDV is included, so we add 20 % | [teknosos.com.tr, cloud servers](https://www.teknosos.com.tr/en/bulut-sunucu?chc=4) |
| **International benchmark** (not eligible for this data, §3.4): Hetzner CPX42 / CPX32 / CPX22, Nuremberg (NBG1) | €69.99 / 35.99 / 19.99 a month excl. VAT; Helsinki is cheaper (€59.49 / 30.49 / 16.99) | [hetzner.com/cloud/regular-performance](https://www.hetzner.com/cloud/regular-performance/) |
| Hetzner burst server CPX62 | €0.1779 an hour excl. VAT (one hourly rate shown for all locations) | same |
| Hetzner backups | "starting at € 1.0980" a month per instance, excl. VAT | same |
| Bulk SMS, 100,000-message standard package (Netgsm) | 14,798 TRY incl. 20 % KDV and 10 % ÖİV (≈ €266.95); valid one year, unused messages lapse | [netgsm.com.tr/fiyatlar](https://www.netgsm.com.tr/fiyatlar/) |
| Turkish minimum wage 2026, gross (+27 % on 2025) | 33,030 TRY a month | [Ministry of Labour, 23 Dec 2025](https://csgb.gov.tr/cgm/haberler/23122025/) |
| Employer cost of minimum wage, no incentive | 40,874.63 TRY a month | [alomaliye.com, 23 Dec 2025](https://www.alomaliye.com/2025/12/23/2026-yili-asgari-ucreti-2026-yili-asgari-ucret-bilgilendirme/) |
| Software engineer salary, 2026 (job-portal data, net or gross not stated) | 54,600 TRY (0–1 years), 69,100 (2–4), 78,700 (5–9) a month, averages | [eleman.net](https://www.eleman.net/meslek/yazilim-muhendisi/maas) |
| Overtime premium | +50 % on the hourly wage | Labour Law No. 4857, Art. 41 ([mevzuat.gov.tr](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.4857.pdf)) |

### 3.2 Data and licences

| Data | Terms | Source |
|---|---|---|
| ECMWF open data (IFS, ENS, AIFS) | CC-BY-4.0, "made available to the public free of charge" (delivery services may be charged) | [ecmwf.int open data](https://www.ecmwf.int/en/forecasts/datasets/open-data) |
| EUMETSAT H SAF precipitation (H60B, H90) | Free of charge under the EUMETSAT SAF data policy; free registration for the H SAF download centre, otherwise via EUMETCast/UMARF | H SAF FAQ, <https://hsaf.meteoam.it/Faq>. **Verification gap:** this page returned HTTP 404 to our fetcher on 2026-12-08. The statement comes from a search-engine index of the page and must be confirmed before the pilot. |
| Copernicus DEM GLO-30 / GLO-90 | "available worldwide with a free license"; attribution required | [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) |
| OpenStreetMap | ODbL; attribution and share-alike for the database | `network/osm.py` (`OSM_ATTRIBUTION`) |
| Waze for Cities (closure feed) | "a free data-sharing partnership" | [waze.com/ccp](https://www.waze.com/ccp) |
| **MGM** IDF values and archive rainfall | **Sold**, not free: MGM sells data and products against payment, and its meteorological data sales system (MEVBİS) is listed among its paid products; we found no price for IDF analyses or archive series ([MGM paid products](https://mgm.gov.tr/site/urunler.aspx)) | **Allowance €1,000 in year 1 and €250 a year after (assumption)**, until a MEVBİS quote; ask MGM whether a protocol with İBB or academic use changes the price |
| Basemap for the dashboard | MapLibre and the fonts are bundled with the application (v1.3, SECURITY.md). Only the optional OpenStreetMap background tiles come from the internet (tile.openstreetmap.org, free for light use under the OSM tile usage policy, not for an operations centre's load) | Phase 3 replaces them with a self-hosted OSM vector-tile extract (ODbL), so the licence cost stays €0 (§6) |
| Municipal inventories (İSKİ, İBB), AKOM gauges, 112 fleet data and logs | In kind under the data-sharing protocols; Presidential Decree No. 4, Art. 51, requires data usable in disasters to be shared with AFAD free of charge, but not with a contractor | to be agreed |

### 3.3 Staff-cost basis (estimate)

There is no official salary scale for engineers that we could cite. We therefore express the
employer cost of each role as a multiple of the 2026 minimum-wage employer cost (40,874.63 TRY),
and check it against job-portal salaries: 3 × is 122,624 TRY a month of employer cost, which
corresponds to a mid-level (2–9 years) software engineer in the eleman.net averages once
employee taxes and contributions are added (our reading; the portal does not say whether its
figures are net).

| Step | Value | Basis |
|---|---|---|
| Software/GIS engineer, project lead | 3.0 × → €2,212.05 per person-month (PM) | 3 × 40,874.63 ÷ 55.4345 |
| Hydrology engineer (scarcer specialist) | 3.5 × → €2,580.73 per PM | assumption |
| 2027 wage indexation, in EUR | × 1.10 → €2,433.26 and €2,838.80 per PM | **assumption.** The 2027 minimum wage was not yet set on 2026-12-09; the 2026 rise was 27 %, and if Turkish wages keep rising faster than the lira falls against the euro, staff cost in EUR drifts up. Sensitivity: + 10 % every year (§3.6) |
| Loaded rate | × 1.25 → €3,041.57 and €3,548.50 per PM | **assumption:** equipment, office, travel to AKOM, insurance, or a university overhead |
| Contingency | + 10 % on every line | assumption |
| KDV | + 20 % on everything İBB buys (staff services, hosting, tests, legal, printing); SMS already includes KDV and ÖİV; MGM fees and insurance are shown gross | the budget holder's view; under a grant (§2.5) the staff KDV would not arise |

Sensitivity: 2.5 × (below the job-portal entry level, so optimistic) to 4.5 × (senior staff)
for all roles.

### 3.4 Hosting a Turkish public body may use

Presidential Circular 2019/12 requires critical data to be stored in Türkiye and bars public
bodies' data from cloud storage services other than the bodies' own systems or domestic providers
under their control ([summary, RG 6 Jul 2019, No. 30823](https://www.alomaliye.com/2019/07/06/bilgi-ve-iletisim-guvenligi-tedbirleri-2019-12/)).
New public information systems must follow the CBDDO *Bilgi ve İletişim Güvenliği Rehberi*. Since
the 2024 amendment of KVKK Art. 9 (Law 7499), a transfer of personal data abroad needs, among other
routes, a standard contract notified to the Authority within five working days
([KVKK notice, as published by alomaliye.com, 30 Oct 2024](https://www.alomaliye.com/2024/10/30/kvkk-standart-sozlesme-bildirim-modulu/)).
A German cloud is therefore only a price benchmark.

| Option | Annual price, 3 servers (prod 8 vCPU / 16 GB, database and web 4 vCPU / 8 GB, staging 2 vCPU / 4 GB) | Status |
|---|---:|---|
| İBB Bilgi İşlem virtual machines | internal to İBB, unknown to us | **Preferred**; in kind |
| Domestic retail cloud (Cloud Server 8 + 4 + 2) | 2,309.97 TRY × 12 = 27,719.64 TRY ≈ **€500** excl. KDV | Published; a retail product with no stated SLA or certification |
| International benchmark (Hetzner NBG1, CPX42 + 32 + 22, + 20 % backups) | (69.99 + 35.99 + 19.99) × 12 × 1.2 = **€1,813.97** excl. VAT | Published; not eligible |
| **Budget allowance, pilot**: domestic enterprise cloud with SLA and ISO 27001, one site | **€3,600** excl. KDV | **Assumption**, about 2 × the international benchmark, until a quote |
| **Budget allowance, production**: two domestic sites (active and standby) | **€7,200** excl. KDV | **Assumption** |
| Burst compute for scenario-library recomputation | **€100** a year | Assumption: one extra 8-core server for a few weeks (domestic list price 1,409.99 TRY a month for "Cloud Server 10") |

### 3.5 Itemised costs (estimate)

**Pilot year: work packages, split into one-off product work and Istanbul-specific work** (this
split is what §7 uses for other cities).

| Work package | PM | One-off product | Istanbul-specific | Role |
|---|---:|---:|---:|---|
| Routing profiles (OSRM/pgRouting, 8 classes) and city-scale performance (P2) | 4 | 4 | 0 | software |
| Live feeds (H SAF, ECMWF, AKOM gauges, field reports), staleness rules | 3 | 3 | 0 | software |
| Security and offline: per-user accounts via İBB's identity provider, self-hosted basemap tiles (MapLibre and fonts are already bundled), fixes after the penetration test | 2 | 2 | 0 | software |
| Network: OSM → PostGIS for all 39 districts, tag review, catchments, road owner per link | 3 | 0 | 3 | software |
| Hydrology calibration: IDF with MGM, İSKİ inventory for 874 underpasses, pumps and drains | 6 | 1 | 5 | hydrology |
| Protocols, liaison with seven institutions, KVKK file, funding and procurement | 3 | 0 | 3 | lead |
| Shadow operation, analyst in AKOM on event nights, preregistration, scoring, reporting | 4 | 0 | 4 | lead |
| Training (8 AKOM operators and the approvers' duty officers), one exercise, knowledge transfer to the İBB counterpart | 1.5 | 0.5 | 1 | lead |
| **Total** | **26.5** | **10.5** | **16** | |

| Pilot-year line | Arithmetic | EUR |
|---|---|---:|
| Software 12 PM, hydrology 6 PM, lead 8.5 PM, at 2027 rates | 12 × 2,433.26 + 6 × 2,838.80 + 8.5 × 2,433.26 | 66,914.51 |
| Loaded (× 1.25) | | 83,643.14 |
| Hosting (pilot allowance) and burst | 3,600 + 100 | 3,700.00 |
| Penetration test before P4 | **assumption** | 4,000.00 |
| Legal and KVKK work (DPIA, VERBİS entry, protocol review) | **assumption** | 3,000.00 |
| Decision books | 38 districts × 6 return periods (2 to 100 years, so that the one-level step-up rule can be followed on paper) × 2 pages × 10 copies × 2 prints × €0.05 (**assumed** price per page). The demonstration book has fewer return periods | 456.00 |
| MGM data | allowance (§3.2) | 1,000.00 |
| Crew SMS | none: shadow mode sends nothing | 0 |
| Contingency (10 %) | | 9,579.91 |
| KDV (20 %) on the taxable lines with their contingency | | 20,855.81 |
| **Pilot year** | | **126,234.87** |

**Go-live block (year 2, only after a positive gate).** 7 PM software and 1 PM lead for production
hardening, high availability, İBB single sign-on, 112 MDT/CAD and police-liaison integration,
Waze for Cities onboarding, the CAP channel agreement with AFAD and the DPIA update for live crew
SMS (loaded €24,332.55); a full penetration test (€5,000, assumption); legal work on the
agreements (€2,000, assumption); knowledge transfer to İBB Bilgi İşlem, 1 PM software and 0.5 PM
lead (loaded €4,562.35).

**Steady state (from year 2).**

| Line | Arithmetic | EUR a year |
|---|---|---:|
| Maintenance and releases 5 PM, recalibration and inventory updates 2 PM (hydrology), exercise, refresher and reporting 0.5 PM | (5.5 × 2,433.26 + 2 × 2,838.80) × 1.25 | 23,825.62 |
| Two-person on-call rota | see below: 1.5 PM-equivalent × 2,433.26 × 1.25 | 4,562.35 |
| Production hosting (two domestic sites) and burst | 7,200 + 100 | 7,300.00 |
| Yearly penetration retest | **assumption** | 3,000.00 |
| Legal and KVKK upkeep | **assumption** | 1,000.00 |
| Decision-book reprints | as above | 456.00 |
| Crew SMS, one 100,000-message package (third channel after 112 terminals and radio) | published price; sender-name (originator) registration needed | 266.95 |
| MGM data | allowance | 250.00 |
| Professional liability insurance | **assumption**, no quote | 1,500.00 |
| Contingency (10 %) | | 4,216.09 |
| KDV (20 %) | | 8,831.67 |
| **Steady state, per year** | | **55,208.69** |

**On-call arithmetic (assumptions marked).** Istanbul has about 30 MeteoUyarı yellow-or-higher
warning days a year (**assumption**; to be counted from MGM's warning archive in phase 0). On each
of them two engineers are on standby (primary and backup): 60 standby days × 25 % of a 7.5-hour day
(**assumed** standby allowance) = 112.5 hours; plus 4 hours of active work per warning day at the
overtime rate of Law 4857 Art. 41: 30 × 4 × 1.5 = 180 hours. Total 292.5 hours ÷ 195 hours per
month = **1.5 PM-equivalent**. Service level: a 30-minute response during orange and red
warnings; outside warnings, the next working day.

### 3.6 Five-year total cost of ownership (estimate)

| Year | Staff, loaded | Purchased (excl. KDV) | SMS, MGM, insurance | Contingency | KDV | Total (EUR) |
|---|---:|---:|---:|---:|---:|---:|
| 1 (pilot) | 83,643 | 11,156 | 1,000 | 9,580 | 20,856 | **126,235** |
| 2 (go-live + steady) | 57,283 | 14,756 | 2,017 | 7,406 | 15,849 | **97,310** |
| 3 | 28,388 | 11,756 | 2,017 | 4,216 | 8,832 | **55,209** |
| 4 | 28,388 | 11,756 | 2,017 | 4,216 | 8,832 | **55,209** |
| 5 | 28,388 | 11,756 | 2,017 | 4,216 | 8,832 | **55,209** |
| **5-year TCO** | | | | | | **≈ 389,200** |

Year 2 holds the go-live block in place of the yearly items it supersedes: the go-live penetration
test (€5,000) replaces the yearly retest (€3,000), and the go-live legal work (€2,000) replaces the
yearly legal upkeep (€1,000). Adding both would give €102,590.

Staff is 76 % of the cost before contingency and KDV. Hosting and burst are 17 % of the
steady-state cost before contingency and KDV.

| Sensitivity | Pilot year | Steady state | 5-year TCO |
|---|---:|---:|---:|
| Central (3.0 × / 3.5 ×, 2027 indexation once) | 126,235 | 55,209 | ≈ 389,200 |
| All roles 2.5 × | 104,488 | 47,848 | ≈ 331,600 |
| All roles 4.5 × | 175,417 | 71,937 | ≈ 524,300 |
| Staff cost in EUR + 10 % every year | 126,235 | 63,078 (year 3) | ≈ 434,400 |
| No 2027 indexation | 116,198 | 51,802 | ≈ 362,000 |

**Per resident.** Istanbul has 15,754,053 residents (TÜİK, 2025 address-based register, as
reported by [Bloomberg HT](https://www.bloomberght.com/turkiye-nin-nufusu-yuzde-0-5-artisla-86-1-milyon-oldu-3768634)):
the steady state is about **€350 a year per 100,000 residents**, and the 5-year TCO about €2,470
per 100,000.

Not included: partner time (operators, approvers, İBB IT, data owners); İBB's internal hosting if
used instead of the allowance; inflation beyond the 2027 indexation; discounting.

## 4. Maintenance

| Task | Frequency | Owner | Effort (estimate) |
|---|---|---|---|
| OSM network refresh, diff review of underpass/bridge tags | Monthly | Software engineer | 1 day |
| Inventory updates (new underpasses, pumps, drains) | When İSKİ/İBB report changes; at least each quarter | Hydrology engineer | 1–2 days |
| Scenario library recomputation | After any calibration change, at least yearly | Software engineer (burst server) | 1 day |
| Post-event recalibration: score the event with a new preregistration; recalibrate only between events, never on a scored event | After each significant event | Hydrology engineer + lead | 3–5 days |
| IDF review with MGM | Yearly | Hydrology engineer | 2 days |
| Feed monitoring (H SAF, ECMWF, AKOM gauges): stale data → "likely closed", alarm to on-call; ResiRoute stale for more than 15 minutes → approvers use the printed book and the B1 list | Continuous, automatic | System; on-call engineer | — |
| On-call during weather warnings (MeteoUyarı yellow and above) | Event-driven, about 30 days a year (assumption) | Two-person rota (primary and backup); 30-minute response during orange and red | 1.5 PM-equivalent a year, paid (§3.5) |
| Decision-book reprint (38 districts × 6 return periods × 2 pages, 10 copies) | After each recomputation, about twice a year | Lead; printing bought | €456 a year (§3.5) |
| Audit-chain head anchoring: a short hash and a QR code printed at each shift change, and the full head hash sent automatically by registered e-mail (KEP) to a second institution | Each shift | System; duty operator signs the printout | 1 min |
| Exercise (tatbikat) with AKOM and the approvers' duty officers, and a refresher for new staff | Yearly | Lead | inside the 0.5 PM a year |
| Knowledge transfer to the named İBB Bilgi İşlem counterpart: run-books, shadowing of releases | From month 3; handover in the go-live year | Software engineer | 1.5 PM in year 2 (§3.5) |
| Dependency and security updates | Monthly | Software engineer | 0.5 day |

## 5. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Measured test does not beat B1 | **Occurred** on the October 2026 event (6 points) | High for the flood ranking and for civilian closures on links B1 does not list; none for the emergency-vehicle closures, coverage and approval layers (fallback: the B1 list) | Published unchanged (preregistration). Pilot phase 1 calibrates the underpass inventory; if B1 still wins on the pilot's scored events, ResiRoute uses B1 ranking for underpasses and keeps the vehicle-class, coverage and approval layers, which do not depend on it |
| Municipal inventories not shared | Medium | High | Start with OSM-derived defaults (labelled); request only the minimum fields; seek a data-sharing protocol in phase 0 |
| Satellite rainfall misses a convective burst | High | Medium | Select scenarios, do not compute millimetres; step up one return period under uncertainty; AKOM's own gauges can be added as a measured feed |
| Over-closure (too many "likely closed") reduces trust | Medium | Medium | Priority closures that add less than one point of coverage are not proposed (v1.3); report the share of links per status and the share of recommended closures executed per district for each event (§2.2, phase 4); operators can reject a recommendation, and rejections are logged and reviewed. The CBA prices no detour cost, so it cannot price over-closure |
| Wrong vehicle threshold for the actual fleet | Medium | High | Calibrate with 112 in phase 1; keep the conservative value until then |
| Unapproved output escapes | Low | Very high | `require_approved` in every channel, HTTP 409, tests; security test P4; shadow mode publishes nothing |
| Audit log rewritten wholesale | Low | High | Anchor the head hash outside the system each shift |
| Feed or server outage during an event | Medium | High | Stale data → likely closed; if ResiRoute is stale for more than 15 minutes, approvers switch to the printed decision book and its B1 watch list; from go-live a standby node in a second domestic data centre (§3.4) |
| Key-person dependency in a small team | High | Medium | Open-source code (MIT), documentation, CI, run-books; two-person on-call rota (§3.5); a named İBB Bilgi İşlem counterpart from month 3 and a costed knowledge transfer (§3.5). If İBB declines to take over, the exit plan is to export the decision book and the B1 list, archive the audit log under the retention rules (§6) and switch the servers off |
| Alert fatigue or confusion with official alerts | Medium | High | ResiRoute never publishes to the public; the authority decides; default CAP `status = Exercise`, an example sender address (`resiroute-demo@example.org`) the sender name "ResiRoute exercise message (not an official agency)" and a headline that starts with "EXERCISE:"; Waze descriptions carry the same mark; the public SMS starts with "TATBIKAT-ResiRoute" and names no real authority |
| Central–local coordination delays (İBB with the governor, AFAD, the health directorate, 112 and the police) | High | High: every phase slides with phase 0 | Phase 0 planned at 3–9 months (§2.2); start with AKOM-only data; add each partner's data only when its protocol is signed; the split approval queue lets one approver join without the others |
| Approver competence: an output approved by someone not competent to decide it | Medium | Very high (legally void decision, *hizmet kusuru*) | Approval queue split by competent authority (§2.1); a role that is not competent for an item is blocked in the dashboard and refused by the API with HTTP 403 (`decision/roles.py`), but roles are self-asserted until per-user sign-on (phase 3); output-to-service-group mapping with AFAD İstanbul in phase 0 |
| Competing priority: earthquake preparedness dominates AKOM's agenda | High | Medium | Present the engine as hazard-agnostic (earthquake road blockage uses the same access and approval chain); keep the pilot's demand on AKOM to the debriefs |
| Change of leadership or political priorities at İBB | Medium | High | Protocols signed at directorate level; open code and data so any successor can continue or stop cleanly |
| Data-sharing protocol revoked mid-pilot | Low | High | Each feed optional; fall back to OSM defaults with their labels; the exit plan above |
| A commercial vendor offers a "free" pilot | Medium | Medium | Open standards and MIT licence keep the city free to switch; the comparison is on preregistered scores, not demos |

## 6. Legal and ethical

**We are not lawyers. This section is a checklist for İBB's data protection officer (DPO) and
legal department, not a legal opinion.**

* **KVKK (Law No. 6698 on the Protection of Personal Data, Resmî Gazete 7 April 2016, No. 29677;**
  [mevzuat.gov.tr](https://www.mevzuat.gov.tr/mevzuatmetin/1.5.6698.pdf), consolidated text read on
  2026-12-10). The pilot processes little personal data, but some of it is sensitive in context:
  approvers' identities, crew phone numbers, team positions (**employee location data**) and, in
  field reports, possibly health data. Art. 5(2) lists the cases in which data may be processed
  without explicit consent, among them (c) the performance of a contract with the data subject,
  (ç) the controller's legal obligation and (f) the controller's legitimate interest. Art. 7
  requires erasure, destruction or anonymisation once the reason for processing ends. Art. 16
  requires registration in VERBİS before processing unless the Board has exempted the controller;
  **İBB's VERBİS entry must be checked and updated for the pilot** (phase 0). Since the 2024
  amendment of Art. 9 (Law 7499), a transfer abroad needs, among other routes, a standard contract
  notified to the Authority within five working days (§3.4); the design avoids any transfer abroad.
* **Who is controller and who is processor.** A controller (*veri sorumlusu*, Art. 3(1)(ı)) decides
  the purposes and means; a processor (*veri işleyen*, Art. 3(1)(ğ)) processes on the controller's
  behalf. The contractor company is never a controller.

  | Data | Controller | Processor | Basis for the transfer into ResiRoute |
  |---|---|---|---|
  | AKOM data, İBB approvers' identities, the audit log, İtfaiye crews | İBB | The company, under a written processing agreement; hosting and SMS providers as sub-processors approved by İBB | — (İBB's own data) |
  | 112 crews: identities, phone numbers, positions of health teams | İl Sağlık Müdürlüğü | İBB's system and the company, under the data-sharing protocol (phase 0) | Art. 8(2)(a): one of the Art. 5(2) conditions, chosen by İl Sağlık's DPO |
  | SKKM, KGM and police approvers' identities | Each approver's own institution | As above | As above |

  **The processing agreement** binds the company to İBB's instructions, the security measures of
  Art. 12(1), confidentiality that continues after the work ends (Art. 12(4)), breach notice to İBB
  without delay (İBB reports to the Board under Art. 12(5)), no sub-processor without approval,
  and deletion or return of all data at the end. Under Art. 12(2) İBB stays jointly responsible
  with the company for the security measures, so İBB's DPO must approve the agreement.
* **Data inventory (proposed, for the DPOs).**

  | Data item | Purpose | Legal basis (to be confirmed by the controller's DPO) | Retention (proposal) | Location | Recipients |
  |---|---|---|---|---|---|
  | Approver identity (name, institution, role) | Accountability of each decision | Art. 5(2)(ç) legal obligation, or (f) legitimate interest, of the approver's institution | **Off-chain identity map**, kept for the statutory limitation period that the legal department sets, then destroyed | İBB or domestic host (§3.4) | Approver's own institution, auditors |
  | Pseudonymous approver ID in the audit chain | Tamper-evident record | as above | With the audit chain; once the identity map is destroyed it is no longer personal data | same | same |
  | Crew phone numbers | Fallback SMS to crews (third channel) | **İl Sağlık's own basis** (for example Art. 5(2)(ç), or (c) for staff on contract), then transfer under the protocol. İBB and the company cannot rely on the employment contract: they are not party to it | While the crew member is on the roster; deleted at the next roster update | same | SMS provider (domestic) |
  | Team positions (staging points, moves) | Coverage and relocation | as for crew phone numbers | Event plus debrief, then aggregated to station level | same | Approvers of §2.1 |
  | Field reports | Hazard input | Art. 5(2)(ç) or (e) for the hazard fields | Structured fields only in the pilot (below) | same | AKOM |

  **Health data in field reports (Art. 6).** A free-text report about a trapped person can contain
  health data, a special category (Art. 6(1)). Processing it needs one of the conditions of
  Art. 6(3), for example (c) protecting the life of a person who cannot consent, and the adequate
  measures the Board sets (Art. 6(4)). ResiRoute does not need such data. **In the pilot, field
  reports enter as structured fields only** (place, time, cause, depth class); free text is not
  stored, so no special-category data enter the system. If AKOM wants free text later, its DPO
  decides the Art. 6(3) basis first.

  **Public outputs carry no names.** The CAP note names the approving role and the decision ID
  (in the demonstrator: "Approved by Governorship / AFAD (exercise role; decision R0076)"); CIFS
  and the public SMS carry no approver at all. The name stays in the internal audit and, in the
  pilot, in the access-controlled identity map.

  **Why pseudonymous IDs.** An append-only hash chain cannot delete a name without breaking the
  chain, which would conflict with Art. 7. The chain therefore stores only a pseudonymous approver
  ID; the mapping from ID to person is kept outside the chain and can be destroyed on schedule
  (retention by design). This needs a small change in the audit module before the pilot.
* **Identity and security.** Today one shared bearer token protects the approve and reject
  endpoints, and the operator name is typed in, so the "named official" is not authenticated
  (SECURITY.md). **Before the shadow pilot (phase 3):** per-user accounts through İBB's identity
  provider (single sign-on with İBB's directory, or e-Devlet where an approver is outside İBB), one
  role per approver body (§2.1) taken from the account instead of chosen by the operator (the
  software already refuses a non-competent role, but the role is self-asserted today), multi-factor login for approvers, and server-side logs forwarded to
  İBB's security monitoring. Controls are mapped to the CBDDO *Bilgi ve İletişim Güvenliği Rehberi*,
  which new public information systems must follow under Circular 2019/12 (§3.4). An external
  penetration test is budgeted before P4 and before go-live (§3.5). Which identity system İBB
  offers is a phase 0 question.
* **Works without the internet.** The engine and the printed book do. The dashboard does too, except
  for its background map: MapLibre and the fonts are bundled with the application (v1.3), and
  without internet the roads, statuses and facilities still show, with the note "Basemap
  unavailable (offline)". The optional OpenStreetMap background tiles are the only external request, and they
  send operators' IP addresses to the OSM tile servers abroad. **Phase 3 replaces them with a self-hosted
  OSM vector-tile extract of Istanbul**, so the dashboard runs on the internal network alone and the
  licence cost of the basemap stays €0 (ODbL attribution).
* **The wallet module is excluded from the pilot.** It would process fare-card data, which needs a
  separate assessment.
* **Public alerts through official channels only.** ResiRoute produces CAP 1.2 and CIFS files. Only
  the alert authority (AFAD İstanbul under the governor, §2.1) decides whether to send a public
  warning and through which channel; AKOM is a municipal coordination centre, not an alert
  authority. During the pilot nothing is sent.
* **Liability.** The system recommends and never commands, and each output is approved by the
  officer of the competent body (§2.1), under their own account. This does not move liability away
  from the administration: an output that sends a 4x2 ambulance into water could be a service fault
  (*hizmet kusuru*) of the body that acted on it, and the MIT licence's "as is" clause does not
  change that. Hence: the passability layer goes live only if P3 passes, otherwise only the
  conservative outputs go live (§2.3); the service contract carries warranty and support terms; and
  professional liability insurance is budgeted (§3.5).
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

**Tested on a second city (smoke test, 12 December 2026).** To check the first row of the table,
we pointed the unchanged package at Rize with nothing but a place name
([report](../validation/second-city-rize.md); `scripts/second_city_rize.py`). It imported Rize's central-district OSM network
(3,328 nodes, 4,004 links, 12 of them underpasses), ran a 50-year, 180-minute design storm with
400 Monte Carlo draws and gave the status of every link for all eight vehicle classes in
**287 s on one laptop, 285 s of it the OSM download** (1.7 s of computation); no code was changed.
On the 12 underpasses the classes already part ways: the 4x2 ambulance is "closed" on all of them
where a large SUV is "likely closed". What it did not do is the local work in the table: the
rainfall curve is the illustrative default, there is no DEM step in this importer (so no sags or
torrent roads), and without facility and ambulance data there is no coverage or team move. The
counts show that the chain transfers; they are not a flood map of Rize, and the person-month
estimates below are still untested.

**Estimate, reconciled with Istanbul.** Of the 26.5 PM of the Istanbul pilot year, 10.5 PM are
one-off product work (routing profiles, live feeds, security and offline assets) that no other city
pays again, and 16 PM are Istanbul-specific (§3.5). Istanbul's share is large because of its 874
underpasses, 39 districts, seven partner institutions and a six-month shadow phase. For a city of
1–5 million with one operating institution we estimate **4–7 PM of city-specific set-up**: network
review 1, local IDF curve 0.5, drainage and pump inventory 1–3, protocols 0.5–1, one scored shadow
event 1, training 0.5. That is €12,200–21,300 at the loaded Turkish rate (§3.3: 4 × 3,041.57 and
7 × 3,041.57), before contingency and taxes. **It is not the whole cost**: the city also pays the
running cost of the tier it chooses (§7.2), which at Istanbul's full configuration is about 9 PM of
staff time a year. A shared multi-city deployment would lower the per-city hosting cost.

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
implemented yet; we estimate it within the 4–7 person-months of city set-up above.

### 7.2 Configurations for areas with limited resources

The binding constraints in a low-resource city are people and data (a drainage inventory, a 24/7
duty desk, OSM underpass tags, a local IDF curve), not servers. ResiRoute therefore comes in three
tiers; a city can start at Tier 0 and move up.

| Tier | What it is | Staff | What is lost against Tier 2 |
|---|---|---|---|
| **0. Decision book** | The engineer's rule (the B1 watch list: underpasses first, then sags and streamside roads, by observed rain) plus our printed decision book: closures by vehicle class and team moves for each library scenario, computed once by the set-up team on an existing office laptop (not costed); crew SMS. **No model runs at event time** | Set-up 3 PM (book only), then 1.5 PM a year | No live feeds, no live probabilities, no re-planning during the event, no dashboard; decisions from paper |
| **1. One server** | Tier 0 plus one small server running the engine: forecast-driven scenario selection, vehicle-class status, coverage and moves, dashboard for one duty desk | Set-up 6 PM (within the 4–7 PM of §7), then 3 PM a year | No high availability, no 24/7 on-call, no penetration test; one site |
| **2. Full (Istanbul)** | Everything in §3: domestic hosting on two sites, on-call rota, security testing, split approval queue | Set-up 4–7 PM city-specific (§7; Istanbul: the pilot year), then about 9 PM a year | — |

**Reference city: Accra (Greater Accra Region, Ghana).** Chosen because it lies inside the Meteosat
disk (so the H SAF rainfall product of §7.1 applies) and because ILOSTAT has 2025 earnings data for
Ghana. Its flood history is not part of this estimate.

* **Local wages.** ILOSTAT, mean monthly earnings of professionals (ISCO-08 major group 2), 2025:
  Ghana **US$279.26** (GHS 3,506.65; PPP$667.94), Türkiye **US$1,603.64** (TRY 63,271; PPP$3,565.71)
  ([ILOSTAT, indicator EAR_EMTA_SEX_OCU_CUR_NB, queried 2026-12-09](https://rplumber.ilo.org/data/indicator/?id=EAR_EMTA_SEX_OCU_CUR_NB_A&ref_area=GHA&sex=SEX_T&classif1=OCU_ISCO08_2&timefrom=2015&format=.csv);
  [Türkiye](https://rplumber.ilo.org/data/indicator/?id=EAR_EMTA_SEX_OCU_CUR_NB_A&ref_area=TUR&sex=SEX_T&classif1=OCU_ISCO08_2&timefrom=2015&format=.csv)).
  We scale our Turkish rate by the ratio of the US-dollar values, 279.26 ÷ 1,603.64 = 0.17414:
  €2,433.26 × 0.17414 = **€423.73 per PM** (2027 basis; loaded €529.66). Only staff time is scaled;
  hosting and printing are priced in EUR as in Istanbul.
* **Population.** Greater Accra Region, 5,455,692 (2021 census, Ghana Statistical Service, via
  [City Population](https://www.citypopulation.de/en/ghana/admin/03__greater_accra)). Istanbul,
  15,754,053 (§3.6).
* **OSM completeness (checked).** An Overpass API query on 2026-12-09 for the box 5.50–5.75 N,
  0.35–0.05 W found 47,118 road ways from motorway to residential, 625 road ways tagged as bridges
  and 58 tagged as tunnels. Road geometry is dense; tunnels and underpasses are few, so the DEM sag
  detection carries more of the load, and a one-person-month mapping check of underpass tags is
  part of the set-up.
* **Hosting.** Tier 1 at Accra uses the Hetzner CPX32 benchmark (€431.88 a year). Ghana's
  data-residency rules were not checked. In Istanbul, Tier 1 uses the domestic "Cloud Server 4" (689.99 TRY a month = €149.36 a
  year).

| Tier | Istanbul (Turkish rates, incl. 20 % KDV and 10 % contingency): year 1 / per year after / 5 years | per 100,000 residents a year | Accra (local rates, 10 % contingency, local taxes not included): year 1 / per year after / 5 years | per 100,000 residents a year |
|---|---|---:|---|---:|
| 0. Decision book | €12,647 / €6,918 / €40,318 | €44 | €2,250 / €1,376 / €7,752 (no SMS priced) | €25 |
| 1. One server | €24,888 / €13,137 / €77,438 | €83 | €4,472 / €2,725 / €15,371 (no SMS priced) | €50 |
| 2. Full | €126,235 / €55,209 / €389,171 | €350 | **Not costed.** A like-for-like Tier 2 needs the 4–7 PM set-up, a 24/7 on-call rota, a penetration test and insurance at international prices, and hosting that meets Ghana's data rules, which we have not checked | — |

Arithmetic, Istanbul Tier 0: year 1 = (3 × 3,041.57 + 456 printing) × 1.10 × 1.20 = €12,647;
each later year = (1.5 × 3,041.57 + 456) × 1.10 × 1.20 + 266.95 SMS × 1.10 = €6,918. Accra Tier 0:
year 1 = (3 × 529.66 + 456) × 1.10 = €2,250; later years (1.5 × 529.66 + 456) × 1.10 = €1,376.
The other rows follow the same pattern with the staff and hosting given above (script-checked).

**Reading the table.** For Accra, Tiers 0 and 1 are the credible figures. At Tier 0 a city of
Accra's size pays about €1,400 a year once set up; the
expensive part of a full deployment is people, and it scales with local wages. The step from Tier 0
to Tier 1 buys live scenario selection, re-planning during the event and a dashboard; the step to
Tier 2 buys 24/7 resilience
and security for a city that will rely on the tool. Each step is only worth it if the pilot shows
that the added layers beat B1 (§10).

## 8. Affordability compared with alternatives

| Approach | What it gives | Cost evidence | Comparison with ResiRoute |
|---|---|---|---|
| Street-level flood sensors (NYC FloodNet) | Measured depth at one point | Hardware "below $200" per unit, "around $210" with mounting ([floodsense_sensor BOM](https://github.com/floodsense/floodsense_sensor)). NYC funded expansion from 31 to 500 locations with $7.2 million over five years ([NYU, 26 Jan 2023](https://engineering.nyu.edu/news/floodnet-tracking-system-set-large-expansion-across-all-five-boroughs-thanks-72-million-new)), about **$15,350 per added location** over five years (our division; the source does not itemise what the funding covers) | Hardware is cheap; the programme cost is dominated by installation and operation. At that programme rate, ResiRoute's 5-year TCO (≈ €389,200 = $422,800 at the ECB rate of 1.0865 USD/EUR on 7 Dec 2026, [ECB](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-usd.en.html)) buys about 28 sensor locations (422,800 ÷ 15,352 = 27.5), but ResiRoute gives model probabilities, not measurements. In Istanbul the fair comparison is **ResiRoute plus the existing İSKİ SCADA**, which already measures water levels at 62 underpasses (TECHNICAL_DESIGN Annex C.1): those levels can enter ResiRoute as a measured feed (§2.4) |
| Underpass sensor and camera system (Ankara, **planned**: the source says it "will be installed"; tender in January 2024) | Measurement and automatic signal closure planned at 15 underpasses (116 sensors, 116 cameras; alerts at 10, 20, 35 cm) | No cost published ([Sözcü, 8 Dec 2023](https://www.sozcu.com.tr/ankara-da-alt-gecitlerde-yeni-onlem-su-baskinini-onceden-algilayan-sistem-kurulacak-p6296)) | Point coverage with hardware at each site; ResiRoute covers every link and every vehicle class, but without direct measurement |
| Consumer navigation (Waze, Google Maps) | Closures for drivers | Free to users; Waze for Cities is free to authorities | No vehicle class and no emergency logic. ResiRoute *feeds* Waze rather than replacing it |
| Commercial flood-intelligence platforms (e.g. FloodMapp; TECHNICAL_DESIGN Annex C.1) | Flood mapping, evacuation zones and alerts | We did not obtain prices; none are cited here | Not compared on cost |

**Affordability summary (estimate):** running ResiRoute costs about **€55,200 a year all-in**
(3.06 M TRY including KDV; about €350 per 100,000 residents), after a pilot year of about
€126,200 and a go-live year of about €97,300 (§3.6). Staff is about three quarters of it; hosting on
a domestic cloud is about a sixth; hazard data are free except MGM's, which is sold (§3.2). No
hardware is installed, so there is nothing in the field to maintain or replace. §7.2 gives
cheaper configurations for cities with fewer resources, and §10 sets the cost against the
benefit over the free B1 rule.

## 9. Sustainability

* **Environmental:** no field hardware to manufacture, install or replace; a small server footprint
  (three small instances per site, §3.4). §9.1 estimates its energy use and emissions.
* **Institutional:** open source (MIT) and open standards (CAP, CIFS, GeoJSON), so the city is not
  locked in. It fits next to existing systems and does not replace them (TECHNICAL_DESIGN Annex C.1).
* **Financial:** the steady-state cost (about €55,200 a year, §3.6) is about 0.0005 % of İBB's 2027
  budget (§2.5). §2.5 names the payer and the procurement route for the pilot year; §9.2 lists
  the options after it.

### 9.1 Energy and CO₂ of the server set (estimate)

The server set of §3.4 has 8 + 4 + 2 = **14 vCPU** and 16 + 8 + 4 = **28 GB** of memory, running
all year, plus 200 h a year of a 16 vCPU / 32 GB burst server. Hetzner does not publish per-server
power, so we use the coefficients of the open Cloud Carbon Footprint methodology
([cloudcarbonfootprint.org](https://www.cloudcarbonfootprint.org/docs/methodology/), accessed
2026-12-08): average 0.74 W per vCPU idle and 3.5 W at full load (its AWS averages), 50 %
utilisation when the real value is unknown, 0.392 W per GB of memory, and a data-centre PUE of
1.135. The emission factor is Türkiye's 2022 consumption-point factor for distribution-connected
users, **0.474 t CO₂ per MWh** (Ministry of Energy and Natural Resources,
[2022 emission-factor form](https://enerji.gov.tr//Media/Dizin/EVCED/tr/ÇevreVeİklim/İklimDeğişikliği/EmisyonFaktorleri/2022_Uretim_Tuketim_EF.pdf)),
because the servers must be in Türkiye (§3.4), on İBB infrastructure or a domestic provider.

```
Power per vCPU at 50 %      = 0.74 + 0.5 × (3.5 − 0.74)          = 2.12 W
Servers, IT power           = 14 × 2.12 + 28 × 0.392             = 29.7 + 11.0 = 40.7 W
Servers, energy per year    = 40.7 W × 8,760 h                   ≈ 356 kWh
Burst server                = (16 × 2.12 + 32 × 0.392) W × 200 h ≈ 9 kWh
Total with PUE 1.135        = (356 + 9) × 1.135                  ≈ 415 kWh per year
CO₂                         = 0.415 MWh × 0.474 t/MWh            ≈ 0.20 t CO₂ per year
Upper bound (full load all year, PUE 2.0)                         ≈ 1,080 kWh ≈ 0.51 t CO₂
From go-live, with the standby site (6 servers)                   ≈ 819 kWh ≈ 0.39 t CO₂
                     upper bound                                 ≈ 2,130 kWh ≈ 1.01 t CO₂
```

**Assumptions:** the coefficients are cloud averages, not measurements of these servers; the PUE of
an İBB or domestic server room is unknown, hence the upper bound with PUE 2.0; the operators' own
workstations, the network, the decision-book paper and the **embodied emissions** of the hardware
(which the Cloud Carbon Footprint method adds, and which we did not estimate) are not counted. Even
the upper bound with a standby site is about one tonne of CO₂ a year.

### 9.2 Funding after the pilot year (options, none applied for)

| Option | Fit | Status |
|---|---|---|
| İBB budget line (AKOM or Bilgi İşlem), service contract under Law 4734 Art. 21(f) (§2.5) | Steady-state cost (§3.6) | Depends on the decision at the gate (§2.2) |
| AFAD-approved disaster investment share of the metropolitan budget (Law 5902 Add. Art. 1(5), §2.1) | Go-live block | Eligibility of a software project not checked |
| Horizon Europe | Türkiye is listed among the countries associated to Horizon Europe ([EU list of participating countries, V4.2, 07.10.2026](https://ec.europa.eu/info/funding-tenders/opportunities/docs/2021-2027/common/guidance/list-3rd-country-participation_horizon-euratom_en.pdf)); a pilot extension or multi-city transfer would need a consortium and a matching call | Not applied for; no call identified yet |
| EU territorial cooperation programmes (Interreg / IPA) | Multi-city transfer with neighbouring countries | Eligibility not checked |
| Development-bank resilience lending (e.g. World Bank) | As a component of a larger urban resilience programme | Not explored |
| Research grants with a university partner (e.g. TÜBİTAK 1001, led by the university) | The university's own validation research, on a question distinct from the funded work; no cost claimed twice (§2.5) | Depends on the planned outreach (§2.4) |

## 10. Economic cost-benefit analysis and break-even

This is an **economic (societal) cost-benefit analysis**: the benefits counted below would accrue
to the health directorate's and İBB's emergency fleets, to vehicle owners and to insurers, while
İBB pays the cost. §10.5 lists what İBB itself would
save. **No benefit has been measured.** Each benefit rests on a labelled **assumption** about what
an approved output changes. ResiRoute only recommends; a benefit arises only when the competent
approver (§2.1) approves a recommendation and the executing agency acts on it (TECHNICAL_DESIGN
§3). During the pilot year (shadow mode, §2.2) nothing leaves the system, so **the pilot year
brings no benefit by design**.

**The counterfactual is not "nothing".** Today İBB, AKOM and the police already close notorious
underpasses, İSKİ's SCADA already alarms at 62 of them (TECHNICAL_DESIGN Annex C.1), and the
preregistered test showed that the free rule B1 ("watch the underpasses where it rained most")
found at least as many flooded places as the model (§1). The benefit that can be credited to
ResiRoute is therefore only what it adds **over B1 plus current practice**, and its cost is only
what it costs **over the B1 option**.

### 10.1 Scale of the problem (reported, cited)

* **One day of the October 2026 event.** On 14 October 2026, 06:00–20:00 Turkey time, AFAD and 112
  received 2,518 calls (`src/resiroute/data/istanbul/SOURCES.md`, row 6, AA quoting İstanbul
  Valiliği). For the same period the Valilik's incident register lists 1,277 water inundations,
  47 people trapped ("mahsur kalma") and 76 vehicle-related reports
  ([Euronews, 14 Oct 2026](https://tr.euronews.com/2026/10/14/istanbulda-yagisin-bilancosu-aciklandi-1277-su-baskini-15-heyelan)).
  Two people died during the event (SOURCES.md, rows 11 and 14); as the missing were found, the
  governor's office counted six deaths in Istanbul by 19 October
  ([Gazete Oksijen, 19 Oct 2026](https://gazeteoksijen.com/turkiye/istanbuldaki-sel-felaketinde-olenlerin-sayisi-6ya-yukseldi-293094); ERRATA E14). The sources do not say how many
  of these cases involved vehicles driven into flooded underpasses or roads, and we claim none.
* **Vehicle damage.** For the October 2026 floods in Istanbul, Kocaeli, Antalya, Yalova, Bursa and
  Sakarya, insurers set aside 345,751,026 TRY in outstanding-claim reserves for 741 motor
  insurance (kasko) files; Istanbul alone accounts for 311,801,281 TRY. No payments had been made
  yet ([Gazete Oksijen, quoting AA, 19 Oct 2026](https://gazeteoksijen.com/ekonomi/istanbul-ve-5-ildeki-sel-ve-su-baskinlarinin-sigorta-maliyeti-2-milyar-liraya-yaklasti-293150)).

### 10.2 What ResiRoute adds over B1, and the unit value

The benefit must come from a layer that can produce it. B1 checks underpasses first, and in Istanbul its 874
underpasses would fill the whole printed watch list (120 rows) and the tested top 1 % (519 links, all
underpasses); sags and steep streamside (torrent) links come only after every underpass, and
streets last. In practice it says nothing about streets, sags or torrent links, and it closes a
road for everyone or for no one.

| Layer | Does B1 plus current practice already deliver it? | Credited here |
|---|---|---|
| Ranking of underpasses by flood probability | **Yes**, at least as well on the one measured event (model 1 of 6 points, B1 2 of 6) | **Nothing** |
| Vehicle-class closures on links **beyond B1's underpass list** (streets, sags, torrent links) for **emergency vehicles** | No | **(a)** 4x2 ambulances and other emergency vehicles kept out of water there: the unit V1 below |
| The same closures for **civilian cars** | No | Credited **only if P3 passes** (§2.3): it rests on the same hydrology that did not beat B1 on the measured event |
| Vehicle-class closures on links B1 also lists | B1 already closes them, for everyone. A class closure is *more* permissive: it lets 4x4 ambulances and fire engines through | No vehicle is kept out of water. The gain is emergency access: physical KPI, not monetised |
| Coverage-based ambulance and fire moves | No | **(b)** Avoided ambulance delay: physical KPI (response minutes), not monetised |
| Approval queue, audit chain, CAP/CIFS dissemination | Partly (closures are already decided and announced) | Not monetised |

| ID | Benefit unit | Value | Arithmetic and source | Label |
|---|---|---|---|---|
| V1 | One vehicle kept out of flood water on a link **B1 does not list**: an emergency vehicle from go-live, a civilian car only after P3 passes | 466,601 TRY ≈ **€8,417** | 345,751,026 TRY ÷ 741 files (§10.1), at 55.4345 TRY/EUR | **Assumption:** the average kasko reserve per file equals the damage avoided. For an ambulance this is low: it leaves out the medical equipment, the days out of service and the patient on board. We keep the round-1 unit so that the break-even stays comparable. A median or a settled-claim figure would be better; we will ask the insurers' association (TSB) and the insurance information centre (SBM) for one |
| — | Lives, injuries, rescuers' risk, ambulance access | not monetised | Ambulance access is measured as people-weighted coverage (TECHNICAL_DESIGN Annex A.3). On the synthetic demonstration storm (v1.3 engine), 8-minute ambulance coverage falls from 83.0 % to 33.1 %, and two moves made during the storm bring it back to 50.5 %. On the same storm, synthetic test B scores a plan made from the day-ahead forecast at 50.6 %, a plan made during the storm at 50.5 %, a plan that ignores the flood at 38.9 % and random moves at 35.6 %: planning with the flood picture matters, and a day-ahead plan does as well as one made during the storm, while it is carried out before the roads close. The synthetic forecast shares the event's spatial pattern. **On the real night the ECMWF day-ahead forecast saw only a 2-year storm.** Test B on Istanbul (frozen run) gave 96.6 % → 98.3 %, but it is model against model, not a measurement (synthetic teams at OSM hospitals; TECHNICAL_DESIGN Annex D.2); the post-hoc v1.3 rerun (not preregistered) proposes no move (92.4 % → 92.4 %) | Not counted below |
| — | Emergency response time | physical KPI, not monetised | Minutes of 112 response time on event nights, from the 112 dispatch logs (§2.2, phase 4) | Pilot measurement |

**Why we no longer count "person-hours of delay saved".** A closure *adds* delay for most drivers
through detours; it saves time only for the vehicles that would otherwise be trapped and for
emergency vehicles routed better. Netting the two needs traffic counts and detour lengths that we do
not have, so the delay metric is dropped; response time is tracked as a physical KPI instead.

**Why V1 is probably low.** It leaves out uninsured vehicles, towing, rescue-crew time and the loss
of the vehicle's use. **Why it may be high.** Reserves are early estimates; some kasko files concern
parked vehicles, which no closure could save (the source does not say how many); the average is
pulled up by expensive cars. The low case in §10.4 halves V1.

### 10.3 Break-even over B1

**The B1 option:** an engineer keeps the underpass list ranked by observed rain, prints it, and
alerts crews by SMS; there is no vehicle-class book. We price it with the staff time and printing
of Tier 0 (§7.2), which if anything overstates what B1 costs (the €0 check below covers the other
extreme). Set-up 3 PM, then 1.5 PM a year, printing and one SMS package, with the same loaded rate,
contingency and KDV as §3: **€12,647 in year 1, then
€6,918 a year, €40,318 over five years**.

**Assumption:** benefits start in year 2, after the gate (§2.2), and the incremental 5-year cost must
be recovered in years 2–5. No discounting, as in §3.6.

```
Incremental 5-year cost                 = 389,171 − 40,318        = €348,853
Cost to recover per year (years 2–5)    = 348,853 / 4             = €87,213
Vehicles kept out of water per year     = 87,213 / 8,417.15       = 10.4
Steady state, incremental per year      = 55,209 − 6,918          = €48,291
Vehicles per year, steady state         = 48,291 / 8,417.15       = 5.7
```

> **Over the free B1 rule, ResiRoute pays for itself within five years only if, in each of years
> 2–5, its approved vehicle-class closures keep about 10 vehicles a year out of flood water on
> links beyond B1's underpass list (estimate; range about 9–28, §10.4). Emergency vehicles count from
> go-live; civilian cars count only once P3 has passed. Once the pilot and go-live are paid for,
> about 6 such vehicles a year cover the running cost.**

**This is a demanding condition.** We found no count of ambulances or fire vehicles that stalled
in flood water in Istanbul, so we cannot say whether 10 emergency vehicles a year is plausible.
For scale only, not as a claim: on one day of the October 2026 event the Valilik recorded 47
people trapped and 76 vehicle-related reports (§10.1); we do not know how many were on links B1
does not watch. If emergency vehicles alone cannot reach the break-even and P3 fails, **the
monetised case does not hold**, and the case for ResiRoute over B1 rests on emergency access
(coverage and response minutes), which we do not price. The shadow pilot measures both: 112 AVL
logs and crew reports for vehicles in water, and response minutes (§2.2, phase 4). If neither
shows a gain, the B1 option at about €6,900 a year is the rational choice, and the go/no-go matrix
says so.

**Two checks on the comparator.** (1) We price the B1 option like Tier 0 (§7.2). If current practice
is taken as free (B1 option €0), the break-even rises to 389,171 / 4 / 8,417.15 = **11.6** vehicles
a year, and 55,209 / 8,417.15 = **6.6** in the steady state. (2) If P3 needs the second rain season
(€12,714 with KDV, §2.3), the 5-year cost rises to €401,885 and the break-even to **10.7**.

### 10.4 Sensitivity

| Case | Staff cost (§3.3) | V1 | Incremental cost per year, years 2–5 | Vehicles per year | Steady state, vehicles per year |
|---|---|---|---:|---:|---:|
| Low (pessimistic) | 4.5 × | halved (€4,208.58) | (524,338 − 58,385) / 4 = €116,488 | 27.7 | 14.7 |
| Central | 3.0 × / 3.5 × | €8,417.15 | €87,213 | 10.4 | 5.7 |
| High (optimistic) | 2.5 × | €8,417.15 | (331,624 − 34,296) / 4 = €74,332 | 8.8 | 5.0 |

The B1 option is recomputed at the same staff rate in each case.

**What the measured validation changes.** No part of the benefit is credited to the hydrological
ranking of underpasses, because on the October 2026 event the preregistered comparison with B1 was
not supported (§5, first risk). Civilian cars on links B1 does not list are credited only after P3
passes, for the same reason. The vehicle-class and coverage layers are shown on synthetic data
only. The shadow pilot is where they can first be checked: for each scored event, each approver's
real decisions are recorded next to ResiRoute's recommendations and next to what B1 would have
proposed.

### 10.5 What İBB itself would save (fiscal view)

The direct savings to İBB's budget are fewer water-rescue call-outs by İBB İtfaiye, fewer tows of
stranded vehicles, fewer pumping operations at underpasses where cars stalled, and less damage to
İBB's own fleet, including İETT buses. We found **no published unit cost** for an İtfaiye water
rescue or pumping operation, so these savings are not priced here. In the pilot we will ask İBB
İtfaiye and İSKİ for their cost per operation and count operations per event; the fiscal break-even
is then the incremental steady-state cost (€48,291 a year) divided by that unit cost.

## 11. Contribution to the SDGs and the Sendai Framework

Challenge 4 is framed as "Engineering responses to advance SDG 11". The table names one concrete
mechanism for each target. Target texts are quoted from the UN SDG pages (accessed 2026-12-08);
"…" marks omitted text.

| Target (UN wording) | Mechanism in ResiRoute |
|---|---|
| **11.2** "provide access to safe, affordable, accessible and sustainable transport systems for all, improving road safety … with special attention to the needs of those in vulnerable situations" ([SDG 11](https://sdgs.un.org/goals/goal11)) | Passability per vehicle class, so a road whose water is likely to exceed a vehicle's limit is shown as closed or likely closed for that vehicle, and no road is ever labelled "safe" (TECHNICAL_DESIGN Annex A.2); bus-line status; draft public alerts (CAP) in Turkish, English, Arabic and Persian, and a Turkish GSM-7 SMS for basic phones |
| **11.5** "significantly reduce the number of deaths and the number of people affected … caused by disasters … with a focus on protecting the poor and people in vulnerable situations" (same page) | Approved closures are designed to keep vehicles out of flooded underpasses (benefit not yet measured, §10); coverage counts people, weighted by expected ambulance use (care-home residents about 6.4 and people aged 65–84 about 2.3 times an adult of working age, Tokuda et al. 2010; dialysis 3 and maternity 2 are assumptions; `network/model.py` `PERSON_WEIGHTS`) |
| **11.b** "… adopting and implementing integrated policies and plans towards … resilience to disasters, and develop and implement, in line with the Sendai Framework … holistic disaster risk management at all levels" (same page) | Fits into AKOM's existing workflow through open standards (CAP 1.2, Waze CIFS, GeoJSON); the 12-month pilot ends in a written İBB decision (§2.2) |
| **13.1** "Strengthen resilience and adaptive capacity to climate-related hazards and natural disasters in all countries" ([SDG 13](https://sdgs.un.org/goals/goal13)) | A scenario library from the 2-year to the 500-year storm (96 scenarios per rainfall pattern), recalibrated after each event (§4); transfer to other cities with 4–7 person-months of set-up, and a Tier 0 for cities with few resources (§7) |
| **9.1** "Develop quality, reliable, sustainable and resilient infrastructure … with a focus on affordable and equitable access for all" ([SDG 9](https://sdgs.un.org/goals/goal9)) | Shows which links and pumped underpasses fail under which scenario, and measures the inequality of access loss across districts with a Gini coefficient (`access/equity.py`) |
| **3.6** "By 2020, halve the number of global deaths and injuries from road traffic accidents" (the target date has passed; the aim stands); **3.8** "Achieve universal health coverage, including … access to quality essential health-care services" ([SDG 3](https://sdgs.un.org/goals/goal3)) | Closures for drivers address road deaths in floodwater; the 8-minute ambulance coverage of critical facilities, and the team moves that restore it, address access to essential care during the event |

**Sendai Framework 2015–2030.** The four Priorities for Action and two of the seven global targets
are taken from the UNISDR chart of the Framework
([archived copy](https://webarchive.unesco.org/web/20151106022702/http://www.unisdr.org/files/44983_sendaiframeworksimplifiedchart.pdf)).

| Sendai element | Mechanism in ResiRoute |
|---|---|
| Priority 1, "Understanding disaster risk" | Per-link, per-class probabilities with labelled provenance; a preregistered, falsifiable test against no-model baselines, whose negative result is published (TECHNICAL_DESIGN §4.2, Annex D.2) |
| Priority 2, "Strengthening disaster risk governance to manage disaster risk" | A named official approves every output, the competent authority alone sends public warnings, and every decision is in a SHA-256 audit chain (TECHNICAL_DESIGN §3) |
| Priority 3, "Investing in disaster risk reduction for resilience" | No licence cost for software or open hazard data (MIT, open standards), so the investment goes into calibration data and staff (§3) |
| Priority 4, "Enhancing disaster preparedness for effective response, and to 'Build Back Better' in recovery, rehabilitation and reconstruction" | Pre-computed decision book for outages; team moves planned from the forecast before the peak; post-event recalibration (§4) |
| Target (d), "Substantially reduce disaster damage to critical infrastructure and disruption of basic services, among them health and educational facilities … by 2030" | Coverage loss of dialysis centres, maternity units, care homes and schools is the objective the relocation search restores |
| Target (g), "Substantially increase the availability of and access to multi-hazard early warning systems and disaster risk information and assessments to people by 2030" | CAP 1.2 output in four languages for the alert authority; one engine for several hazards through plug-ins |

## 12. What we ask

No Istanbul partner has been contacted yet; the verbal support we have from Rize and Hatay is listed
in §2.4. We ask for three things, in this order:

1. **AKOM:** a 30-minute walkthrough of the online demo with a duty-shift lead, and an answer to
   one question: would AKOM file this problem on GovTech İstanbul by 30 April 2027 (§2.5)?
2. **İSKİ and İBB Ulaşım:** the underpass inventory and read-only SCADA levels under a protocol, so
   that the flood ranking can be calibrated and tested against B1 on more than six points (§2.3).
3. **İl Sağlık (SKKM):** the fleet mix and wading guidance, so that each ambulance gets its real
   limit instead of the conservative 0.20 m (§2.4).

If the pilot cannot show a gain over the free rule, the go/no-go matrix says so, and İstanbul keeps
the printed book and the B1 list at about €6,900 a year (§2.3, §10.3).
