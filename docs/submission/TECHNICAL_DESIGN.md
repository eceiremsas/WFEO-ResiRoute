# ResiRoute: Technical Design

| Field | Entry |
|---|---|
| Team name | ResiRoute |
| Challenge | Challenge 4: Resilient Urban and Territorial Transport Systems |
| Team members and roles | [TO BE FILLED BY THE TEAM] |
| Team leader | [TO BE FILLED] |
| Team disciplines, universities and countries | [TO BE FILLED BY THE TEAM: true facts only] |
| Repository | <https://github.com/eceiremsas/WFEO-ResiRoute> |
| Live demo (no installation, English interface) | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> |

**WFEO Hackathon 2027 on Sustainable Transport Engineering, Challenge 4: Resilient Urban and
Territorial Transport Systems.** Written submission, part 1 of 2 (part 2:
[FEASIBILITY.md](FEASIBILITY.md)). Software version 1.2.0 (`pyproject.toml`). The frozen
measured run stays reproducible at tag v1.2.0.

![The same 0.34 m of water closes the road to a 2x4 ambulance but not to a large SUV](../assets/banner.svg)

*ResiRoute: the right road for the right vehicle.*

## Executive summary

**The night.** On 14 October 2026 Istanbul had its heaviest rain in 41 years (Gazete Oksijen).
In Beykoz the gauge measured more than four times the average October total (İBB AKOM).
Underpasses filled, cars were swept away on the Şile road, and two people died, both on foot: a
14-year-old boy electrocuted in a flooded park in Balat, and a 34-year-old man who slipped in flood
water on Dereboyu Caddesi in Ayazağa. A woman driver in the Turgut Özal underpass was rescued with
the help of an excavator. Between 06:00 and 20:00 that day AFAD and 112 received 2,518 calls, and the
governor's register lists 1,277 floodings and 47 people trapped. Insurers reserved about
1.7 billion TRY (about €31 M) for Istanbul fire and motor claims, not yet paid (§1).

**The problem.** During such a night an ambulance dispatcher has one question: *which roads can
my vehicle still use?* No map answers it, because water closes roads **by vehicle**: 20 cm of
still water stops a standard panel-van ambulance, while a large SUV stays stable in 50 cm (§2).

**The solution.** ResiRoute is free, open-source software for a city's disaster coordination
centre. Before and during a flash flood it shows, for each road and each type of vehicle
(standard ambulance, 4x4 ambulance, fire engine, bus, car, pedestrian), how likely the road is to
be impassable. From that it works out which dialysis centres, care homes, maternity units and
schools an ambulance can no longer reach within 8 minutes, and it proposes a few ambulance moves
(at most three per service) and road closures that restore access. A named duty officer approves
or rejects each proposal. Only approved decisions go out: to crews by SMS, to drivers through
Waze, and to the alert authority as a public warning in the international alert format (CAP). A
printed decision book keeps it usable in a power cut. It runs on a laptop with free data (§3).

**What we can prove, and what we learned.** On demonstration data the whole chain works: in the
demo scenario 14 roads are open to an SUV but closed or likely closed to the ambulance, and three
approved ambulance moves bring 8-minute coverage of the weighted facilities from 76.2 % back to
100 % (synthetic data). <!-- SYNC: model numbers --> Then we tested the flood model on the real
October night, with the test fixed and published before we looked at the outcome. Over the six
reported flood points our model found one among the 519 roads it flagged first; the engineer's
rule, *check the underpasses where it rained most*, found two. On this event our flood ranking was
not better than the rule of thumb, and we say so. The reason is known: without the city's
underpass inventory every underpass looks the same to the model. The rest of ResiRoute does not
depend on which ranking is used (§4). <!-- SYNC: model numbers -->

**Who benefits.** The people who cannot drive themselves out of the water: dialysis patients,
care-home residents, people with disabilities in group homes, women in labour, older people, and
the pedestrians who were the two people who died that night (§5).

**Cost.** About €55,200 a year to run, all-in (3.06 M TRY including 20 % KDV, overhead,
contingency, domestic hosting, a paid on-call rota and security testing), after a pilot year of
about €126,200 and a go-live year of about €97,300; 5-year total cost of ownership about €389,200
(range €332k–524k), about three quarters of it staff time (estimate, FEASIBILITY §3). Against the
free B1 rule, the system pays for itself within five years only if its vehicle-class closures
keep about 10 vehicles a year out of flood water that B1 would not have stopped (range 9–28);
every unit value is an assumption (FEASIBILITY §10). A printed-book configuration for cities with
few resources costs about €6,900 a year in Istanbul and €1,400 in Accra (FEASIBILITY §7.2).

**What we ask.** A 12-month shadow pilot with Istanbul's disaster coordination centre (AKOM) that
publishes nothing and uses only data the city already holds (§9).

> **Glossary.**
> **Road segment (link):** a piece of road between two junctions; Istanbul's modelled network has
> 51,865 of them.
> **P(blocked):** the estimated chance that a road segment is impassable for one vehicle type.
> **Likely closed:** the label for a road with a medium chance of being blocked, *or* with missing
> or out-of-date data. ResiRoute never calls a road "safe".
> **Coverage:** the share of weighted facilities and residents that an ambulance can reach within
> 8 minutes (fire: 10 minutes).
> **A random guess (B0):** the result you would expect from flagging roads at random.
> **The engineer's rule (B1):** no model at all; check the underpasses where the most rain fell.
> **The roads flagged first (top 1 %):** the 519 road segments the model ranks highest.
> **Preregistered:** the test, its data and its pass mark were fixed and published before the
> result was known.
> **Measured / simulated / synthetic / assumed:** every number carries one of these labels.
> Measured comes from an instrument or an official count; simulated from a model; synthetic
> values are invented for the demonstration; assumed values are our estimates.
> **Shadow pilot:** the city runs ResiRoute next to its normal work, but nothing it produces is
> sent to anyone.
> **CAP:** the international standard format for public alerts (OASIS CAP 1.2).
> **Tamper-evident decision log:** each entry carries a fingerprint of the one before it, so a
> later edit is detectable.

---

## 1. The night of 14 October 2026

The challenge asks what happens to a city's transport system "when something goes wrong" and names
floods, including a flooded underpass, as an acute shock
([challenge page](https://worldengineeringday.net/hackathon/2027-challenge-4/), accessed
2026-12-08). Istanbul answered that question six weeks before this submission.

![Map of Istanbul: the 30 AKOM rain gauges sized by their 13–15 October totals, the six reported flood points (one of them, Dereboyu Caddesi, where a pedestrian died), and the box that the modelled network covers, drawn over the network's OpenStreetMap roads](figures/istanbul-flooded-points.png)

*Figure 1. Istanbul, 13–15 October 2026. Rain gauge totals (measured, AKOM via AA), the six
reported flood points used in the test (reported; three underpasses, three streets, one of them
the place where a pedestrian died), and the box the modelled road network covers (lon 28.50–29.45 E,
lat 40.80–41.32 N). The place in Balat where the boy died is not drawn: no coordinate for it is
recorded in the repository's sources.*
<!-- FIGURE: must show the 30 gauges from rain_stations.csv as circles scaled by total_mm (82.2 to
269.5 mm), IST01–IST07 labelled by type, a separate marker for Balat (Al Jazeera, Gazete Oksijen),
the network bounding box, and district outlines; source credits in the corner. -->

**What happened (all reported, sourced).**

* **The rain.** AKOM's 30 gauges recorded between 82.2 mm (Kadıköy) and 269.5 mm (Beykoz) from
  13 October 00:00 to 15 October 07:30 (measured; AA quoting AKOM, `rain_stations.csv`). In Beykoz
  that is more than four times the October average ([İBB AKOM, "Aylık toplam yağışın 4 katı bir
  günde düştü"](https://akom.ibb.istanbul/haberler/aylik-toplam-yagisin-4-kati-bir-gunde-dustu/)).
  The rain was very uneven, yet the warnings were the same for the whole city. A dispatcher could
  not tell which neighbourhoods had actually lost their ambulance access.
* **The roads.** "Water filled roads and underpasses, leaving vehicles stranded in several
  districts" ([Al Jazeera, 15 Oct 2026](https://www.aljazeera.com/news/2026/10/15/teenager-dies-as-heavy-rain-floods-istanbul)).
  At 00:30 the Şile road flooded and vehicles were swept away (İndigo Dergisi live blog, SOURCES.md
  row 8). Three vehicles were trapped in the Cebeci underpass in Sultangazi; in Bahçelievler a
  woman driver who struggled out of her car in the Turgut Özal underpass was rescued with the
  help of an excavator ([Gazete Oksijen, 15 Oct 2026](https://gazeteoksijen.com/turkiye/istanbulda-dun-neler-yasandi-41-yilin-en-siddetli-yagisinda-2-kisi-hayatini-kaybetti-292720)).
* **The people.** Two people died. A 14-year-old boy was electrocuted when he stepped into a
  puddle in Çukurbostan Park, Balat; a 34-year-old man slipped in flood water on Dereboyu Caddesi
  in Ayazağa, hit his head on the kerb and died in hospital (Gazete Oksijen, as above). Between
  06:00 and 20:00 on 14 October, AFAD and 112 received 2,518 calls (SOURCES.md row 6), and the
  governor's register for the same hours lists 1,277 floodings and 47 people trapped (FEASIBILITY
  §10.1, Euronews).
* **The services.** Floodwater "reached two hospitals and poured through the ceiling of the
  Haciosman metro station" (Al Jazeera); water entered Şişli Hamidiye Etfal Hospital in Sarıyer
  (Gazete Oksijen). About 8,000 personnel and 2,000 vehicles and construction machines were
  deployed (Al Jazeera).
* **The money.** Insurers reserved 1,389,248,957 TRY for fire claims and 311,801,281 TRY for motor
  (kasko) claims in Istanbul, about 1.70 billion TRY or €30.7 M at €1 = 55.4345 TRY. These are
  reserves, not payments: no kasko claim had been paid by 19 October
  ([Gazete Oksijen / AA, 19 Oct 2026](https://gazeteoksijen.com/ekonomi/istanbul-ve-5-ildeki-sel-ve-su-baskinlarinin-sigorta-maliyeti-2-milyar-liraya-yaklasti-293150)).

**This is not only an Istanbul story.** In Ankara on 13 June 2026, "an ambulance trying to cross
the water in the same area broke down" in a flooded underpass area
([CNN Türk](https://www.cnnturk.com/turkiye/galeri/ankarayi-sel-aldi-yol-coktu-alt-gecitler-gole-dondu-3430373)).
In Şanlıurfa in March 2023, two firefighters trapped in a flooded underpass were pulled out of
the water by passers-by
([GZT, 15 Mar 2023](https://www.gzt.com/gundem/sanliurfadaki-selde-alt-gecitte-mahsur-kalan-itfaiye-erleri-yuzerek-kurtuldu-2036781)).
More than half of flood drownings in the United States happen when a vehicle is driven into
hazardous flood water ([US National Weather Service, citing CDC](https://www.weather.gov/safety/flood-turn-around-dont-drown)).
We found no report of an ambulance trapped in an Istanbul underpass on 14–15 October, and we do
not claim one.

**Our question.** We focus on the decision where a wrong answer costs lives fastest: which roads
each emergency vehicle can still use during a flash flood, and who loses access to care as a
result. And then: which small, human-approved actions restore that access, and how do they reach
crews, drivers and citizens through channels they already use?

## 2. The idea: a road closes by vehicle class

**A road network does not close for everyone at once. It closes by vehicle class.** The same depth
of still water is passable for one vehicle and not for another:

![Depth ladder: a water line at 0.34 m against the bars of a 4x2 ambulance (0.20 m), a car (0.30 m), a large SUV (0.50 m), a 4x4 ambulance (0.61 m) and a fire / high-water vehicle (0.76 m)](figures/depth-ladder.png)

*Figure 2. The vehicle depth ladder. One water line, five answers. The 0.20, 0.30 and 0.50 m
limits are sourced; the 0.61 and 0.76 m limits are assumptions until 112 and İBB İtfaiye confirm
them.* <!-- SYNC: model numbers -->
<!-- FIGURE: redraw docs/assets/banner.svg as a ladder with all five classes, the source or the
word "assumption" printed under each limit, and the water line at 0.34 m. -->

| Vehicle class | Still-water limit | Source (as recorded in `core/vehicles.py`) |
|---|---|---|
| Ambulance, 2x4 panel van | 0.20 m, at most 10 km/h | Ford Transit owner's manual |
| Passenger car (< 1,250 kg) | 0.30 m | Australian Rainfall and Runoff (ARR), Project 10 |
| Large SUV (> 2,000 kg) | 0.50 m | ARR Project 10 |
| Ambulance, 4x4 | 0.61 m <!-- SYNC: model numbers --> | **Assumption** (no public document recorded; to be confirmed with 112 in pilot phase 1) |
| Fire / high-water vehicle | 0.76 m <!-- SYNC: model numbers --> | **Assumption** (no named standard recorded; to be confirmed with İBB İtfaiye in pilot phase 1) |

So a road can be open to a civilian SUV and closed to an ambulance. The consumer navigation and
disaster tools we reviewed do not document a distinction by vehicle class (Annex C). When an
emergency service plans with a one-threshold map, it either sends a panel-van ambulance into water
it cannot wade, or gives up roads that its 4x4 and fire vehicles could still use.

### 2.1 Why this decision, and how the rest of the challenge is covered

A flash flood after convective rain is the shock in which a wrong routing decision is immediately
dangerous and in which the demand for emergency services peaks while the road network fails. Every
ambulance, fire crew and bus uses the same roads, but each can wade a different depth. The challenge
also lists other shocks and modes; we chose one deliberately and built the rest as extensions of
the same engine.

| Challenge element | In ResiRoute today | Status |
|---|---|---|
| Bus | A bus class (link limit equal to a passenger car, marked as an assumption) and a line status: a bus line is *suspended* if any of its links is closed for buses and *disrupted* if one is likely closed (`engine/routing.py`). In Istanbul the lines would be İETT's | Implemented; synthetic lines only |
| Metro, ferry | Lines flagged as not flood-exposed are offered as alternatives. In October 2026 water entered Hacıosman station, so rail must be offered only when the operator (Metro İstanbul) confirms it is running; ResiRoute does not compute station flooding <!-- SYNC: public text --> | Flag only; no station-flooding model |
| Active travel | A pedestrian class (0.50 m still water, `d·v` ≤ 0.22 m²/s, conservative child value after Cox et al. 2010). Both people who died in Istanbul on 14–15 October were on foot. The class marks streets where walking is likely unsafe; electrical hazards are not modelled | Implemented; thresholds are assumptions |
| Power outage | Pump failure is a scenario axis, so a power cut at pumped underpasses is already in the library. The printed decision book and SMS keep decisions available without power or internet | Implemented; grid state is not an input |
| Surge in demand | A district's call surge multiplies its demand weights in the coverage metric (`access/coverage.py`) | Implemented |
| Other hazards | Wildfire, landslide, earthquake and field-report plug-ins behind one interface (Annex A.6) | Synthetic inputs only |
| Heat wave | No heat plug-in | Not covered |
| Demand management (credits wallet) | Separate package that never touches safety routing (Annex A.7) | Future work; outside the pilot |

### 2.2 The 4R resilience framework and SDG 11

ResiRoute is software, so it adds no physical robustness. What it contributes:

| Property | What ResiRoute contributes | Limit |
|---|---|---|
| Robustness | Shows which roads and pumped underpasses fail under which of 216 scenarios, including pump failure, so investments can be targeted | Indirect: it builds nothing; its value depends on the underpass inventory (§4) |
| Redundancy | One routing map per vehicle class finds the routes each vehicle can still use; corridors reserve roads for emergency vehicles | Shown on synthetic data only |
| Resourcefulness | A few team moves restore coverage of dialysis centres, care homes, maternity units and schools; the printed book and SMS keep decisions usable without power | Teams synthetic; benefit not yet measured |
| Rapidity | Scenarios are computed before the event; during it only selection, passability and relocation run, in about a second on the demo network | City-scale speed not yet measured (pilot criterion P2) |

**SDG 11.** Vehicle-class passability, vulnerability-weighted access and approval through existing
institutions serve targets 11.2, 11.5 and 11.b (FEASIBILITY §11).

## 3. What the operator sees and does

![Decision chain: rain and road data, flood scenario, chance of blockage per road and vehicle, who loses 8-minute access, proposed moves and closures, a named officer approves or rejects, approved outputs to crews, drivers and the alert authority, every step in the decision log](figures/decision-chain.png)

*Figure 3. The decision chain. The machine proposes; a named person decides; only approved
decisions leave the system.*
<!-- FIGURE: a left-to-right chain of seven boxes with icons (rain, map, ladder, facility, arrows,
person with a pen, phone / car / megaphone), the approval box in a different colour, and a thin
line underneath labelled "tamper-evident decision log". No module names. -->

A duty officer at the city's disaster coordination centre (AKOM in Istanbul) opens the dashboard
at the start of a rain warning. Four steps follow.

1. **See the roads, vehicle by vehicle.** A selector switches the map between vehicle types. A
   road is *closed*, *likely closed* or *no known obstruction*; clicking it opens the depth ladder
   for that road.
2. **See who has lost access.** Coverage before and during the event, with the facilities that an
   ambulance can no longer reach within 8 minutes.
3. **Decide.** The approval queue lists ranked proposals in plain words, for example a move
   of a 4x4 ambulance from Ümraniye to Çekmeköy (synthetic demo), with the nearest facility named. The officer types a name and
   approves or rejects each one.
4. **Send.** Approved decisions become a team SMS, a Waze closure feed and a draft public alert
   for the competent authority, and they are written to the decision log.

![Dashboard, 4x2 ambulance view: roads coloured by status, the depth ladder of one flooded sag, coverage figures](figures/dashboard-ambulance.png)

*Figure 4. Dashboard, ambulance view (synthetic demonstration data, labelled on screen).*
<!-- FIGURE: screenshot of https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en&vehicle=ambulance_2x4&link=L0605v
at 1920x1080, English interface, "synthetic demo" label visible; docs/assets/dashboard.png is the
current version. -->

![Dashboard, approval queue: proposals with vehicle class, districts and nearest facility, the operator name field, approve and reject buttons, and the outputs panel after approval](figures/dashboard-approval.png)

*Figure 5. Approval queue and outputs (synthetic demonstration data).*
<!-- FIGURE: screenshot of the Decision tab with the approval queue, after approving the public
alert and one safety closure as "Duty officer (demo)", with the Outputs panel open. -->

**Who receives what.**

| User | Decision they make | What ResiRoute gives them | Channel |
|---|---|---|---|
| Duty officer at AKOM or AFAD İstanbul | Approve or reject closures, corridors, team moves, public alerts | Ranked proposals with the chance of blockage, the reason and the coverage effect | Dashboard and API |
| 112 ambulance and fire dispatch | Where to stage teams; which route to send | Routes on each vehicle type's own map; team relocation plan | Map layers, route service |
| Field crews | Which road to take with *this* vehicle | A route for their own vehicle; a 160-character SMS fallback | SMS |
| Drivers | Avoid closed roads | Approved closures only | Waze for Cities closure feed, sent by the authority |
| Citizens | Delay a trip, stay out of underpasses and flood water | A draft public alert (CAP) for the alert authority; the authority decides and sends it <!-- SYNC: public text --> | The authority's own official channels |
| Institutions during power or network loss | Act without the system | A printed decision book, one page per pre-computed scenario | Paper |

**Five safety rules, enforced in code and tested.**

1. **Every published decision needs a named person.** The engine has no path that approves its
   own proposals. Every channel that publishes a decision refuses anything not approved; the
   service answers such a request with an error.
2. **Never "safe".** Under doubt, or when data are missing or stale, a road counts as closed or
   likely closed.
3. **Every output says what it is.** Measured, simulated, synthetic and assumed values are
   labelled on the dashboard, the map layers, the decision book and the alert. Demonstration
   alerts are marked as an exercise and name no real authority.
4. **ResiRoute does not broadcast.** It produces alert and closure files; the competent authority
   (AFAD or the governor's office) sends them through its own channels (FEASIBILITY §6).
5. **It fails conservatively.** Stale feeds turn roads to "likely closed"; the printed book covers
   power and network loss.

Every proposal, approval and rejection is written to a tamper-evident decision log, which is
checked on every read in the server and in the browser (Annex B).

## 4. Proof, and what we learned

### 4.1 What works today, on demonstration data

The prototype runs end to end: online with no installation, or on a laptop. On the **synthetic**
demonstration network (168 junctions, 296 road segments, four districts with real names but
invented roads, teams and rain), one scenario shows the whole idea:

* 14 road segments are open to a large SUV but closed or likely closed to a 2x4 ambulance.
  <!-- SYNC: model numbers -->
* 8-minute ambulance coverage of the weighted facilities falls from 86.6 % to 76.2 % during the
  event; three proposed ambulance moves bring it back to 100 %. <!-- SYNC: model numbers -->
* The chain from rain to proposals runs in about a second on a laptop.

![Before, during and after: synthetic demonstration map with facilities coloured by whether an ambulance reaches them in 8 minutes, and a bar chart of coverage 83.0 %, 33.1 %, 51.6 %](figures/coverage-before-after.png)

*Figure 6. Coverage before the event, during it, and after three approved ambulance moves
(synthetic demonstration data).* <!-- SYNC: model numbers -->
<!-- FIGURE: three small maps side by side (before / during / after) of the demo network with
dialysis centres, care homes, maternity units and schools coloured reached / not reached, the moved
ambulances drawn as arrows, and a bar under each map with the coverage value. Label "synthetic". -->

These figures show that the method works. They do not show that it works in Istanbul.

### 4.2 The test on the real night

Before we looked at the outcome, we fixed and published a test (frozen on 9 December 2026,
commit 94a59df): take the measured rain of 13–15 October, run ResiRoute on Istanbul's real road
network, and check whether the roads it flags first include the six places where flooding was
reported (three underpasses and three streets, one of them the pedestrian death on Dereboyu
Caddesi). We compared it with two references: a random guess, and the engineer's rule, *check the
underpasses where it rained most*.

<!-- SYNC: model numbers -->
**The result.** Among the 519 roads it flagged first, our model found one of the six places, near
the flooded İncirli underpass, where it ranked an underpass link 9th of 51,865 (the link that the
sources point to ranks 83rd). The engineer's rule found two places. A random guess would be
expected to find about one (1.3 on average). So on this event our flood model did not do better than a random
guess or the rule of thumb, and we publish that as it is (full statistics: Annex D).
<!-- /SYNC -->

**What we learned.** We expected this before scoring and wrote it down: OpenStreetMap gives no
underpass depth, drain or pump capacity, so every underpass carries the same default values and
the model ranks them mostly by rainfall, as the engineer's rule does. The value must come from
real underpass data, not more modelling. That inventory exists at İSKİ and is the first thing the
pilot asks for. The rest of ResiRoute (vehicle-specific closures, the coverage search, human
approval and the outage-proof outputs) works on top of either ranking. If the engineer's rule
keeps winning, ResiRoute will use it.

The test also taught us its own limits, which we report rather than hide (Annex D): the modelled
network is a box that leaves out Silivri and most of Çatalca and Şile; the 3-hour peak share of
the rain was a preregistered assumption whose written justification was wrong (erratum in
docs/ERRATA.md); and the day-ahead forecast saw a 2-year storm where the gauges recorded a record
one.

### 4.3 What we can show today, and what we cannot

| Label | What | Value | Where |
|---|---|---|---|
| Measured (reported) | Stakes on one night in Istanbul: deaths; people trapped; calls in 14 hours; insured losses reserved | 2; 47; 2,518; about €31 M (reserved, not paid) | §1 |
| Synthetic | Roads open to a large SUV but closed or likely closed to a 2x4 ambulance (demo scenario) | 14 <!-- SYNC: model numbers --> | §4.1 |
| Synthetic | 8-minute ambulance coverage before → during → after three moves (demo scenario) | 86.6 % → 76.2 % → 100 % <!-- SYNC: model numbers --> | §4.1, Annex D.1 |
| Measured (test result) | Flooded places among the 519 roads flagged first: model, engineer's rule, random guess (expected) | 1, 2 and 1.3 of 6; not better than either reference <!-- SYNC: model numbers --> | §4.2, Annex D.2 |
| Model consistency (not measured) | Istanbul plan from the day-ahead forecast, scored on the hindcast model; synthetic teams at OSM hospitals | coverage 96.6 % → 98.3 %; the forecast saw only a 2-year storm <!-- SYNC: model numbers --> | Annex D.2 |
| Assumed | Running cost a year, all-in; 5-year total cost of ownership (staff about three quarters) | ≈ €55,200; ≈ €389,200 (range €332k–524k) | FEASIBILITY §3 |
| Assumed | Break-even over the free B1 rule, from year 2: vehicles a year kept out of flood water that B1 would not have stopped | ≈ 10 (range 9–28) | FEASIBILITY §10 |

**How the pilot will measure impact (proposed acceptance criteria, FEASIBILITY §2.3).**

| ID | KPI | How it is measured in the shadow pilot |
|---|---|---|
| P1 | Share of inventoried underpasses with calibrated attributes (target: all) | İSKİ/İBB inventory list compared with the network attributes; every replaced default is logged |
| P2 | Event-time chain (selection → relocation) for the whole city (target: under 60 s) | Run time logged for every update on the pilot server; median and maximum per event |
| P3 | Flood ranking better than the engineer's rule on scored events (not met in October 2026) | Each significant rain event preregistered before scoring; ground truth from AKOM's own incident log instead of news reports |
| P4 | Unapproved outputs that leave the system (target: zero) | Security test by İBB IT; decision-log check at each shift change |
| P5 | Officers rate the proposals useful | Structured debrief after each event, recording the gender of duty officers and crews; approve/reject rates; AKOM's actual decisions next to ResiRoute's proposals |

## 5. Who benefits

The people a lost ambulance route harms first are those who cannot evacuate or drive themselves.
In the Ahr flood of July 2021, "twelve people with disabilities living in a group home drowned" in
Sinzig because "they did not manage to evacuate in time"
([Human Rights Watch, 21 Jul 2021](https://www.hrw.org/news/2021/07/21/german-flood-deaths-highlight-climate-change-risks-people-disabilities)).
In the Valencia flash flood of October 2024, about two-thirds of the 221 people who died were 61 or
older, and many were found in garages, streets and on roads
([Valencia regional data centre, via Valencia Plaza](https://valenciaplaza.com/valenciaplaza/casiunterciodelasvictimasmortalesdeladanafueronhalladasenviviendasyun16engarajes)).

### 5.1 Who the access metric protects, and why these weights

The access metric weights each facility by the vulnerability of the people who depend on it:

| Facility | Weight | Why |
|---|---:|---|
| Dialysis centre | 5 | A missed session is dangerous within days. After Hurricane Katrina, 44 % of 386 New Orleans haemodialysis patients missed at least one session, and those who missed three or more were about twice as likely to be hospitalised (adjusted odds ratio 2.16; [Anderson et al., Kidney Int 2009](https://pubmed.ncbi.nlm.nih.gov/19212421/)). After Hurricane Sandy, emergency visits among 13,264 dialysis patients rose to 4.1 %, against 2.6 % and 1.7 % in the comparison groups ([Kelman et al., Am J Kidney Dis 2015](https://pubmed.ncbi.nlm.nih.gov/25156306/)) |
| Care home, including group homes for people with disabilities | 4 | Residents cannot leave without help (Sinzig, above). In the data a disability group home is entered as a care home; a separate class is a pilot-phase-1 item |
| Maternity unit | 3 | A woman in labour cannot wait for the water to drain |
| School | 3 | Children, and the parents who drive to collect them |
| Hospital | 3 | Documented assumption (in the code, not in the original proposal) |
| Assembly area | 2 | Documented assumption |
| Residential cell | 1 + share aged 65+ | Older residents need more ambulance trips |

These weights are our proposal. Pilot phase 1 sets them with 112 and the provincial health
directorate, and a built-in sensitivity test shows how the plans change if each weight is halved
or raised by half (Annex A.4). In the Istanbul test, only OSM hospitals were available as
facilities (Annex D).

### 5.2 People the first version must not miss

* **People with disabilities.** Group homes enter as care homes (weight 4). The list would come
  from İBB and the Ministry of Family and Social Services registers in pilot phase 1. People who
  depend on home oxygen or electric ventilators are hit by the power-outage axis; finding them
  needs a register the health directorate holds, which the pilot will ask for. Accessible alerts
  (text for deaf people, screen-reader-friendly text) are the alert authority's channels; ResiRoute
  supplies short, plain text that those channels can carry.
* **Gender and care.** Maternity units are weighted 3. A dialysis patient or a care-home resident
  may depend on a family member to drive or accompany them; who those carers are, and whether
  alerts reach someone who does not hold the household's phone, are questions the pilot will
  answer with data rather than assumption. The pilot debrief (KPI P5) will record the gender of
  duty officers and 112 crews, and we will ask AKOM for incident data by sex, age and disability,
  as Human Rights Watch asks for after the Ahr flood.
* **Languages.** What exists today: the draft public alert (CAP) carries Turkish, English, Arabic
  and Persian texts; the crew SMS and the decision book are in Turkish. <!-- SYNC: public text -->
  The Arabic and Persian texts must be reviewed by native speakers and by the alert authority before
  any use. Istanbul has the largest population of Syrians under temporary protection, 405,016
  ([Diken, 10 Apr 2026, citing AA](https://www.diken.com.tr/?p=1710320)), which is why Arabic is
  in the first set. **Roadmap, not built:** Kurdish first, then other languages the city's
  services ask for; each is a template file, not code (FEASIBILITY §7). The SMS uses the basic
  phone alphabet so that one 160-character message works on any phone.
* **Pedestrians.** Both people who died were on foot. The pedestrian class marks streets where
  walking is likely unsafe (0.50 m still water, or water fast enough for `d·v` > 0.22 m²/s, a
  conservative value for children). Electrical hazards, which killed the boy in Balat, are not
  modelled.
* **Informal and temporary housing.** In the March 2023 floods in the earthquake zone, the dead
  included "13 people living in tents and container housing" ([Dawn/AFP](https://www.dawn.com/news/1742440)),
  and 1.6 million people were sheltering in informal sites
  ([ACAPS, citing OCHA](https://www.acaps.org/sites/acaps/files/slides/files/20230324_acaps_briefing_note_floods_in_turkiye.pdf)).
  Istanbul's basement flats are the urban equivalent. Today the residential weight uses only the
  share aged 65+. The pilot adds a deprivation index from TÜİK and İBB data and flags
  temporary-housing sites as facilities.
* **Migrants and refugees.** Arabic and Persian are in the alert set for them (see Languages).
  Where they live, and in what housing, we have not measured in Istanbul and do not claim; the
  deprivation index and the temporary-housing flags above are how the pilot would reach them.
* **Everyone during an outage.** The printed decision book and SMS need no control room or data
  connection.

**Accountability to the public.** The negative result of §4 was published unchanged. The city sees
the tool's failures before anyone relies on it.

### 5.3 Benefits in time

In the pilot year the benefit is learning: on every rainy night, AKOM's actual decisions are
recorded next to ResiRoute's proposals, so that the city can see, before anyone relies on it,
whether it would have kept an ambulance out of the water. Lives are the reason for this system,
and we do not put a price on them. Every closure that keeps a car out of an underpass also keeps a
rescue crew out of it. Benefits in money are in FEASIBILITY §10.

## 6. Transfer to other cities

| Need | What ResiRoute uses | Where it is thin, and the fallback |
|---|---|---|
| Road network | OpenStreetMap (worldwide, free), imported by the existing adapter (`network/osm.py`) | Underpass and bridge tags are sparse in many cities. The elevation model still finds sags, but tunnels must be added by a mapping sprint (for example with HOT or a local university OSM group, about 1 person-month). Missing tags mean **under-warning**: the road exists, so the "likely closed when data are missing" rule does not catch it |
| Rainfall | ECMWF open forecasts (global); EUMETSAT satellite rain inside the Meteosat disk | Outside the Meteosat disk a GPM IMERG reader is needed and not built yet (FEASIBILITY §7.1). Even without any satellite feed ResiRoute runs on the global ECMWF forecast and on local gauges or field reports, which the field-report plug-in already reads |
| Vehicles | Eight classes | Classes are data, not code (`core/vehicles.py`). A new city adds its own, such as a motorcycle ambulance or a minibus, with a depth limit from the manufacturer or the service |
| Facilities | Official lists | Where formal lists do not exist, temporary settlements and health posts can be added from OSM or HOT field mapping |
| Other hazards | One plug-in interface | Istanbul's earthquake risk is why the engine is hazard-agnostic: road blockage from collapse uses the same access and approval chain (synthetic today) |
| Effort | About 4–7 person-months of set-up per city (a GIS engineer and a hydrologist, €12,200–21,300 loaded at Turkish rates), plus the running cost of the chosen tier (FEASIBILITY §7, §7.2) | **Estimate, not yet tested on a second city.** At Turkish rates; scale with local salaries |

## 7. Cost

Costs, unit prices, maintenance and break-even are in FEASIBILITY §3, §4 and §10; the summary
figures are in the executive summary above. Every input data set has a free licence.

## 8. Limitations

* **The flood ranking has not beaten the rule of thumb** on the one real event tested (§4, Annex D).
  It cannot until İSKİ's underpass attributes replace the defaults.
* **Thresholds.** The 2x4 ambulance limit rests on one manufacturer's manual; the 4x4 ambulance
  and fire-vehicle limits are assumptions. Istanbul's ambulance fleet mix was not found.
  <!-- SYNC: model numbers -->
* **Parameters.** Rainfall-frequency curves, drainage capacities, pump inventory, fragility curves
  and the congestion factor are illustrative until calibrated.
* **Facilities stay open in the model.** In October 2026 floodwater entered at least one Istanbul
  hospital. Facility status is a pilot input from 112.
* **Satellites** cannot see water in dense streets or inside underpasses.
* **Demonstration data** (network, teams, rain replay) are synthetic, and every screen says so.
* **No partner** has agreed to a pilot yet.

## 9. What happens next, and what we ask

ResiRoute is ready for a 12-month shadow pilot that publishes nothing and asks Istanbul only for
data it already holds. Three things decide whether it saves lives: **İSKİ's underpass inventory**,
so that the flood ranking can beat a rule of thumb; **112's fleet mix**, so that every ambulance
gets its real wading depth; and **an AKOM shift lead** willing to try it during one rainy season.
The software is free, the data are free, and any city with OpenStreetMap and a disaster centre can
run it. We are asking for that first conversation.

## 10. Use of AI tools

The hackathon allows AI tools but says AI "must not mislead or misrepresent the potential or
feasibility of your solution" ([hackathon page](https://worldengineeringday.net/hackathon/)). An AI
coding assistant was used to write and review code, to draft and edit text including this
document, and to compile and check sources. In particular, the check of the six flooded points
against their archived sources and against OpenStreetMap was done by an AI assistant at the
technical lead's request (`verified_by` in `flooded_points.geojson`; SOURCES.md).
[TEAM: name] reviewed these six points by hand on [TEAM: date].
<!-- TEAM: confirm review of the six points -->
Result numbers come only from the report of the frozen run. The video contains no AI-generated
imagery, footage or voices: every screen recording comes from the working prototype.

---

# Annexes

The annexes hold the engineering detail behind the main text. Section map for readers of earlier
versions: old §3 and Appendix A → Annex B; old §4 → Annex A; old §5 → Annex B.2; old §6 and §6.1 →
Annex C; old §8 (including §8.2) → Annex D; old §9 → Annex E.

## Annex A. Models

Every equation and parameter is listed with its module in [METHODOLOGY.md](../METHODOLOGY.md).

### A.1 Flood: scenario library, SCS-CN runoff, ponding, Monte Carlo

**Why scenarios instead of a live rainfall-runoff model?** Free satellite rainfall (EUMETSAT H SAF
H60B/H90; the H SAF product pages returned errors when last checked, FEASIBILITY §3.2) can
underestimate short convective bursts, and no free satellite sees water inside an underpass
(DATA_AND_LIMITATIONS, "Known limits"). We therefore use rainfall to **select** a pre-computed
scenario, not to supply millimetres. Uncertainty is carried as probability.

* **Scenario axes** (`flood/scenarios.py`): 6 return periods (2–100 years) × 3 durations (30, 60,
  180 min) × 3 spatial patterns × drainage (pumps working / failed) × soil moisture (dry AMC I /
  wet AMC III) = **216 scenarios**. Design rainfall uses `i = a·T^b / (t + c)^d` with a 5-minute
  alternating-block hyetograph (`flood/rainfall.py`). **The IDF coefficients are illustrative and
  must be calibrated against MGM return-period values** before operational use.
* **Runoff** (`flood/hydrology.py`): SCS Curve Number, `S = 25400/CN − 254`,
  `Q = (P − 0.2S)² / (P + 0.8S)` for `P > 0.2S`, with AMC I/III conversions.
* **Ponding at underpasses and sags (fill-and-spill):** `V_in = Q·A_catchment − D_capacity·t`;
  depth `h` from the storage relation `V(h) = A·h + s·h²/2`.
* **Torrent streets** (steep, next to watercourses): Manning sheet flow, `n = 0.02`, `W = 7 m`,
  giving depth and velocity so that the flowing-water criteria `d·v` apply.
* **DEM correction:** a 30 m DEM cannot resolve an underpass (Copernicus GLO-30 absolute vertical
  error "< 4m (90% linear error)",
  [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)).
  Underpass geometry comes from OSM tags (`tunnel=*`, `layer<0`); bridges are burned in so that
  they do not act as false dams (`network/osm.py`).
* **Uncertainty** (`flood/montecarlo.py`): per link and draw, `CN × U(0.92, 1.08)`, drainage
  `× U(0.5, 1.2)` (0 for pumped links under pump failure), storage area `× U(0.8, 1.2)`; N = 400.
  `P_exceed = (1/N) Σ 1[state_k exceeds the vehicle envelope]`.
* **Live selection** (`flood/selection.py`): preparedness, watch, apply and recovery modes. The
  nearest scenario minimises the RMSE of district depths. If the observation is flagged uncertain,
  if the relative error exceeds 15 %, or if any district is under-predicted by more than 15 %, the
  next higher return period is used.

<!-- SYNC: model numbers (A.1–A.5 describe v1.2.0; update if the model changes) -->

### A.2 Vehicle-class passability

Eight vehicle classes (`core/vehicles.py`): passenger car, large car, large SUV, ambulance 2x4,
ambulance 4x4, fire/high-water, bus, pedestrian. Each has a still-water depth and a flowing-water
criterion. Values that are our interpretation or a conservative assumption carry
`assumption=True` in code (bus, pedestrian depth, fire `d·v`); the 4x4 ambulance and fire depths
have no recorded public source (§2).

| Status | Condition |
|---|---|
| Closed | `P ≥ 0.8` |
| Likely closed | `0.3 ≤ P < 0.8`, **or data missing or stale** |
| No known obstruction | `P < 0.3` **and** data current |

Status is set in one function, `core/status.classify_status`, and tested. Below the threshold,
speed falls with depth following Pregnolato et al. (2017):
`v(w) = 0.0009 w² − 0.5529 w + 86.9448` (w in mm, v in km/h), rescaled so that each class reaches
zero at its own still-water limit (`core/speed.py`). Each class gets its own routing graph: closed
links removed, likely-closed links penalised (`t × 4 + 180 s`), the others timed with the
depth-speed function (`engine/`). Independent mechanisms combine as
`P_block = 1 − (1 − P_exceed) · Π_i (1 − p_i)` (`engine/passability.py`).

### A.3 Critical access and equity

`C = Σ w_i · 1[t_i ≤ T] / Σ w_i`, with `T = 8 min` for ambulance and `10 min` for fire. `t_i` is
the fastest arrival of any team of that service **on that team's own vehicle-class graph**
(`access/coverage.py`). Equity of the access loss across districts is measured with the Gini
coefficient (`access/equity.py`). On the four-district demo, where all loss falls in one district,
the Gini value of 0.75 is simply the maximum possible for four districts and carries no further
information.

### A.4 Team relocation: constrained maximal covering

Greedy maximal covering (`access/relocation.py`): at each step, apply the single (team, staging
point) move with the largest coverage gain, subject to:

1. every district that had a team keeps one;
2. at most `M_max` moves per service (default 3), each team moves at most once (the demo proposes
   three ambulance moves and one fire move);
3. the staging point is reachable for that team's vehicle class within 30 min.

The plan is re-run with each facility weight × {0.5, 1.5} and the time threshold × {0.8, 1.2}; the
report gives the share of identical plans, first-move stability and mean Jaccard similarity.

*Trade-off.* Greedy selection is not guaranteed optimal. For maximum-coverage problems with a
cardinality limit it achieves at least `1 − 1/e` of the optimum because the objective is
submodular (Nemhauser, Wolsey and Fisher 1978); our side constraints break that structure, so this
is motivation, not a proven bound. We chose greedy because it re-runs in milliseconds, every step
can be explained to an operator ("this move adds X points of coverage"), and with three moves an
exact solver would gain little on demonstration-sized instances. An exact check is on the roadmap
for city scale.

### A.5 Corridors and closures

`decision/recommendations.py`:

* **Emergency corridor:** closed or likely closed for cars, but with no known obstruction for at
  least one emergency class.
* **Safety closure:** car status closed or likely closed; closed links first, then by `P_block`,
  links without flood data last.
* **Corridor-priority closure:** links ranked by the emergency coverage gained if civilian traffic
  were removed. The congestion factor 1.8 is an assumption. On networks with more than 2,000 links
  at most 200 screened candidates are evaluated, so the ranking on the Istanbul network is an approximation
  (METHODOLOGY §9).

### A.6 Other hazards (transfer)

The same engine accepts wildfire (FRP and distance), landslide (LHASA × slope), earthquake (GMPE or
ShakeMap with indicative fragility curves), time-decaying field reports and post-event imagery
(METHODOLOGY §6). Parsers exist for NASA FIRMS CSV and AFAD event JSON. These plug-ins run on
**synthetic** inputs only; their parameters are indicative.

### A.7 Demand side: Green + Resilience credits (future work)

A transit-wallet module (`wallet/`) rewards public transport every day and staying off the road
during an approved alert, based on paid fare-card taps compared with the card holder's own 4-week
habit, not on GPS. The package does not import the engine (a test checks this), so credits can
never affect safety routing. Reports suppress groups smaller than 10 cards. **It runs only on
synthetic card taps and is outside the scope of the pilot.**

## Annex B. Architecture and code paths

Four layers: hazard plug-ins, a shared engine, human decision and distribution
([ARCHITECTURE.md](../ARCHITECTURE.md)).

```
1 Hazard plug-ins           2 Shared engine                       3 Human decision         4 Distribution
──────────────────          ─────────────────────────────         ──────────────────       ─────────────────
Flood (H SAF H60B/H90,      Passability per link and vehicle      Approval queue           CAP 1.2
  MTG LI, ECMWF open)  ──►  class: Monte Carlo P(blocked)    ──►  (named operator)    ──►  Waze CIFS
Wildfire (LSA SAF, FIRMS)   One routing graph per class           SHA-256 audit chain      GeoJSON, SMS
Landslide (NASA LHASA)      Weighted coverage, Gini                                        Printed decision book
Earthquake (AFAD)           Constrained relocation
Field reports (112, crews)  Corridors, closures
Post-event (GFM, OPERA)
```

Column 1 lists the data sources each plug-in is designed to read. No live feed is connected yet:
parsers exist for NASA FIRMS CSV, AFAD event JSON and field-report JSON (`hazards/adapters.py`),
and every other input is read from files. Live connectors are pilot phase 3.

* **Plug-in contract.** Every hazard implements `HazardPlugin.assess(network, now)` and returns,
  per link, either a water-depth sample (flood) or a blockage probability (other hazards).
* **Core.** No GIS library in the core: `RoadNetwork`, NumPy and NetworkX. OpenStreetMap import is
  an optional adapter (`network/osm.py`, `osmnx`). It runs on a laptop, in CI, offline.
* **Interfaces.** CLI (`resiroute demo | serve | validate | decision-book | export | static-demo`),
  FastAPI REST API ([API.md](../API.md)), a static dashboard, and a serverless version on GitHub
  Pages that runs on a snapshot computed by the real engine (`static_demo.py`).
* **Event time.** The scenario library is computed before the event. During it only scenario
  selection, graph updates and relocation run: about one second or less on the 168-node demo
  network on a laptop (synthetic; hardware-dependent).

### B.1 Modules along the pipeline

**Figure B1. From data to approved outputs.** Solid arrows: data flow; dashed arrows: audit
entries. Every channel in the dissemination box calls `require_approved`.

```mermaid
flowchart TB
    subgraph IN["Inputs"]
        RAIN["Rainfall: EUMETSAT H SAF H60B/H90,<br/>ECMWF open forecast<br/>(files today; live connector: pilot phase 3)"]
        NET["Road network: OpenStreetMap<br/>network/osm.py"]
        INV["Underpass, drainage and pump attributes<br/>(defaults until İSKİ/İBB inventories)"]
        FAC["Facilities, teams, staging points"]
        OTH["Other hazards: NASA FIRMS CSV, AFAD JSON<br/>(file parsers), NASA LHASA, field reports"]
    end
    subgraph PRE["Before the event"]
        LIB["Scenario library, 216 scenarios<br/>flood/scenarios.py, flood/rainfall.py"]
    end
    subgraph HAZ["Hazard model: plug-ins, HazardPlugin.assess"]
        SEL["Scenario selection, step up one<br/>return period under uncertainty<br/>flood/selection.py"]
        FLOOD["FloodPlugin: SCS-CN runoff, ponding,<br/>Monte Carlo depths, N = 400<br/>flood/hydrology.py, flood/montecarlo.py"]
        PLUG["Wildfire, landslide, earthquake,<br/>field-report plug-ins<br/>hazards/"]
    end
    subgraph ENG["Passability and access"]
        PASS["assess_passability: P(blocked) and status<br/>per link and vehicle class (8)<br/>engine/passability.py, core/status.py"]
        GRAPH["vehicle_graph: one routing graph per class<br/>engine/routing.py"]
        COV["Vulnerability-weighted coverage, Gini<br/>access/coverage.py, access/equity.py"]
        REL["Team relocation, constrained maximal covering<br/>access/relocation.py"]
        REC["Emergency corridors, closures<br/>decision/recommendations.py"]
    end
    subgraph HUM["Human decision"]
        PROP["DecisionRegister.propose<br/>decision/workflow.py"]
        APP{"Named operator:<br/>approve or reject"}
        AUD[("AuditLog, SHA-256 chain<br/>decision/audit.py")]
    end
    subgraph DIS["Dissemination: require_approved"]
        CAP["CAP 1.2 alert<br/>dissemination/cap.py"]
        WAZE["Waze CIFS closures<br/>dissemination/waze.py"]
        SMS["SMS, 160 GSM-7 characters<br/>dissemination/sms.py"]
    end
    subgraph SIT["Situation and planning products: no decision, no approval guard"]
        GEO["GeoJSON status layers<br/>dissemination/geojson.py"]
        BOOK["Printed decision book, one page per scenario<br/>dissemination/decision_book.py"]
    end
    AUTH["Competent alert authority (AFAD, Valilik)<br/>sends public alerts through official channels"]
    DRV["Waze for Cities, drivers"]
    CREW["Crews and institutions"]

    RAIN --> SEL
    LIB --> SEL
    SEL --> FLOOD
    NET --> FLOOD
    INV --> FLOOD
    OTH --> PLUG
    FLOOD --> PASS
    PLUG --> PASS
    NET --> PASS
    PASS --> GRAPH
    GRAPH --> COV
    FAC --> COV
    COV --> REL
    PASS --> REC
    REL --> PROP
    REC --> PROP
    PROP --> APP
    PROP -.-> AUD
    APP -.-> AUD
    APP -->|approved| CAP
    APP -->|approved| WAZE
    APP -->|approved| SMS
    CAP --> AUTH
    WAZE --> DRV
    SMS --> CREW
    PASS --> GEO
    LIB --> BOOK
```

**Event-time call sequence.**

```
HazardPlugin.assess ──► assess_passability ──► states[vehicle][link] = (P_block, status, depth, drivers)
                                │
              ┌─────────────────┼────────────────────────┐
              ▼                 ▼                        ▼
      vehicle_graph       coverage / relocation     corridors, closures
              └─────────────────┴────────────────────────┘
                                ▼
            DecisionRegister.propose ──► approve(rec_id, operator) ──► AuditLog (SHA-256)
                                ▼
            build_cap_alert / build_cifs_* / public_alert_sms / closure_sms / team_move_sms
            (each calls require_approved and refuses anything else)

            links_layer, facilities_layer, build_decision_book: situation and planning
            products, no approval guard; every decision-book page states that its content
            takes effect only after human approval
```

### B.2 Outputs and the decision log

| Output | Standard | Implementation | Constraint |
|---|---|---|---|
| Public alert (draft for the authority) | OASIS CAP 1.2, one `info` block per language | `dissemination/cap.py` | Only from an approved public-alert recommendation and its approved closures; default `status = Exercise`, an example sender address, a sender name marked "exercise, example" <!-- SYNC: public text --> |
| Road closures for drivers | Waze CIFS (JSON and XML) | `dissemination/waze.py` | Approved closures only |
| Layers for institutions | GeoJSON with status, P(block), depth P50/P90, drivers | `dissemination/geojson.py` | Provenance label on every feature collection |
| Outage mode | SMS ≤ 160 GSM-7 characters | `dissemination/sms.py` | Approved items only; the public text starts with an exercise marker and names no agency; the team text names the vehicle class and both districts <!-- SYNC: public text --> |
| Decision book | PDF, one page per scenario (18 by default) | `dissemination/decision_book.py` | Works offline once printed; its SMS draft is worded exactly as the public SMS sent after approval |

**Decision log** (`decision/audit.py`). Every proposal, approval and rejection is appended to a
JSON Lines log. Each entry stores the SHA-256 of the previous entry, so editing or deleting any
entry breaks the chain. `AuditLog.verify()` returns the first broken index; the chain is checked on
every read, in Python and in the browser, and a Node test checks that a chain written in Python
verifies in JavaScript. The API returns **HTTP 409** for a CAP or Waze output without an approved
recommendation. *Limit:* a hash chain shows tampering but does not stop someone who controls the
whole file from rewriting all of it; the head hash will be anchored outside the system, for
example in the shift log (FEASIBILITY §5).

## Annex C. Design decisions and existing tools

| Decision | Alternative considered | Why we chose it | What we give up |
|---|---|---|---|
| Pre-computed scenario library + selection | Live 2-D hydrodynamic model | Runs in seconds during an event; free satellite rainfall is too coarse to drive a hydraulic model; the library also feeds the printed book | Cannot represent a storm unlike any scenario; selection error is a model error |
| Probabilities and three status classes | Binary flood map | Shows uncertainty honestly; "never safe" rule | Operators must learn to read probabilities |
| Low-point (underpass, sag, torrent) hydrology | Full drainage-network model | Needs only inventory data the city holds; low points are where vehicles get trapped | Cannot represent ordinary streets flooded by blocked drains |
| Per-class graphs (8) | One graph with a single threshold | The core idea of the project | 8× routing work (milliseconds on the demo; OSRM/pgRouting profiles at city scale) |
| Greedy relocation with explicit constraints | Exact MILP | Fast, explainable, re-runs in sensitivity analysis | No optimality proof under side constraints |
| Independent-mechanism combination | Joint hazard model | Transparent, conservative | Ignores correlation (e.g. landslide and flood on the same slope) |
| Software only, no sensors | Underpass sensors (e.g. Ankara: 116 water-level sensors and 116 cameras planned at 15 underpasses, tender January 2024; Sözcü, 8 Dec 2023) | Covers the whole network at near-zero hardware cost | No direct depth measurement; sensors can be added as a field-report plug-in |
| Outputs only after human approval | Automatic publishing | Accountability; avoids false alarms going straight to the public | Adds minutes of delay; mitigated by the pre-approved decision book |

### C.1 Comparison with existing tools

What each tool documents on its own pages (accessed 2026-12-08). "Not documented" means the pages
we read do not say; it does not mean the tool cannot do it. We did not test any of these products.

| Tool | What it does (from its own pages) | Vehicle-class aware | Probabilistic depth | Emergency-coverage objective | Human approval + audit | Works offline / in outage | Licence cost |
|---|---|---|---|---|---|---|---|
| Waze crowd reports ([flood](https://support.google.com/waze/answer/13809605), [closure](https://support.google.com/waze/answer/13753511)) and Waze for Cities closure feed ([CIFS](https://developers.google.com/waze/data-feed/road-closure-information), [Waze for Cities](https://www.waze.com/ccp)) | Drivers report "Flood" under *Bad weather*; a report is shown to others after several users report it. A closure report "will immediately affect your route". Cities send closure feeds | No vehicle-type field documented | No: a report or a closure, no depth | Not documented | Crowd confirmation; no named approval documented | Not documented | Waze for Cities: "a free data-sharing partnership" |
| Google Flood Hub ([models](https://support.google.com/flood-hub/answer/15638002), [site](https://sites.research.google/floods/)) | Riverine forecasts with "up to 7 days advance warning"; an urban flash-flood model shows areas at risk "within the next 24 hours"; "for informational purposes only" | Not documented | Not documented | Not documented | Not documented | Not documented | Not documented |
| Apple Maps incident reports ([support](https://support.apple.com/en-us/105024)); Google Maps receives Waze for Cities feeds | Users report Crash, Speed Check, Traffic, Roadwork, Hazard or Road Closure | Not documented | No | Not documented | Not documented | Not documented | Not documented |
| İBB AKOM ([akom.ibb.istanbul](https://akom.ibb.istanbul/)) | Disaster coordination centre; publishes weather warnings and travel advice | Not documented | Not documented | Not documented | Institutional decisions; audit not documented | Not documented | Public institution |
| İSKİ underpass monitoring ([Reliance SCADA case study](https://www.reliance-scada.com/en/success-stories/transportation/reliance-scada-protects-istanbul-underpasses)) | Water level in underpass tanks, pump status, remote pump control, SMS alarms to staff; 62 underpasses on major roads | No routing or vehicle logic described | No: measured level at instrumented sites | Not documented | Alarm to staff; audit not documented | Not documented | Not documented |
| FloodMapp ([floodmapp.com](https://www.floodmapp.com/); RoadSafe in Norfolk, VA, [Waze forum post](https://www.waze.com/discuss/t/realtime-flood-data-integrated-with-waze-now-live-in-norfolk/264925)) | "what will flood, when, where, and how deep"; RoadSafe marks roads as hazards (< 1 foot) or closures (> 1 foot) in Waze | One depth pair for all vehicles | Depth yes; probability not documented | Not documented | Not documented | Not documented | Price on request |
| Commercial traffic-management platforms | Not reviewed | Not documented | Not documented | Not documented | Not documented | Not documented | Not documented |
| **ResiRoute** | Per-link, per-class P(blocked) from a scenario library; coverage loss and team moves; approved outputs only | **Yes**, 8 classes | **Yes**, Monte Carlo `P_exceed`, depth P50/P90 | **Yes**, vulnerability-weighted coverage and constrained relocation | **Yes**, named operator, `require_approved`, SHA-256 chain | **Partly**: laptop without internet; printed book and SMS | Code MIT; data €0 |

**What is new.** None of the tools above documents passability by vehicle class, a probabilistic
depth for every link, or an emergency-coverage objective. ResiRoute does not replace them. It feeds
Waze for Cities, can take sensor levels such as İSKİ's as a field-report source, and leaves public
warnings to the alert authority.

## Annex D. Validation in full

> **How to read this annex.** Values are labelled **measured**, **simulated**, **synthetic** or
> **assumed**, as in the software (`resiroute.provenance`). Measured-test numbers come from
> `docs/validation/istanbul-oct2026.json`, the report of the frozen run (preregistration SHA-256
> 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b), mostly written by
> `scripts/fill_results.py`. Any later rerun is a post-hoc analysis, not preregistered, and is
> reported in a separate file.

<!-- SYNC: model numbers (Annex D quotes the frozen v1.2.0 run; post-hoc results, if any, go in a separate block) -->

### D.1 Synthetic tests (what exists today)

`resiroute validate` runs tests A–E on the **synthetic** demonstration network (296 links) and a
**synthetic** rainfall replay ([VALIDATION.md](../VALIDATION.md)):

* **A, ranking:** recall@20 = 50 % (8/16), with every miss explained.
* **B, plan from a synthetic forecast versus the synthetic replay (model consistency):** the three
  ambulance moves chosen from the synthetic day-ahead forecast alone, evaluated on the synthetic
  event replay (25-year scenario, flood only), raise ambulance coverage from 78.5 % to 100 %.
* **C, sensitivity to the OSM tunnel/bridge correction:** recall 50 % with the correction, 44 %
  without.
* **D, stability:** 88 % identical plans under weight and threshold perturbation.
* **E, transfer:** a wildfire scenario runs through the same engine in 0.02 s on a laptop.

The dashboard scenario is a different one: the synthetic replay steps up to the 50-year scenario
and adds field reports, so its ambulance coverage reads 86.6 % before, 76.2 % during and 100 %
after three moves; fire coverage 82.5 % → 82.5 % → 88.8 % after one fire move. **These figures
show that the method and its tests run end to end. They are not a skill score for Istanbul.**

### D.2 The measured Istanbul test (preregistered)

Code: `resiroute.validation.measured`, `.observed`, `.metrics`. Parameters:
`src/resiroute/data/istanbul/preregistration.json`, explained in
[PREREGISTRATION.md](../PREREGISTRATION.md). The frozen result is reproducible at tag v1.2.0.

**Data, by label:**

| Input | Label | Source |
|---|---|---|
| 30 AKOM gauge totals, 13 Oct 00:00 – 15 Oct 07:30 TRT (82.2–269.5 mm) | measured | AA quoting AKOM (`rain_stations.csv`, SOURCES.md) |
| Peak share: wettest 3 h = 0.38 × gauge total | **assumption**, preregistered. Its written justification is wrong: the SCS Type II curve puts about 0.59 (not 0.40) of a 24 h depth in its wettest 3 h, and the "MGM Beykoz 104 mm in 3 h" figure has no source. See the erratum in docs/ERRATA.md. A share of 0.59 would mean *more* peak rain, which is part of why the model under-predicted | `preregistration.json` |
| Hourly rainfall profile, used only by a sensitivity run | simulated (ERA5 reanalysis via Open-Meteo) | `rain_profile_hourly.csv` |
| Day-ahead forecast for test B | simulated (one ECMWF IFS 0.25° run issued before the forecast cut-off) | `forecast_day1_hourly.csv` |
| Road network: 37,780 nodes, 51,865 links, 874 underpasses, 4,061 DEM sags, 1,129 torrent links, 38 districts (OSM as of 2026-10-12) | OpenStreetMap topology and geometry. **Not the whole province:** a box of lon 28.50–29.45 E, lat 40.80–41.32 N; Silivri, most of Çatalca and the west of Büyükçekmece, and most of Şile lie outside, and 6 of the 30 gauges fall outside the box. Low points: OSM tags (underpasses) and Copernicus GLO-30 (sags, torrents; simulated). Catchment, curve number, drainage and pumps: class defaults (assumed) | `network-*.json.gz` |
| Flooded road points: 6 (IST01–IST03 underpasses; IST04, IST05, IST07 streets) | reported (official statements and news); IST05 is a pedestrian incident. Each checked against an archived source by an AI assistant at the technical lead's request (`verified_by`; §10) | `flooded_points.geojson` |
| Critical facilities | OSM hospitals only (408); no dialysis centres, care homes, maternity units or schools were available | network package |
| Teams and staging points | synthetic: one ambulance station per district, at its first hospital | network package |

**Protocol, frozen before scoring (commit 94a59df, 2026-12-09).** Event window, forecast cut-off,
snapping, scenario, Monte Carlo seed, ranking rule, metrics, baselines and hypotheses are fixed in
a canonical JSON file. The report embeds that file's SHA-256, and the code refuses any other
network, input file or model code. Points are snapped by code, never by hand. Excluded categories
(metro stations, buildings, landslides, neighbourhood-only reports) are listed in advance.

**Ranking.** Links are sorted by car `P_exceed` (descending), with deterministic tie-breaks, using
0.38 of each gauge's measured total as the 3 h peak in its Thiessen zone. With class defaults for
every underpass, the ranking is driven mainly by the rain zone, as predicted before scoring
(PREREGISTRATION §3b).

**Results.** The endpoints are the two preregistered hypotheses. recall@k values are descriptive:
on 51,865 links the top 20 are 0.04 % of the network, so recall@20 here cannot be compared with
the synthetic recall@20 on 296 links.

| Quantity | Result |
|---|---|
| **Primary endpoint. Model top-1 % recall > B0 (random ranking); exact one-sided Poisson-binomial test, α = 0.05** | not supported: model 17 % vs B0 expected 21 %, p = 0.763 |
| **Secondary endpoint. Model top-1 % recall > B1 (underpasses ordered by zone rain); one-sided exact McNemar test, α = 0.05** | not supported: model 17 % vs B1 33 %, discordant points model only / B1 only 0 / 1, p = 1.000 (paired 95 % interval of the difference −50 to +0 percentage points) |
| Flooded points included / excluded | 6 included; 0 excluded |
| Modelled links | 51,865 |
| recall in top 1 % / top 5 % of links (descriptive) | 17 % / 33 % |
| recall@20 (descriptive; any candidate link within the 75 m snapping radius counts) | 17 %, 95 % bootstrap interval 0–50 % |
| The one hit | IST02 İncirli: a candidate underpass link (OSM way 1510748507, also named İncirli Caddesi) at rank 9 of 51,865. The link SOURCES.md identifies as flooded (way 875501178) ranks 83; B1 reaches the point at rank 96 |
| **Nearest-link metric** (preregistered secondary; only the single nearest link of each point counts) | model recall@20 0 %, top 1 % 17 %; B1 recall@20 0 %, top 1 % 33 % |
| recall@50 / recall@100 | 17 % / 17 % |
| B0 random ranking, expected recall@20 / top 1 % / top 5 % | 1 % / 21 % / 67 % |
| B1, recall@20 / top 1 % / top 5 % | 0 % / 33 % / 67 % |
| Missed points | 5 of 6 (IST01, IST03 underpasses; IST04, IST05, IST07 streets); reasons in VALIDATION.md |
| Sensitivity runs (as preregistered), recall@20 / top 1 % | pump failure 0 % / 33 %; peak rule profile 0 % / 0 %; peak share 0.30 17 % / 17 %; peak share 0.45 0 % / 33 %; dry soil 0 % / 17 %; zoning by district mean 17 % / 17 % |
| **Test B, model consistency** (not measured: hindcast model against forecast model; synthetic teams at hospitals; facilities = OSM hospitals only) | ambulance coverage 96.6 % → 98.3 % (+1.7 points). The forecast gave 3-h peaks of 6.7–14.4 mm against gauge-derived 31–102 mm, a 2-year storm in every zone; the plan was therefore made for the 2-year scenario stepped up one level |
| **Test C:** sensitivity to the OSM tunnel/bridge correction | recall@20 17 % with the correction, 0 % without (IST02 drops out) |
| Test D (stability on the hindcast-model passability) | identical plan in 50 % of 4 runs, first move stable in 75 %, mean Jaccard 0.60 |
| Test E | `not_run_synthetic_only` (by design) |
| Preregistration SHA-256 / freezing commit | 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b / 94a59df |

**Why both baselines.** B0 asks whether the ranking finds flooded roads better than chance. B1 is
what an experienced engineer would do with no model. On this event the engineer's rule found one
place more than the model, so the hydrological model added no ranking value. This is the result we
predicted before scoring (PREREGISTRATION §3b), and it tells us where the value must come from:
real underpass data, not more modelling. The rule itself is something ResiRoute can run on day one;
vehicle-specific passability and the coverage search work on top of either ranking.

**Known threats to validity (stated before the result).**

* The flooded-point list comes from news and official statements: biased toward visible, central
  places, and small, so one hit moves recall by about 17 percentage points.
* Three of the six points are ordinary streets, which a low-point model reaches only if they
  coincide with a modelled sag or torrent link.
* Catchment, curve number, drainage and pump attributes are class defaults until İBB/İSKİ
  inventories are attached.
* The 3 h peak share is an assumption (see the data table and the erratum); the sensitivity runs
  probe it.
* Nine gauge positions are district label points, possibly several kilometres off. This moves
  zone boundaries, not totals.
* Test B uses synthetic team positions, so it tests the decision logic, not Istanbul's fleet.

## Annex E. Prototype: what a juror can run

| Prototype element | How to see it |
|---|---|
| Online dashboard, no installation | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> (English; serverless snapshot computed by the real engine) |
| Six-minute guided tour | [JURY_GUIDE.md](../JURY_GUIDE.md) |
| Full engine, API and all 216 scenarios | `pip install -e ".[dev]"` then `resiroute serve` |
| Synthetic validation | `resiroute validate` |
| Measured validation (about 105 s in our runs before the freeze; one machine; not logged in an artefact) | `python -m resiroute.validation.measured --out docs/validation` (tag v1.2.0) |
| Test suite | `pytest`, CI on Python 3.11–3.13 |

## References (accessed 2026-12-08 unless stated)

* WFEO Hackathon 2027, Challenge 4: <https://worldengineeringday.net/hackathon/2027-challenge-4/>
* Istanbul event sources (each row gives its access and archive date): `src/resiroute/data/istanbul/SOURCES.md`
* Al Jazeera, "Teenager dies as heavy rain floods Istanbul", 15 Oct 2026 (accessed 2026-12-09): <https://www.aljazeera.com/news/2026/10/15/teenager-dies-as-heavy-rain-floods-istanbul>
* Gazete Oksijen, event recap, 15 Oct 2026 (accessed 2026-12-09): <https://gazeteoksijen.com/turkiye/istanbulda-dun-neler-yasandi-41-yilin-en-siddetli-yagisinda-2-kisi-hayatini-kaybetti-292720>
* Gazete Oksijen / AA, insured losses, 19 Oct 2026 (accessed 2026-12-09): <https://gazeteoksijen.com/ekonomi/istanbul-ve-5-ildeki-sel-ve-su-baskinlarinin-sigorta-maliyeti-2-milyar-liraya-yaklasti-293150>
* İBB AKOM, "Aylık toplam yağışın 4 katı bir günde düştü" (accessed 2026-12-09): <https://akom.ibb.istanbul/haberler/aylik-toplam-yagisin-4-kati-bir-gunde-dustu/>
* CNN Türk, Ankara flood, 13 Jun 2026: <https://www.cnnturk.com/turkiye/galeri/ankarayi-sel-aldi-yol-coktu-alt-gecitler-gole-dondu-3430373>
* GZT, Şanlıurfa underpass, 15 Mar 2023: <https://www.gzt.com/gundem/sanliurfadaki-selde-alt-gecitte-mahsur-kalan-itfaiye-erleri-yuzerek-kurtuldu-2036781>
* US National Weather Service, "Turn Around Don't Drown": <https://www.weather.gov/safety/flood-turn-around-dont-drown>
* Human Rights Watch, 21 Jul 2021 (accessed 2026-12-09): <https://www.hrw.org/news/2021/07/21/german-flood-deaths-highlight-climate-change-risks-people-disabilities>
* Valencia Plaza, official CID data, 27 Nov 2024: <https://valenciaplaza.com/valenciaplaza/casiunterciodelasvictimasmortalesdeladanafueronhalladasenviviendasyun16engarajes>
* Anderson A. H. et al. (2009), Kidney International 75, 1202–1208, doi:10.1038/ki.2009.5: <https://pubmed.ncbi.nlm.nih.gov/19212421/>
* Kelman J. et al. (2015), American Journal of Kidney Diseases 65, 109–115, doi:10.1053/j.ajkd.2014.07.005: <https://pubmed.ncbi.nlm.nih.gov/25156306/>
* Diken, Syrians under temporary protection by province, 10 Apr 2026, citing AA (accessed 2026-12-09): <https://www.diken.com.tr/?p=1710320>
* Dawn / AFP, March 2023 floods: <https://www.dawn.com/news/1742440>
* ACAPS briefing note, floods in Türkiye, 24 Mar 2023: <https://www.acaps.org/sites/acaps/files/slides/files/20230324_acaps_briefing_note_floods_in_turkiye.pdf>
* ARR Project 10, Stage 2 report: <https://arr.ga.gov.au/__data/assets/pdf_file/0018/40572/ARR_Project_10_Stage2_Report_Final.pdf>
* Ford Transit 2015 owner's manual, water wading: <https://www.manualsdir.com/manuals/601992/ford-2015-transit-v1.html?page=177>
* Ambulance 4x4 and fire / high-water vehicle values: as recorded in `core/vehicles.py`; no public source recorded; assumptions to be confirmed with 112 and İBB İtfaiye in pilot phase 1
* Pregnolato M. et al. (2017), depth-disruption function: <https://research-information.bris.ac.uk/ws/files/191868409/Full_text_PDF_final_published_version_.pdf>
* Nemhauser G. L., Wolsey L. A., Fisher M. L. (1978), *Mathematical Programming* 14, 265–294.
* OASIS CAP 1.2: <https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.html>
* Waze CIFS: <https://developers.google.com/waze/data-feed/road-closure-information>
* Ankara underpass sensors, planned (Sözcü, 8 Dec 2023): <https://www.sozcu.com.tr/ankara-da-alt-gecitlerde-yeni-onlem-su-baskinini-onceden-algilayan-sistem-kurulacak-p6296>
