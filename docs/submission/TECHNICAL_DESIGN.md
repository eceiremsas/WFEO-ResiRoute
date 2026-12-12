# ResiRoute: Technical Design

| Field | Entry |
|---|---|
| Team name | ResiRoute |
| Challenge | Challenge 4: Resilient Urban and Territorial Transport Systems |
| Team members and roles | Rümeyda SÜRMELİ (team leader; registered the team and makes the submission) · Ece İrem ŞAŞ (project coordinator: repository and integration, core, hazard, flood, network and engine modules, CI and releases) · Beyzanur YAVUZ (technical lead: measured Istanbul validation, operator dashboard, tests, written submission and video script) · Rümeysa Esilay SARI (death-toll correction and source archives, live forecast option, submission PDF builder, abstract draft) · Muratcan AYKAN (source research, video recording and editing, presentation) |
| Team leader | Rümeyda SÜRMELİ |
| Project coordinator | Ece İrem ŞAŞ |
| Team disciplines, universities and countries | Computer Engineering undergraduates, Recep Tayyip Erdoğan University (Rize, Türkiye): Ece İrem ŞAŞ, Muratcan AYKAN and Beyzanur YAVUZ in year 3; Rümeysa Esilay SARI and Rümeyda SÜRMELİ in year 2 |
| Repository | <https://github.com/eceiremsas/WFEO-ResiRoute> |
| Live demo (no installation, English interface) | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> |

**WFEO Hackathon 2027 on Sustainable Transport Engineering, Challenge 4: Resilient Urban and
Territorial Transport Systems.** Written submission, part 1 of 2 (part 2:
[FEASIBILITY.md](FEASIBILITY.md)). This document describes the code of the 1.3.0 round
(CHANGELOG, "Unreleased"). The frozen measured run was made with version 1.2.0 and stays
reproducible at tag v1.2.0.

![A synthetic sag in Beykoz (demo data) with a simulated median depth of 0.19 m: likely closed for the 4x2 ambulance (P 0.46) and the car (P 0.23), no known obstruction for a large SUV (P 0.03)](../assets/banner.png)

*ResiRoute: the right road for the right vehicle.*

## Executive summary

**The night.** On 14 October 2026 Istanbul had its heaviest rain in 41 years (Gazete Oksijen).
In Beykoz the gauge measured about four times the average October total (İBB AKOM).
Underpasses filled, cars were swept away on the Şile road, and two people died that night, both on foot: a
14-year-old boy electrocuted after stepping into a puddle in Balat, and a 34-year-old pedestrian who
slipped in flood water on Dereboyu Caddesi in Ayazağa. In the following days the toll in
Istanbul rose to six by 19 October, as people swept away in Ayazağa were found ("The people" below).
A woman driver in the Turgut Özal underpass was rescued with
the help of an excavator. Between 06:00 and 20:00 that day AFAD and 112 received 2,518 calls, and the
governor's register lists 1,277 floodings and 47 people trapped. Insurers reserved about
1.7 billion TRY (about €31 M) for Istanbul fire and motor claims; almost none of it had been paid
by 19 October (§1).

**The problem.** During such a night an ambulance dispatcher has one question: *which roads can
my vehicle still use?* The maps in use do not answer it, because water closes roads **by
vehicle**: a Ford Transit panel van may wade 20 cm of still water, while a large SUV stays stable
in 50 cm. The ambulance limit depends on the fleet (a Mercedes Sprinter 4x2 is rated 50 cm), so it
is a parameter each city sets (§2).

**The solution.** ResiRoute is free, open-source software for a city's disaster coordination
centre. Before and during a flash flood it shows, for each road and each type of vehicle
(standard 4x2 ambulance, 4x4 ambulance, fire engine, bus, car, pedestrian), how likely the road
is to be impassable. From that it works out which dialysis centres, care homes, maternity units,
schools and residents an ambulance can no longer reach within 8 minutes, and it proposes a few
ambulance moves (at most three per service, each adding at least one point of coverage and taking
at most 20 minutes) and road closures that protect access. A named duty officer approves or
rejects each proposal. Only approved decisions go out: to crews by SMS, to drivers through Waze,
and to the alert authority as a public warning in the international alert format (CAP). A
printed decision book keeps it usable in a power cut. It runs on a laptop with free data (§3).

**What we can prove, and what we learned.** On demonstration data (synthetic) the whole chain
works. In the demo storm, 15 roads are open to a large SUV but likely closed to the 4x2 ambulance
when both use the same 10 % threshold (27 with the stricter 5 % emergency threshold), and the share
of people an ambulance reaches within 8 minutes falls from 83.0 % to 33.1 %. Two moves proposed
during the storm bring it to 50.5 %. On the same storm, a plan made the day before from a
synthetic forecast reaches 50.6 %: as good as the plan made with full knowledge during the storm,
and carried out before the roads close. Random moves reach 35.6 % and a plan that ignores the
flood 38.9 %. The synthetic forecast had the storm in the right place; the real one did not. On
13 October the free ECMWF forecast saw only a 2-year storm; under the v1.3 rules (post-hoc) the
Istanbul plan finds no move worth a point, and the frozen run's +1.7 points came from
repositioning unoptimised synthetic teams.
This is why ResiRoute steps up one storm level when observations disagree, re-plans as the gauges
report, and prints the worse scenarios in its decision book. Then we tested the flood model on the
real October night, with the test fixed and published before we looked at the outcome. Over the
six reported flood points our model found one among the 519 roads it flagged first; the
engineer's rule, *check the underpasses where it rained most*, found two. One point apart on six
points is a gap the test cannot separate from chance (paired 95 % interval −50 to 0 points), so
our flood ranking is not yet better than the rule of thumb, and we say so. That leaves the rest of
ResiRoute intact: the vehicle-class closures, the coverage search and the approval chain work on
top of either ranking, and the cheapest tier pairs the rule with the printed decision book
(FEASIBILITY §7.2). A rerun with the corrected 1.3 model, done after the frozen test and not
preregistered, did not change that verdict. The main reason is known: without the city's underpass
inventory every underpass looks the same to the model, so that inventory is the pilot's first data
request (§4).

**Who benefits.** The people who cannot drive themselves out of the water: dialysis patients,
care-home residents, people with disabilities in group homes, women in labour, older people, and
the pedestrians who were the two people who died that night (§5).

**Cost.** About €55,200 a year to run, all-in (3.06 M TRY including 20 % KDV, overhead,
contingency, domestic hosting, a paid on-call rota and security testing), after a pilot year of
about €126,200 and a go-live year of about €97,300; 5-year total cost of ownership about €389,200
(range €332k–524k), about three quarters of it staff time (estimate, FEASIBILITY §3). Against the
free B1 rule, the system pays for itself within five years only if it keeps about 10 vehicles a
year (range 9–28; about 6 at steady state) out of flood water on roads B1 does not watch:
emergency vehicles from go-live, civilian cars only once the flood ranking beats B1. Nothing is
credited to the ranking itself, and every unit value is an assumption (FEASIBILITY §10). A printed-book configuration for cities with
few resources costs about €6,900 a year in Istanbul and €1,400 in Accra (FEASIBILITY §7.2).

**What we ask.** A shadow pilot with Istanbul's disaster coordination centre (AKOM): 12 months
after a 3–9-month agreement phase, publishing nothing and built on data the city's institutions
already hold (§9).

Terms such as *likely closed*, *coverage*, *B0*, *B1* and *preregistered* are defined in the
glossary (Annex F).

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

**What happened (all reported, sourced).**

* **The rain.** AKOM's 30 gauges recorded between 82.2 mm (Kadıköy) and 269.5 mm (Beykoz) from
  13 October 00:00 to 15 October 07:30 (measured; AA quoting AKOM, `rain_stations.csv`). In Beykoz
  that is about four times the October average ([İBB AKOM, "Aylık toplam yağışın 4 katı bir
  günde düştü"](https://akom.ibb.istanbul/haberler/aylik-toplam-yagisin-4-kati-bir-gunde-dustu/)).
  The rain was very uneven, yet the warnings were the same for the whole city. A dispatcher could
  not tell which neighbourhoods had actually lost their ambulance access.
* **The roads.** "Water filled roads and underpasses, leaving vehicles stranded in several
  districts" ([Al Jazeera, 15 Oct 2026](https://www.aljazeera.com/news/2026/10/15/teenager-dies-as-heavy-rain-floods-istanbul)).
  At 00:30 the Şile road flooded and vehicles were swept away (İndigo Dergisi live blog, SOURCES.md
  row 8). Three vehicles were trapped in the Cebeci underpass in Sultangazi; in Bahçelievler a
  woman driver who struggled out of her car in the Turgut Özal underpass was rescued with the
  help of an excavator ([Gazete Oksijen, 15 Oct 2026](https://gazeteoksijen.com/turkiye/istanbulda-dun-neler-yasandi-41-yilin-en-siddetli-yagisinda-2-kisi-hayatini-kaybetti-292720)).
* **The people.** Two people died that night. A 14-year-old boy was electrocuted when he stepped into a
  puddle in Balat (in Çukurbostan Park according to Gazete Oksijen; at the entrance of a car park
  according to the video described by Al Jazeera); a 34-year-old pedestrian slipped in flood water on Dereboyu Caddesi
  in Ayazağa, hit the head on the kerb and died in hospital (Gazete Oksijen, as above). The toll
  rose as the missing were found: a worker draining a flooded well at a school building site in
  Beykoz fell into it on 15 October ([Posta, 15 Oct 2026](https://www.posta.com.tr/gundem/istanbulu-sel-vurdu-can-kaybi-4e-cikti-3052300)); a
  67-year-old man swept away in Ayazağa died ([Evrensel, 18 Oct 2026](https://www.evrensel.net/haber/6005462/selde-hayatini-kaybeden-dursun-un-torunu-afad-ekipler-gelemez-dedi));
  in the following days others swept away in Ayazağa, one of them with his vehicle, were found in the
  Golden Horn
  ([NTV, 18 Oct 2026](https://www.ntv.com.tr/turkiye/galeri-istanbuldaki-sel-faciasinda-can-kaybi-5e-yukseldi-1746803)). On 19 October İstanbul Valiliği counted
  **six deaths in Istanbul**, with one person still missing ([Gazete Oksijen, 19 Oct 2026](https://gazeteoksijen.com/turkiye/istanbuldaki-sel-felaketinde-olenlerin-sayisi-6ya-yukseldi-293094)).
  The vehicle case matters for this project; the sources do not say where that vehicle entered
  the water (ERRATA E14). Between
  06:00 and 20:00 on 14 October, AFAD and 112 received 2,518 calls (SOURCES.md row 6), and the
  governor's register for the same hours lists 1,277 floodings and 47 people trapped (FEASIBILITY
  §10.1, Euronews).
* **The services.** Floodwater "reached two hospitals and poured through the ceiling of the
  Haciosman metro station" (Al Jazeera); water entered Şişli Hamidiye Etfal Hospital in Sarıyer
  (Gazete Oksijen). About 8,000 personnel and 2,000 vehicles and construction machines were
  deployed (Al Jazeera).
* **The money.** Insurers reserved 1,389,248,957 TRY for fire claims and 311,801,281 TRY for motor
  (kasko) claims in Istanbul, about 1.70 billion TRY or €30.7 M at €1 = 55.4345 TRY. These are
  reserves, not payments: by 19 October no motor (kasko) claim and 12 fire claims (382,886 TRY)
  had been paid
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
limits are sourced; 0.61 m is a manufacturer figure for the 2013 Mercedes-Benz Sprinter 4x4, read
in a secondary copy of the press release; 0.76 m is an assumption until İBB İtfaiye confirms it.*

Two kinds of limit describe two different failures, and the table keeps them apart: a **wading
limit** (manufacturer) is the depth at which water reaches the air intake or the electrics and the
vehicle stalls; a **stability limit** (Australian Rainfall and Runoff, ARR Project 10, after Shand
et al. 2011, as tabulated in WRL Technical Report 2017/07, Table 2-1) is the depth or flow at which
the vehicle floats or slides.

| Vehicle class | Wading limit (stalls) | Stability limit, still water (floats) | Flowing water (slides) | Source (as recorded in `core/vehicles.py`) |
|---|---|---|---|---|
| 4x2 ambulance, panel van (`ambulance_2x4`) | 0.20 m, at most 10 km/h (fleet parameter; see below) | 0.40 m (**assumption**: ARR large-car envelope) | flow deeper than 0.10 m closes (**assumption**: the manual only says "take extra care when driving through flowing water"; 0.10 m is the floor the measured test preregistered); `d·v` ≤ 0.45 m²/s, `v` ≤ 3.0 m/s | Ford Transit owner's manual, emergency wading advice (wading); ARR (stability, assumed for a panel van) |
| Passenger car (< 1,250 kg) | — | 0.30 m | `d·v` ≤ 0.30 m²/s, `v` ≤ 3.0 m/s | ARR Project 10 |
| Large SUV (> 2,000 kg) | — | 0.50 m | `d·v` ≤ 0.60 m²/s, `v` ≤ 3.0 m/s | ARR Project 10 |
| 4x4 ambulance (`ambulance_4x4`) | 0.61 m | — | deeper than 0.20 m closes; `d·v` ≤ 0.60 m²/s, `v` ≤ 3.0 m/s (both **assumptions**) | Mercedes-Benz Sprinter 4x4 press release (2013 model, 610 mm), read in a secondary copy; the 112 fleet mix is not verified |
| Fire / high-water vehicle | 0.76 m (**assumption**) | — | `d·v` ≤ 0.60 m²/s, `v` ≤ 3.0 m/s (**assumption**, a conservative lower bound for a heavy truck) | No fleet value found; a Mercedes-Benz Atego fording option "up to 800 mm" is context only. To be confirmed with İBB İtfaiye in pilot phase 1 |

A road is impassable for a class as soon as any of its limits is exceeded; the still-water depth
used for display is the lower of the wading and the stability limit. Flowing water shallower than
0.10 m (the flow-hazard floor, the same value the measured test preregistered) does not trigger a
flowing-water *depth* rule; the ARR `d·v` and velocity limits apply at every depth.

**The 4x2 limit is a fleet parameter.** The 0.20 m value is the owner's-manual advice for
emergency wading in a Ford Transit, not a fording specification. The press release we cite for the
4x4 gives 0.50 m for the Mercedes-Benz Sprinter 4x2. Both vans are used as ambulance bases; 112's
fleet mix, which we do not have, decides the value. We use 0.20 m as the conservative value for an
unknown fleet, and a city sets its own in `core/vehicles.py`. With a 0.50 m van, still water alone
would not separate the ambulance from a large SUV; the flowing-water rules still would.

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
| Metro, ferry | Lines flagged as not flood-exposed are marked as possible alternatives in the line status for the operator. The public texts give no transit advice: ResiRoute does not know which line runs at a given hour, several districts have no metro, and in October 2026 water entered Hacıosman station. Rail can be recommended only by its operator (Metro İstanbul); ResiRoute does not compute station flooding | Flag only; no station-flooding model |
| Active travel | A pedestrian class (0.50 m still water, `d·v` ≤ 0.22 m²/s, conservative child value after Cox et al. 2010). Both people who died on the night of 14 October were on foot. The class marks streets where walking is likely unsafe; electrical hazards are not modelled | Implemented; thresholds are assumptions |
| Power outage | Pump failure is a scenario axis, so a power cut at pumped underpasses is already in the library. The printed decision book and SMS keep decisions available without power or internet | Implemented; grid state is not an input |
| Surge in demand | A district's call surge multiplies its demand weights in the coverage metric (`access/coverage.py`). Storm congestion has its own travel-time factor (default 1.0: no Istanbul source quantifies it) | Implemented; congestion factor not calibrated |
| Other hazards | Wildfire, landslide, earthquake and field-report plug-ins behind one interface (Annex A.6) | Synthetic inputs only |
| Heat wave | No heat plug-in | Not covered |
| Demand management (credits wallet) | Separate package that never touches safety routing (Annex A.7) | Future work; outside the pilot |

### 2.2 The 4R resilience framework and SDG 11

ResiRoute is software, so it adds no physical robustness. What it contributes:

| Property | What ResiRoute contributes | Limit |
|---|---|---|
| Robustness | Shows, indicatively, which roads and pumped underpasses fail under which of 96 scenarios per rainfall pattern, including pump failure, so investments can be targeted | Indirect: it builds nothing; the hydraulic attributes are defaults until the underpass inventory arrives (§4) |
| Redundancy | One routing map per vehicle class finds the routes each vehicle can still use; corridors reserve roads for emergency vehicles | Shown on synthetic data only |
| Resourcefulness | A few team moves protect access to dialysis centres, care homes, maternity units, schools and residents; the printed book and SMS keep decisions usable without power | Teams synthetic; benefit not yet measured |
| Rapidity (the speed of recovery) | Restores emergency access sooner: teams can be placed from the forecast before roads close, moves and closures are proposed within about a second of new rain data (demo network), and the per-class status shows when a road reopens for each vehicle | Recovery time not yet measured; city-scale speed is pilot criterion P2 |

**SDG 11.** Vehicle-class passability, person-weighted access and approval through existing
institutions serve targets 11.2, 11.5 and 11.b (FEASIBILITY §11).

## 3. What the operator sees and does

![Decision chain: rain and road data, flood scenario, chance of blockage per road and vehicle, who loses 8-minute access, proposed moves and closures, a named officer approves or rejects, approved outputs to crews, drivers and the alert authority, every step in the decision log](figures/decision-chain.png)

*Figure 3. The decision chain. The machine proposes; a named person decides; only approved
decisions leave the system.*

A duty officer at the city's disaster coordination centre (AKOM in Istanbul) opens the dashboard
at the start of a rain warning. Four steps follow.

1. **See the roads, vehicle by vehicle.** A selector switches the map between vehicle types. A
   road is *closed*, *likely closed* or *no known obstruction*; clicking it opens the depth ladder
   for that road.
2. **See who has lost access.** Coverage before and during the event, with the facilities that an
   ambulance can no longer reach within 8 minutes.
3. **Decide.** The approval queue lists ranked proposals in plain words, for example a move
   of a 4x4 ambulance within Ümraniye (synthetic demo), with the nearest facility named. Each
   group names the body that owns the decision. The officer types a name, chooses the role, and
   approves or rejects each item; a role that is not competent is blocked (HTTP 403 on the API).
   The role is self-asserted until the pilot adds sign-on.
4. **Send.** Approved decisions become a team SMS, a Waze closure feed and a draft public alert
   for the competent authority, and they are written to the decision log.

![Dashboard, 4x2 ambulance view: roads coloured by status, the depth ladder of one flooded sag, coverage figures](figures/dashboard-ambulance.png)

*Figure 4. Dashboard, ambulance view (synthetic demonstration data, labelled on screen).*

![Dashboard, approval queue: proposals with vehicle class, districts and nearest facility, the operator name field, approve and reject buttons, and the outputs panel after approval](figures/dashboard-approval.png)

*Figure 5. Approval queue and outputs (synthetic demonstration data). Each group names the body
that approves it.*

**Who receives what.**

| User | Decision they make | What ResiRoute gives them | Channel |
|---|---|---|---|
| Duty officer at AKOM or AFAD İstanbul | Approve or reject closures, corridors, team moves, public alerts | Ranked proposals with the chance of blockage, the reason and the coverage effect | Dashboard and API |
| 112 ambulance and fire dispatch | Where to stage teams; which route to send | Routes on each vehicle type's own map; team relocation plan | Map layers, route service |
| Field crews | Which road to take with *this* vehicle | A route for their own vehicle; a 160-character SMS fallback | SMS |
| Drivers | Avoid closed roads | Approved closures only | Waze for Cities closure feed, sent by the authority |
| Citizens | Delay a trip, stay out of underpasses and flood water | A draft public alert (CAP) and SMS text for the alert authority (Valilik / AFAD), naming the closed roads, in Turkish local time and valid for 6 hours by default; before approval the operator sees a preview of every channel, the area, the named roads and the recipient estimate, and types ONAY (CONFIRM). The authority decides and sends it | The authority's own official channels |
| Institutions during power or network loss | Act without the system | A printed decision book: by default 28 scenarios on 50 pages, opening with the engineer's rule as a printed watch list (underpasses, sags and steep links by waterways, grouped by district), ordered so that the next page is the step-up, with a paper depth ladder and a table of 3-hour district totals on page 1 | Paper |

**Five safety rules, enforced in code and tested.**

1. **Every published decision needs a named person.** The engine has no path that approves its
   own proposals. Every channel that publishes a decision refuses anything not approved; the
   service answers such a request with an error. The approver's name stays in the internal
   decision log; public outputs name the approving role and the decision ID, never a person.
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

* 15 road segments are open to a large SUV but likely closed to a 4x2 ambulance when both
  classes use the same 10 % threshold (6 sags, 4 streets, 3 torrent streets, 2 underpasses). With
  the stricter 5 % emergency threshold the count is 27 (15 streets, 7 sags, 3 torrent streets, 2
  underpasses). None of them is "closed" for the 4x2; all are likely closed. Most of the street
  links close through the assumed flowing-water rule of §2, so the count depends on it.
* 8-minute ambulance coverage, counted in people weighted by their need for an ambulance, falls
  from 83.0 % on the dry network to 33.1 % during the storm. This figure is optimistic: it routes
  emergency vehicles through links with a probability of blockage below 0.3. Over 100 Monte Carlo
  draws of the flood, the expected coverage is 30.9 % if teams re-route around the closures they
  meet and 26.5 % if they keep the planned route. Beykoz is the most affected district: its steep
  torrent streets carry water at 3.1 m/s, above 3.0 m/s, the ARR limiting velocity for passenger
  vehicles, which we also apply to ambulances and fire trucks as a conservative assumption. Its
  coverage falls to 8.9 %.
* Two ambulance moves proposed during the storm bring coverage back to 50.5 %, not to the dry
  value: a 4x4 within Ümraniye (5.8 min, +9.1 points) and a 4x2 within Üsküdar (9.3 min,
  +8.4 points). A move must add at least one point and take at most 20 minutes (an assumption), so
  no team is sent on a long drive through flooded Beykoz.
* On the same storm (Annex D.1, test B), five plans are scored on the same flooded network:

  | Plan for the dashboard storm (synthetic) | Ambulance coverage |
  |---|---|
  | No moves | 33.1 % |
  | 20 random feasible plans (mean; range 28.6–42.3 %) | 35.6 % |
  | Plan that ignores the flood (dry network) | 38.9 % |
  | **Plan made the day before from the synthetic forecast** | **50.6 %** |
  | Plan made during the storm, with full knowledge of it | 50.5 % |

  The day-ahead plan does as well as the plan made during the storm, not better. Its advantage is
  timing: it is carried out before the roads close, so no crew drives through water to reach its
  new post. The synthetic forecast shares the event's spatial pattern (72–124 % of the replay depth
  per district), so it knows where the storm will fall. The real forecast did not (§4.2).
* Fire coverage (10 minutes) falls from 87.5 % to 81.5 %; no fire move adds a full point of
  coverage, so none is proposed.
* The event-time chain from rain to proposals runs in about one second or less on a laptop (0.75
  to 0.83 s in our runs; hardware-dependent).

Version 1.2 reported 86.6 % → 76.2 % → 100 %; the model changed, not the demonstration (Annex D.1).

![Before, during and after: synthetic demonstration map with facilities coloured by whether an ambulance reaches them in 8 minutes, and a bar chart of coverage 83.0 %, 33.1 %, 50.5 %](figures/coverage-before-after.png)

*Figure 6. Coverage before the event (83.0 %), during it (33.1 %) and after two proposed ambulance
moves (50.5 %) (synthetic demonstration data).*

These figures show that the method works. They do not show that it works in Istanbul.

### 4.2 The test on the real night

Before we looked at the outcome, we fixed and published a test (frozen on 9 December 2026,
commit 94a59df): take the measured rain of 13–15 October, run ResiRoute on Istanbul's real road
network, and check whether the roads it flags first include the six places where flooding was
reported (three underpasses and three streets, one of them the pedestrian death on Dereboyu
Caddesi). We compared it with two references: a random guess, and the engineer's rule, *check the
underpasses where it rained most*.

**The result.** Among the 519 roads it flagged first, our model found one of the six places, near
the flooded İncirli underpass, where it ranked an underpass link 9th of 51,865 (the link that the
sources point to ranks 83rd). The engineer's rule found two places. A random guess would be
expected to find about one (1.3 on average). So on this event our flood model did not do better than a random
guess or the rule of thumb, and we publish that as it is (full statistics: Annex D).

**Post-hoc rerun with the 1.3 model (after the frozen run, not preregistered).** After the freeze
we corrected the hydraulics, the vehicle rules and the transport model and reran the same test on
the same frozen inputs. The 1.3 defaults were chosen after the frozen outcome was known, and we
cannot exclude that this shaped them. The verdict does not change: both hypotheses are still **not
supported** (top 1 %: model 17 %, random guess 21 %, engineer's rule 33 %), and the İncirli hit is
lost (rank 9 → 127). The rerun also shows the new model is **too wet**: 964 links have P ≥ 0.5
for a car against 7 before, mostly sags, because the 1.3 sag default fills a sag to car depth with
4.5 mm of excess runoff; the uniform underpass pump default adds the rest. The forecast test gives
no move worth proposing. Full table and reading: Annex D.3.

**What we learned.** We expected this before scoring and wrote it down: OpenStreetMap gives no
underpass depth, drain or pump capacity, so every underpass carries the same default values and
the model ranks them mostly by rainfall, as the engineer's rule does. The frozen model also had a
hydraulic weakness that the 1.3 round removed (a whole-storm water balance that could not flood a
sag or a street, Annex A.1 and ERRATA E11–E12); the post-hoc rerun shows that better hydraulics on
default attributes do not beat the rule of thumb either. The value must come from real underpass
data, not more modelling. That inventory exists at İSKİ and is the first thing the pilot asks
for. The rest of ResiRoute (vehicle-specific closures, the coverage search, human
approval and the outage-proof outputs) works on top of either ranking. If the engineer's rule
keeps winning, ResiRoute will use it.

The test also taught us its own limits, which we report rather than hide (Annex D): the modelled
network is a box that leaves out Silivri and most of Çatalca and Şile; the 3-hour peak share of
the rain was a preregistered assumption whose written justification was wrong (erratum in
docs/ERRATA.md).

**The real night also tested our timing idea, and the result is sobering.** The free day-ahead
forecast (one ECMWF run) saw only a 2-year storm in every zone, while the gauges measured a record
one. Under the v1.3 rules (post-hoc) a plan made from it finds no move worth a point (Annex D.2,
D.3). This is why ResiRoute does not rely on
the forecast alone: it steps up one storm level when observations disagree, re-plans as the gauges
report, and the printed decision book already holds the worse scenarios.

### 4.3 What we can show today, and what we cannot

| Label | What | Value | Where |
|---|---|---|---|
| Measured (reported) | Stakes on one night in Istanbul: deaths; people trapped; calls in 14 hours; insured losses reserved | 2 on the night (6 in Istanbul by 19 October); 47; 2,518; about €31 M (reserved, not paid) | §1 |
| Synthetic | Roads open to a large SUV but likely closed to a 4x2 ambulance (demo storm): same 10 % threshold for both; stricter 5 % emergency threshold | 15; 27 | §4.1 |
| Synthetic | 8-minute ambulance coverage of people, dry → storm → after two moves made during the storm (demo storm); expected storm coverage over 100 draws (teams re-route / keep the planned route) | 83.0 % → 33.1 % → 50.5 %; 30.9 % / 26.5 % | §4.1, Annex D.1 |
| Synthetic | On the same storm: plan made the day before from a synthetic forecast with the event's spatial pattern, against the plan made during the storm, a flood-blind plan and 20 random plans (test B) | 50.6 %, against 50.5 %, 38.9 % and 35.6 % | §4.1, Annex D.1 |
| Measured (test result, frozen run of record) | Flooded places among the 519 roads flagged first: model, engineer's rule, random guess (expected) | 1, 2 and 1.3 of 6; not better than either reference | §4.2, Annex D.2 |
| Post-hoc (not preregistered) | The same test rerun with the 1.3 model | still not better than either reference; top-20 recall 0 %; model too wet (964 links with P ≥ 0.5) | §4.2, Annex D.3 |
| Simulated (model consistency; synthetic teams at OSM hospitals) | Istanbul plan from the real day-ahead forecast (ECMWF), scored on the hindcast model | the forecast saw only a 2-year storm; post-hoc, no move worth proposing (92.4 % → 92.4 %). The frozen run's +1.7 points (96.6 % → 98.3 %) came from repositioning unoptimised synthetic teams, not from the forecast | Annex D.2, D.3 |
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

**People without a car come first.** A city's transport system in a flood is more than its
ambulances. Istanbul has about 196 cars per 1,000 residents
([İBB, February 2021](https://cdn-uym.ibb.gov.tr/cdn/uym/NewReports/istanbul-ulasim-ve-hareketlilik-raporu-subat-2021.pdf)),
so most people move by bus, minibus, rail or on foot, and both people who died on the night of
14 October were on foot. ResiRoute computes passability for them as it does for the ambulance. On
the synthetic demo storm, 26 links are closed or likely closed for a bus (12 closed, 14 likely
closed) and 25 for a pedestrian (11 and 14), next to 49 for the 4x2 ambulance (16 and 33). The bus
uses the car's limits until the operator (İETT in Istanbul) gives its fleet's wading depth; the
pedestrian limits are below (§5.2). Today this gives the transport authority a per-link list of
roads where buses must not be sent and streets that are unsafe on foot, and the public SMS already
says not to enter water by car or on foot. **Not built:** bus routes and stops, so ResiRoute does
not yet say which lines to divert; that needs the operator's route data and is a pilot addition.

The people a lost ambulance route harms first are those who cannot evacuate or drive themselves.
In the Ahr flood of July 2021, "twelve people with disabilities living in a group home drowned" in
Sinzig because "they did not manage to evacuate in time"
([Human Rights Watch, 21 Jul 2021](https://www.hrw.org/news/2021/07/21/german-flood-deaths-highlight-climate-change-risks-people-disabilities)).
In the Valencia flash flood of October 2024, about two-thirds of the 221 people who died were 61 or
older, and many were found in garages, streets and on roads
([Valencia regional data centre, via Valencia Plaza](https://valenciaplaza.com/valenciaplaza/casiunterciodelasvictimasmortalesdeladanafueronhalladasenviviendasyun16engarajes)).

### 5.1 Who the access metric protects, and why these weights

The access metric counts **people**, each weighted by their expected need for an ambulance
relative to an average adult resident (`PERSON_WEIGHTS` in `network/model.py`). A facility weighs
its occupants (from the data, or the default below) times a multiplier; a residential cell weighs
its population times `1 + (2.31 − 1) × share aged 65+`.

| Demand point | Default occupants × multiplier | Basis |
|---|---|---|
| Dialysis centre | 20 × 3 | Occupants and multiplier are assumptions. Why the multiplier is high: a missed session is dangerous within days. After Hurricane Katrina, 44 % of 386 New Orleans haemodialysis patients missed at least one session, and those who missed three or more were about twice as likely to be hospitalised (adjusted odds ratio 2.16; [Anderson et al., Kidney Int 2009](https://pubmed.ncbi.nlm.nih.gov/19212421/)). After Hurricane Sandy, emergency visits among 13,264 dialysis patients rose to 4.1 %, against 2.6 % and 1.7 % in the comparison groups ([Kelman et al., Am J Kidney Dis 2015](https://pubmed.ncbi.nlm.nih.gov/25156306/)) |
| Care home | 50 × 6.41 | Occupants: assumption. Multiplier: ambulance transports of residents aged 85 and over against adults aged 25–64 in Tokyo, 250 against 39 per 1,000 a year (Tokuda et al. 2010, J Epidemiol 20(6), Table 1); transfer to Istanbul is an assumption |
| Group home for people with disabilities | 20 × 2.31 | Occupants: assumption. Multiplier taken equal to the 65–84 ratio of the same source (90 against 39); no source was read for disability group homes. Residents cannot leave without help (Sinzig, above), so this value is probably too low; pilot phase 1 sets it with the Ministry of Family and Social Services and disability organisations |
| Maternity unit | 20 × 2 | Assumption: 20 obstetric beds; a woman in labour cannot wait for the water to drain |
| School | 500 × 1 | Assumption: pupils in school hours; children are not a high-use group |
| Hospital | 200 × 1 | Assumption; in the Istanbul test a hospital stands in for the people around it |
| Assembly area | 100 × 1 | Assumption |
| Residential cell | population × (1 + 1.31 × share aged 65+) | Tokuda et al. 2010, 65–84 against 25–64 (90 against 39) |

On the synthetic demonstration network, residential cells hold about 98 % of the weight, so
coverage there is mainly coverage of residents, and the facility multipliers change the plan
little (Annex D.1, test D). They matter where facilities are dense, which only real facility
lists can show. The 1.2 version used facility points instead
(dialysis 5, care home 4, maternity and school 3); they remain available as `scheme="points"`.
These weights are our proposal. Pilot phase 1 sets them with 112 and the provincial health
directorate, and a built-in sensitivity test shows how the plans change if each kind's weight is
halved or raised by half, and under five seeded random perturbations of every weight (Annex A.4).
In the Istanbul test, only OSM hospitals were available as facilities (Annex D).

### 5.2 People the first version must not miss

* **People with disabilities.** Group homes are their own demand class (20 residents × 2.31 by
  default, an assumption). The list would come
  from İBB and the Ministry of Family and Social Services registers in pilot phase 1. People who
  depend on home oxygen or electric ventilators are hit by the power-outage axis; finding them
  needs a register the health directorate holds, which the pilot will ask for. Accessible alerts
  (text for deaf people, screen-reader-friendly text) are the alert authority's channels; ResiRoute
  supplies short, plain text that those channels can carry.
* **Gender and care.** Each maternity bed counts as two people (multiplier 2). A dialysis patient or a care-home resident
  may depend on a family member to drive or accompany them; who those carers are, and whether
  alerts reach someone who does not hold the household's phone, are questions the pilot will
  answer with data rather than assumption. The pilot debrief (KPI P5) will record the gender of
  duty officers and 112 crews, and we will ask AKOM for incident data by sex, age and disability,
  as Human Rights Watch asks for after the Ahr flood. The pilot will also measure whether alerts
reach people who do not hold the household phone (a survey after each event, by sex and age), and
report access loss for maternity units separately from the overall coverage figure.
* **Languages.** What exists today: the draft public alert (CAP) carries Turkish, English, Arabic
  and Persian texts; the public SMS, the crew SMS and the decision book are in Turkish.
  The Arabic and Persian texts must be reviewed by native speakers and by the alert authority before
  any use. Istanbul has the largest population of Syrians under temporary protection, 405,016
  ([Diken, 10 Apr 2026, citing AA](https://www.diken.com.tr/?p=1710320)), which is why Arabic is
  in the first set. **Roadmap, not built:** Kurdish first, then other languages the city's
  services ask for; each is a template file, not code (FEASIBILITY §7). The SMS uses the basic
  phone alphabet so that one 160-character message works on any phone.
* **Bus and minibus riders.** They cannot choose their route. The bus class marks the links a bus
  must not take; turning that into line diversions needs İETT's route and stop data, which the
  pilot will request (not built).
* **Pedestrians.** Both people who died on the night itself were on foot. The pedestrian class marks streets where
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

### 5.4 Beyond Istanbul: Rize and Hatay (pilot extensions, not built)

The verbal support listed in FEASIBILITY §2.4 comes from two places whose people the first version
would otherwise miss.

* **Rize, on the Black Sea coast.** Flash floods and landslides close its roads again and again: in
  September 2025 a flood in Rize and Artvin destroyed a bridge and closed roads
  ([Medyascope, 20 Sep 2025](https://medyascope.tv/2025/09/20/rize-ve-artvinde-sel-felaketi-dereler-tasti-kopru-yikildi-yollar-kapandi/)),
  and in September 2026 nine neighbourhoods and seven villages of İyidere were badly damaged
  ([Evrensel, 19 Sep 2026](https://www.evrensel.net/haber/6001140/rize-de-saganak-sel-ve-taskinlara-yol-acti-iyidere-de-9-mahalle-ve-7-koyde-buyuk-hasar-7-ev-bosaltildi)).
  The unchanged engine already runs on Rize's road network (§6). What Rize needs beyond Istanbul:
  the landslide plug-in calibrated for its valley roads (today synthetic only), and attention to
  village roads, where one closed link can cut off a whole valley.
* **Hatay, in the 2023 earthquake zone.** Around February 2026, 108,883 earthquake survivors still
  lived in 151 container cities in Hatay
  ([Hürriyet](https://hurriyet.com.tr/gundem/uc-yil-sonra-ayni-yerde-43101376)); AFAD began
  emptying and merging these sites from mid-2026
  ([Cumhuriyet](https://www.cumhuriyet.com.tr/turkiye/afad-dan-hatay-da-konteyner-kentler-icin-tahliye-karari-30-haziran-a-kadar-bosaltilacak-2496331)).
  In the March 2023 floods in the earthquake zone, the dead included people living in tents and
  container housing (§5.2). Container sites are the temporary housing the pilot adds as a facility
  kind. Hatay also has a large Arabic-speaking population: in 2022 the governor counted 429,121
  Syrians under temporary protection in the province
  ([Türkiye Gazetesi](https://www.turkiyegazetesi.com.tr/yasam/hatay-valisi-dogan-sehirdeki-suriyeli-sayisini-acikladi-871923)),
  so there the Arabic alert text, after native-speaker review, is a first need, not an option.

None of this is built or tested yet; it is where the support we have points the next step.

## 6. Transfer to other cities

| Need | What ResiRoute uses | Where it is thin, and the fallback |
|---|---|---|
| Road network | OpenStreetMap (worldwide, free), imported by the existing adapter (`network/osm.py`) | Underpass and bridge tags are sparse in many cities. The elevation model still finds sags, but tunnels must be added by a mapping sprint (for example with HOT or a local university OSM group, about 1 person-month). Missing tags mean **under-warning**: the road exists, so the "likely closed when data are missing" rule does not catch it |
| Rainfall | ECMWF open forecasts (global); EUMETSAT satellite rain inside the Meteosat disk | Outside the Meteosat disk a GPM IMERG reader is needed and not built yet (FEASIBILITY §7.1). Even without any satellite feed ResiRoute runs on the global ECMWF forecast and on local gauges or field reports, which the field-report plug-in already reads |
| Vehicles | Eight classes | Classes are data, not code (`core/vehicles.py`). A new city adds its own, such as a motorcycle ambulance or a minibus, with a depth limit from the manufacturer or the service |
| Facilities | Official lists | Where formal lists do not exist, temporary settlements and health posts can be added from OSM or HOT field mapping |
| Other hazards | One plug-in interface | Istanbul's earthquake risk is why the engine is hazard-agnostic: road blockage from collapse uses the same access and approval chain (synthetic today) |
| Effort | About 3 person-months to start with the printed decision book alone (Tier 0) and 4–7 person-months of set-up for the full engine (a GIS engineer and a hydrologist, €12,200–21,300 loaded at Turkish rates), plus the running cost of the chosen tier (FEASIBILITY §7, §7.2) | **Estimate.** The unchanged engine has run on a second city: Rize's OSM network (4,004 links), a design storm and all eight vehicle classes in about 5 minutes, almost all of it the map download ([smoke test](../validation/second-city-rize.md), not a flood map; FEASIBILITY §7). The person-month figures are not yet tested. At Turkish rates; scale with local salaries |

## 7. Cost

Costs, unit prices, maintenance and break-even are in FEASIBILITY §3, §4 and §10; the summary
figures are in the executive summary above. Every input data set has a free licence.

## 8. Limitations

* **The flood ranking has not beaten the rule of thumb** on the one real event tested (§4, Annex D).
  It cannot until İSKİ's underpass attributes replace the defaults. The post-hoc 1.3 model is
  too wet, mainly at sags: their default catchment fills the kerb storage with 4.5 mm of excess
  runoff, so a sag's status turns on a narrow band of rain, and kerb overflow onto footways is not
  modelled. Every one of the 874 underpasses is treated as pumped at 0.15 m³/s, and the Monte Carlo
  spreads are assumptions.
* **Thresholds.** The 4x2 ambulance limit is a fleet parameter: 0.20 m from the Ford Transit
  manual, 0.50 m for a Sprinter 4x2 in our own source. Its stability limit, the 0.10 m
  flowing-water rule (behind most of the demo's street gap), the fire-vehicle limit and the ARR
  passenger-vehicle velocity applied to every class are assumptions (§2). Istanbul's ambulance
  fleet mix was not found.
* **Live selection uses 3-hour totals by default,** so short bursts are under-selected. The engine
  can match 30- and 60-minute maxima too, but the demo does not feed them (Annex A.1).
* **Probabilities are conditional.** P(blocked) is the chance under the selected scenario, not a
  calibrated frequency; the decision thresholds (10 %, 5 %, 80 %, the 0.3 routing cut-off and the
  900 s stall cost) are assumptions.
* **Parameters.** Rainfall-frequency curves (illustrative, not fitted), drainage capacities, pump
  inventory, fragility curves and the congestion factors are illustrative until calibrated. Street
  water is not routed from one link to the next.
* **Transport model.** The Istanbul network has no one-way data (frozen shards), so its travel
  times are optimistic; the rain speed factor was derived on freeways; relocation is a static
  greedy plan that ignores how busy each team is, and on the demo it is at least 4.1 points of
  coverage below the best plan found (Annex A.4).
* **Facilities stay open in the model.** In October 2026 floodwater entered at least one Istanbul
  hospital. Facility status is a pilot input from 112.
* **Satellites** cannot see water in dense streets or inside underpasses.
* **Demonstration data** (network, teams, rain replay) are synthetic, and every screen says so.
* **No partner** has agreed to a pilot yet; support so far is verbal (FEASIBILITY §2.4).

## 9. What happens next, and what we ask

ResiRoute is ready for a shadow pilot that publishes nothing: 12 months after a 3–9-month
agreement phase, built on data Istanbul's institutions already hold. Funding would come from
GovTech İstanbul for phases 0–3 and an İBB service contract for the shadow phase; the bridge
finance for GovTech's pay-after-acceptance is not yet secured (FEASIBILITY §2.5). No Istanbul
partner has been contacted yet. Before submission our university's rector and Computer
Engineering department, senior staff of Rize's AFAD and provincial health directorates, and the
mayor of Altınözü (Hatay) gave positive verbal feedback and said they would support the project;
none of it is written or institutional yet (FEASIBILITY §2.4). We ask for three things
(FEASIBILITY §12):

1. **AKOM:** a 30-minute walkthrough of the online demo with a duty-shift lead, and an answer to
   one question: would AKOM file this problem on GovTech İstanbul by 30 April 2027?
2. **İSKİ and İBB Ulaşım:** the underpass inventory and read-only SCADA levels under a protocol, so
   that the flood ranking can be calibrated and tested against the rule of thumb on more than six
   points.
3. **The provincial health command centre (İl Sağlık SKKM):** the fleet mix and wading guidance,
   so that each ambulance gets its real limit instead of the conservative 0.20 m.
We are asking for that first conversation.

## 10. Use of AI tools

The hackathon allows AI tools but says AI "must not mislead or misrepresent the potential or
feasibility of your solution" ([hackathon page](https://worldengineeringday.net/hackathon/)). An AI
coding assistant was used to write and review code, to draft and edit text including this
document, and to compile and check sources. In particular, the check of the six flooded points
against their archived sources and against OpenStreetMap was done by an AI assistant at the
technical lead's request (`verified_by` in `flooded_points.geojson`; SOURCES.md).
Review of the six points by a team member: Ece İrem ŞAŞ, 2026-12-11 (ERRATA E6).
Result numbers come only from the report of the frozen run. The video contains no AI-generated
imagery, footage or voices: every screen recording comes from the working prototype.

---

# Annexes

The annexes hold the engineering detail behind the main text. Section map for readers of earlier
versions: old §3 and Appendix A → Annex B; old §4 → Annex A; old §5 → Annex B.2; old §6 and §6.1 →
Annex C; old §8 (including §8.2) → Annex D; old §9 → Annex E. The glossary is Annex F.

## Annex A. Models

Every equation and parameter is listed with its module in [METHODOLOGY.md](../METHODOLOGY.md).

### A.1 Flood: scenario library, SCS-CN runoff, ponding, Monte Carlo

**Why scenarios instead of a live rainfall-runoff model?** Free satellite rainfall (EUMETSAT H SAF
H60B/H90; the H SAF product pages returned errors when last checked, FEASIBILITY §3.2) can
underestimate short convective bursts, and no free satellite sees water inside an underpass
(DATA_AND_LIMITATIONS, "Known limits"). We therefore use rainfall to **select** a pre-computed
scenario, not to supply millimetres. Uncertainty is carried as probability.

* **Scenario axes** (`flood/scenarios.py`): 8 return periods (2, 5, 10, 25, 50, 100, 250 and 500
  years) × 3 durations (30, 60, 180 min) × drainage (pumps working / failed) × soil moisture (dry
  AMC I / wet AMC III) = **96 scenarios per spatial pattern**. The demonstration has 3 hand-set
  patterns (288 scenarios); Istanbul has the uniform pattern only (96). Design rainfall uses
  `i = a·T^b / (t + c)^d` with a 5-minute alternating-block hyetograph (`flood/rainfall.py`).
  **The IDF coefficients are illustrative, not fitted.** We checked Şen & Aksu (2021, Teknik
  Dergi), which gives Istanbul IDF curves only as figures, and Karakaş & Şen (2019, Su Kaynakları),
  whose intensities have no duration; we found no İSKİ design standard. Under the illustrative
  curve the 100-year 3-hour depth is about 87 mm, below Beykoz's 102 mm on 14 October, which is
  why the library extends to 500 years; selection reports when an observation exceeds even the top
  of the library. Operational use needs a fit to MGM standard-duration annual maxima.
* **Runoff** (`flood/hydrology.py`): SCS Curve Number, `S = 25400/CN − 254`,
  `Q = (P − 0.2S)² / (P + 0.8S)` for `P > 0.2S`, with AMC I/III conversions.
* **Storage routing in 5-minute steps** (`flood/montecarlo.py`): the hyetograph is routed through
  every link. For step `k`, the runoff is the increment of the cumulative SCS-CN runoff,
  `Q(P_k) − Q(P_{k−1})`, and the inflow is `Q_in,k = increment × A_catchment / Δt`. Underpasses and
  sags store water against their drain or pump capacity `D`:
  `S_k = max(0, S_{k−1} + (Q_in,k − D)·Δt)`, and the depth `h` follows from the largest storage
  through `V(h) = A·h + s·h²/2`. (Version 1.2 used a whole-storm balance instead, which subtracted
  the drainage over the full duration from the full runoff and could not flood a sag or a street;
  ERRATA E12.)
* **Torrent streets** (steep, next to watercourses): the peak 5-minute excess `max_k Q_in,k − D` is
  conveyed as Manning sheet flow, `n = 0.02`, `W = 7 m`, giving depth and velocity so that the
  flowing-water criteria apply.
* **Ordinary streets:** they do not pond. The peak bypass flow their inlets cannot take runs along
  the two kerbs as gutter flow, `Q = (K_u / (n·S_x))·S_L^0.5·d^(8/3)` (ODOT Hydraulics Manual 2014,
  Appendix D; `n = 0.016`, cross slope `S_x = 0.02`). Vehicles are exposed to the depth at the
  nearside wheel track, 0.75 m from the kerb (assumption): `d_kerb − S_x × 0.75 m`. Street water is
  not routed from one link to the next.
* **Corrected class defaults** (`flood/defaults.py`): the frozen Istanbul network carries flat
  sag and street defaults that cannot hold water (ERRATA E11). At model input, inlet capacity is
  set to `C·i(T, 10 min)·A` with `C = 0.9`, `T` = 2 years for inlets on grade and 10 years at sags
  (assumptions; İSKİ's design standard was not found), and a sag stores water on its carriageway
  (120 m² plus 800 m² per metre of depth). The shipped network files and their fingerprint are
  unchanged.
* **DEM correction:** a 30 m DEM cannot resolve an underpass (Copernicus GLO-30 absolute vertical
  error "< 4m (90% linear error)",
  [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)).
  Underpass geometry comes from OSM tags (`tunnel=*`, `layer<0`); bridges are burned in so that
  they do not act as false dams (`network/osm.py`).
* **Uncertainty** (`flood/montecarlo.py`, `UNCERTAINTIES`): N = 400 draws per scenario. Under
  pump failure the drainage of pumped links is 0.

  | Quantity | Distribution | Basis |
  |---|---|---|
  | Rainfall, city-wide | lognormal, median 1, σ_ln 0.15, one draw per sample | Assumption: error of the scenario or zone rainfall, the same order as the 15 % match criterion of selection |
  | Rainfall, per link | lognormal, median 1, σ_ln 0.15 | Assumption: how well a zone gauge represents a link |
  | Curve number | × U(0.92, 1.08), then the AMC adjustment | Assumption |
  | Catchment area | lognormal, median 1, σ_ln 0.30 | Assumption: class-default catchments are not derived per link |
  | Pond plan area | × U(0.8, 1.2) | Assumption |
  | Side slope (sump geometry) | × U(0.5, 1.5) | Assumption: not surveyed |
  | Drainage, city-wide (common mode) | × U(0.6, 1.1), one draw per sample | Assumption: leaf-clogged inlets in autumn, surcharged trunk sewers, pump power |
  | Drainage, per link | × U(0.8, 1.2) | Assumption |
  | Inlet blockage | Bernoulli, p = 0.2 per link; capacity × 0.5 when blocked | Factor 0.5: the 50 % clogging design factor for sag inlets (ODOT Hydraulics Manual 2014, Appendix D, Table A); p = 0.2: assumption |

  The output is `P(exceed | scenario) = (1/N) Σ 1[state_k exceeds the vehicle envelope]`: the
  chance under the selected scenario, not a calibrated frequency.
* **Live selection** (`flood/selection.py`): preparedness, watch, apply and recovery modes. The
  nearest scenario minimises the RMSE of district depths. If the observation is flagged uncertain,
  if the relative error exceeds 15 %, or if any district is under-predicted by more than 15 %, the
  next higher return period is used; if the observation exceeds the top of the library, the
  selection is reported as capped. By default the service matches 3-hour district totals
  (`duration_min = 180`, reported in the result); `select_scenario_by_duration` matches 30-, 60-
  and 180-minute maxima and keeps the most severe, so 43 mm in 30 minutes selects a 30-minute
  scenario instead of the 2-year 3-hour storm. **Limit:** the demo feeds 3-hour totals only (§8).
* **Run time.** One Monte Carlo run on the Istanbul network (51,865 links, N = 400, 36 five-minute
  steps) takes 16–19 s on a laptop; the lumped 1.2 model took about 6.5 s. The library is computed
  before the event.

### A.2 Vehicle-class passability

Eight vehicle classes (`core/vehicles.py`): passenger car, large car, large SUV, 4x2 ambulance
(`ambulance_2x4`), 4x4 ambulance (`ambulance_4x4`), fire/high-water, bus, pedestrian. Each class
has a wading limit (stall; manufacturer) or a stability limit (float or slide; ARR), or both, and
the ARR rule in flowing water: `d ≤ d_still`, `d·v ≤ DV` and `v ≤ 3.0 m/s` (§2 table). The
0.10 m flow-hazard floor is applied in the engine, as in the preregistered test. Values that are
our interpretation or a conservative assumption carry `assumption=True` in code (4x2 ambulance
stability, 4x4 ambulance and fire flow rules, fire depth, bus, pedestrian).

| Status | Condition |
|---|---|
| Closed | `P ≥ 0.80` |
| Likely closed | `p_t ≤ P < 0.80`, **or data missing or stale**; `p_t` = 0.10 for civilian classes, 0.05 for emergency classes |
| No known obstruction | `P < p_t` **and** data current |

Why 0.10: `P` is counted from the Monte Carlo sample, so `P < 0.10` means fewer than 10 % of the
samples exceed the vehicle's limit, i.e. the P90 depth does not exceed it. A link whose P90 depth is
above the vehicle limit can therefore never be shown as "no known obstruction". Emergency classes
use the stricter 0.05 because a stalled ambulance also costs a patient's time (assumption). Status
is set in one function, `core/status.classify_status`, and tested.

**Routing** (`engine/routing.py`). The graphs are directed: a link tagged `oneway` in OSM gives one
arc, any other link two. The shipped Istanbul network has no direction data (frozen), so its graph
is undirected and its travel times are optimistic. Storm-time speeds combine two documented
reductions: the depth-disruption function of Pregnolato et al. (2017),
`v(w) = 0.0009 w² − 0.5529 w + 86.9448` (w in mm, v in km/h) on the median sampled depth, rescaled
so that each class reaches zero at its own still-water limit (`core/speed.py`); and the FHWA rain
factor on free-flow speed, 0.98 at the onset of rain falling to 0.94 at 1.6 cm/h (derived on
freeways and applied to every road class, a limitation). A storm congestion factor multiplies all
travel times (default 1.0; no Istanbul source). Civilian graphs remove closed links and penalise
likely-closed links (`t × 4 + 180 s`). Emergency graphs never use a link with `P ≥ 0.3`; below
that, the expected stall delay `P × 900 s` is added to the travel time (both values are
assumptions; on the demo, coverage did not change for cut-offs 0.05–0.8 and stall costs
0–1,800 s). A link with unknown `P` keeps the status penalty. Each route carries its reliability,
`Π (1 − P)` over its links, a lower bound because blockages on neighbouring links are positively
correlated. Independent mechanisms combine as `P_block = 1 − (1 − P_exceed) · Π_i (1 − p_i)`
(`engine/passability.py`).

### A.3 Critical access and equity

`C = Σ w_i · 1[t_i ≤ T] / Σ w_i`, with `T = 8 min` for ambulance and `10 min` for fire (planning
targets, not Turkish standards). `w_i` counts people (§5.1). `t_i` is the fastest arrival of any
team of that service **on that team's own vehicle-class graph** (`access/coverage.py`).

**Expected coverage** (`access/expected.py`) keeps the probability to the end: coverage is
evaluated in each of 100 Monte Carlo draws (default) of the network state. Two values are
reported: *expected coverage if teams re-route* (they know every closure in the draw) and
*expected coverage if teams keep the planned route* (the route chosen on the risk-rule graph must
stay passable and on time). Links without flood data stay dry in the draws; other hazards are
drawn independently. On the demo storm the two are 30.9 % and 26.5 % (synthetic). They are not
bounds on the deterministic 33.1 %, which lies above both because the status-based graph routes
emergency vehicles through every link with P < 0.3; the deterministic figure is the optimistic
one.

Equity of the access loss across districts is measured with the Gini coefficient
(`access/equity.py`): 0.41 for ambulances on the demo storm, with Beykoz the most affected district
(coverage 80 percentage points lower than on the dry network; synthetic).

### A.4 Team relocation: constrained maximal covering

Greedy maximal covering (`access/relocation.py`): at each step, apply the single (team, staging
point) move with the largest coverage gain, subject to:

1. every district that had a team keeps one;
2. at most `M_max` moves per service (default 3), each team moves at most once;
3. the staging point is reachable for that team's vehicle class within 20 min
   (`MAX_REPOSITION_TIME_S`, an assumption: a team on the road for longer is out of service for
   too long);
4. a move must add at least one percentage point of weighted coverage (`MIN_MOVE_GAIN`), so that
   an operator is not asked to approve a negligible gain.

On the demo storm this gives two ambulance moves (T-UMR-2, 4x4, within Ümraniye, 5.8 min,
+9.1 points; T-USK-1, 4x2, within Üsküdar, 9.3 min, +8.4 points) and no fire move (synthetic).
Before the 20-minute cap a third move sent a 4x2 from Ümraniye into flooded Beykoz (25.7 min,
+1.1 points); the cap removes it. The plan is static: it ignores how busy each team is and the
coverage lost while a team is on the move.

The plan is re-run with each facility kind's weight × {0.5, 1.5}, with five seeded random
perturbations of every demand point's weight (each × U(0.5, 1.5)), and with the time threshold
× {0.8, 1.2}. A kind-level run that cannot change the plan by construction (when only one kind
carries weight, as with the Istanbul hospitals) is skipped and listed. The report gives the share
of identical plans, first-move stability and mean Jaccard similarity over the informative runs.
On the demo, residential cells hold about 98 % of the weight, so halving or raising a facility
kind's weight barely changes the objective: those 16 runs are identical almost by construction
and are reported separately from the 7 random-weight and threshold runs.

**Counterfactual plans for the forecast test** (`access/counterfactual.py`). Test B scores five
plans on the same reference state: no moves, 20 seeded random feasible plans, a plan made on the
dry network, the plan made on the forecast, and the plan made on the reference state itself. The
value of the forecast is `(forecast − dry) / (hindcast − dry)`: 1 means the forecast recovered
everything perfect flood information adds to a flood-blind plan.

*Trade-off.* Greedy selection is not guaranteed optimal, and our own test B shows it: on the
25-year replay the greedy plan made with full knowledge of the flood reaches 67.6 %, while the
forecast plan, another feasible plan, reaches 71.7 % on the same state. The greedy gap is
therefore at least 4.1 points of coverage on the 168-node demo, and the "value of the forecast"
(1.18) is above 1 only because the denominator is a greedy plan. We keep greedy because it re-runs
in milliseconds and every step can be explained to an operator ("this move adds X points of
coverage"). An exact check (full enumeration of feasible 3-move plans on the demo, a MILP at city
scale) is the next step; until then the gap is a stated limitation.

### A.5 Corridors and closures

`decision/recommendations.py`:

* **Emergency corridor:** closed or likely closed for cars, but with no known obstruction for at
  least one emergency class.
* **Safety closure:** car status closed or likely closed; closed links first, then by `P_block`,
  links without flood data last.
* **Corridor-priority closure:** links ranked by the emergency coverage gained if civilian traffic
  were removed; a closure is proposed only if it adds at least one point (`MIN_MOVE_GAIN`), because
  every closure costs drivers. The civilian congestion factor 1.8 is an assumption. On networks with more than 2,000 links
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
Landslide (NASA LHASA)      Person-weighted coverage, Gini                                 Printed decision book
Earthquake (AFAD)           Constrained relocation
Field reports (112, crews)  Corridors, closures
Post-event (GFM, OPERA)
```

Column 1 lists the data sources each plug-in is designed to read. Parsers exist for NASA FIRMS
CSV, AFAD event JSON and field-report JSON (`hazards/adapters.py`), and every other input is read
from files. One live source is connected as an optional view: the ECMWF hourly rain forecast for
the Istanbul gauges, read from Open-Meteo in the dashboard (on request) or by
`resiroute live-forecast` (`feeds/open_meteo.py`), labelled simulated and not used by any
recommendation. The other live connectors are pilot phase 3.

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
        RAIN["Rainfall: EUMETSAT H SAF H60B/H90,<br/>ECMWF open forecast<br/>(files; ECMWF also as an optional live view;<br/>operational connectors: pilot phase 3)"]
        NET["Road network: OpenStreetMap<br/>network/osm.py"]
        INV["Underpass, drainage and pump attributes<br/>(defaults until İSKİ/İBB inventories)"]
        FAC["Facilities, teams, staging points"]
        OTH["Other hazards: NASA FIRMS CSV, AFAD JSON<br/>(file parsers), NASA LHASA, field reports"]
    end
    subgraph PRE["Before the event"]
        LIB["Scenario library, 96 scenarios per pattern<br/>flood/scenarios.py, flood/rainfall.py"]
    end
    subgraph HAZ["Hazard model: plug-ins, HazardPlugin.assess"]
        SEL["Scenario selection, step up one<br/>return period under uncertainty<br/>flood/selection.py"]
        FLOOD["FloodPlugin: SCS-CN runoff, 5-minute<br/>storage routing, Monte Carlo depths, N = 400<br/>flood/hydrology.py, flood/montecarlo.py"]
        PLUG["Wildfire, landslide, earthquake,<br/>field-report plug-ins<br/>hazards/"]
    end
    subgraph ENG["Passability and access"]
        PASS["assess_passability: P(blocked) and status<br/>per link and vehicle class (8)<br/>engine/passability.py, core/status.py"]
        GRAPH["vehicle_graph: one directed routing graph per class<br/>engine/routing.py"]
        COV["Person-weighted and expected coverage, Gini<br/>access/coverage.py, access/expected.py, access/equity.py"]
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
| Public alert (draft for the authority) | OASIS CAP 1.2, one `info` block per language | `dissemination/cap.py` | Only from an approved public-alert recommendation and its approved closures; default `status = Exercise`, an example sender address, the sender name "ResiRoute exercise message (not an official agency)" and a headline that starts with "EXERCISE:" ("TATBİKAT:" in Turkish). Lifecycle Alert, Update, All clear (Update with `responseType` AllClear) and Cancel, the last three referencing the earlier message; `sent` is the approval time in Turkish local time, `expires` 6 hours later by default. The note names the approving role and decision ("Approved by <role> (exercise role; decision R…)"), never the operator. The area polygon is the hull of the district's network nodes (an approximation, not the official boundary) |
| Road closures for drivers | Waze CIFS (JSON and XML) | `dissemination/waze.py` | Approved closures only; each description starts with "TATBİKAT / EXERCISE (ResiRoute)" |
| Layers for institutions | GeoJSON with status, P(block), depth P50/P90, drivers | `dissemination/geojson.py` | Provenance label on every feature collection |
| Outage mode | SMS ≤ 160 GSM-7 characters | `dissemination/sms.py` | Approved items only. The public text starts with an exercise marker, names no agency, gives the time in Turkish local time, the validity (6 hours by default) and the approved closed roads by name, advises not to enter water by car or on foot (after the US National Weather Service "Turn Around Don't Drown") and gives no transit advice. Districts that do not fit give way to "+N ilce". The team text names the vehicle class and the destination by street, junction or landmark, never by an engine id alone, and carries the approval time and "3 sa gecerli" (valid 3 hours) |
| Decision book | PDF, 28 scenarios on 50 pages by default, opening with the B1 watch list: `north_convective` at all eight return periods, the other patterns at 10, 50 and 100 years, both pump states, ordered so that the next page is the step-up; page 1 holds the paper depth ladder and a table of 180-minute district totals | `dissemination/decision_book.py` | Works offline once printed; its SMS draft is worded exactly as the public SMS sent after approval |

**Roles** (`decision/roles.py`). Seven roles: İl Sağlık SKKM (112) approves ambulance moves, İBB
İtfaiye fire-crew moves, Emniyet or İBB Ulaşım closures, corridors and reopenings on city roads,
KGM those on motorways and trunk roads (none in the demo), Valilik / AFAD the public alert; AKOM
coordinates and approves nothing. A role that is not competent is blocked in the browser and
refused by the API with HTTP 403, and the role is written to the decision log. *Limit:* the role
is chosen by the operator and is optional in the API; per-user sign-on must fix both in the pilot
(SECURITY.md).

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
| Pre-computed scenario library + selection | Live 2-D hydrodynamic model | The event-time chain takes about a second on the demo (one Istanbul Monte Carlo run: 16–19 s; the city-scale chain is not yet measured); free satellite rainfall is too coarse to drive a hydraulic model; the library also feeds the printed book | Cannot represent a storm unlike any scenario; selection error is a model error |
| Probabilities and three status classes | Binary flood map | Shows uncertainty honestly; "never safe" rule | Operators must learn to read probabilities |
| Low-point (underpass, sag, torrent) hydrology | Full drainage-network model | Needs only inventory data the city holds; low points are where vehicles get trapped | Streets carry kerb gutter flow, but water is not routed from one link to the next and blocked drains are not represented |
| Per-class graphs (8) | One graph with a single threshold | The core idea of the project | 8× routing work (milliseconds on the demo; OSRM/pgRouting profiles at city scale) |
| Greedy relocation with explicit constraints | Exact MILP | Fast, explainable, re-runs in sensitivity analysis | Not optimal: at least 4.1 points below the best plan found on the demo (Annex A.4) |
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
| **ResiRoute** | Per-link, per-class P(blocked) from a scenario library; coverage loss and team moves; approved outputs only | **Yes**, 8 classes | **Yes**, Monte Carlo `P_exceed`, depth P50/P90 | **Yes**, person-weighted coverage (expected over the Monte Carlo draws) and constrained relocation | **Yes**, named operator, `require_approved`, SHA-256 chain | **Partly**: laptop without internet; printed book and SMS | Code MIT; data €0 |

### C.2 Prior research

The tools above are products. The research literature has done much of ResiRoute's analysis
before, and we build on it:

| Work | What it does | What ResiRoute adds |
|---|---|---|
| Yin, Yu, Yin, Liu and He (2016), *J. Hydrology* 537, 138–145 | 2-D pluvial flood model of central Shanghai with a depth-dependent road disruption measure over ensemble design storms | Vehicle-class limits instead of one road threshold; a decision chain on top of the flood map |
| Coles, Yu, Wilby, Green and Herring (2017), *J. Hydrology* 546, 419–436 | Flood inundation modelling coupled with ambulance and fire service areas in York; care homes and sheltered housing beyond the 8-minute target | Person-weighted coverage, team moves and closures proposed to a named officer |
| Green, Yu, Pattison, Wilby et al. (2017), *NHESS* 17, 1–16 | City-scale accessibility of emergency responders in Leicester against the 8- and 10-minute targets under 20-, 100- and 1,000-year floods | The same targets with probabilistic blockage per vehicle class and a pre-computed scenario library for live selection |
| Pregnolato, Ford, Wilkinson and Dawson (2017), *Transp. Res. D* 55, 67–81 | Depth–disruption function: vehicle speed as a function of standing-water depth | Used as is for storm speeds (Annex A.2) |
| Arrighi, Pregnolato, Dawson and Castelli (2019), *Sci. Total Environ.* 654, 1010–1022 | Flood hydraulics, transport accessibility and human safety in Florence, using the Civil Protection reference scenario | Operational use during the event, with approval and outputs for crews, drivers and the alert authority |
| ARR Project 10 (Shand et al. 2011) | Vehicle and pedestrian stability limits in flood flows | Used as is for the stability envelopes (§2) |
| Daskin (1983), *Transp. Sci.* 17, 48–70 (MEXCLP) | Maximum expected covering location: coverage when ambulances may be busy | Not yet: our relocation ignores busy fractions (Annex A.4) |
| Gendreau, Laporte and Semet (2001), *Parallel Computing* 27, 1641–1653 (DDSM) | Real-time ambulance relocation with pre-computed redeployment scenarios | Not yet: our relocation is static greedy; their method is the benchmark for an exact or dynamic version |

**What is new**, then, is not any single model. It is the combination: passability by vehicle class
with a probability of blockage, person-weighted emergency coverage and team moves computed on each
vehicle's own network, every output held until a named officer of the competent body approves
it, outputs in the formats crews, drivers and alert authorities already use, and a preregistered
test on a real event published with its negative result. ResiRoute does not replace the tools in
C.1. It feeds Waze for Cities, can take sensor levels such as İSKİ's as a field-report source, and
leaves public warnings to the alert authority.

## Annex D. Validation in full

> **How to read this annex.** Values are labelled **measured**, **simulated**, **synthetic** or
> **assumed**, as in the software (`resiroute.provenance`). Measured-test numbers come from
> `docs/validation/istanbul-oct2026.json`, the report of the frozen run (preregistration SHA-256
> 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b), mostly written by
> `scripts/fill_results.py`. Any later rerun is a post-hoc analysis, not preregistered, and is
> reported in a separate file: D.3 summarises it in a separate, labelled block.

### D.1 Synthetic tests (what exists today)

`resiroute validate` runs tests A–E on the **synthetic** demonstration network (296 links) and a
**synthetic** rainfall replay ([VALIDATION.md](../VALIDATION.md)). Values from the 1.3 code; the
1.2 values are given where they changed.

* **A, ranking:** recall@20 = 44 % (7/16; 1.2: 50 %), with every miss explained: 3 underpasses
  and 3 sags below the cut-off, and 3 ordinary streets that are not modelled low points (local
  drain blockage). With routed storage the steep torrent streets take nine of the 20 top places.
* **B, plan from a synthetic forecast, scored on the synthetic replay (model consistency):** the
  forecast selects the 10-year scenario (nearest match 5-year, stepped up under uncertainty); its
  three ambulance moves are scored on the matched 25-year replay (flood only). Coverage on the
  replay:

  | Plan | Coverage |
  |---|---|
  | No moves | 38.9 % |
  | 20 seeded random plans (mean; range 35.9–61.2 %) | 46.6 % |
  | Plan made on the dry network (no flood information) | 45.4 % |
  | **Plan made from the forecast** | **71.7 %** |
  | Plan made on the replay itself (perfect information, greedy) | 67.6 % |

  The forecast plan protects 32.8 points of coverage. The value of the forecast,
  `(forecast − dry) / (hindcast − dry)`, is 1.18; it is above 1 because the greedy planner is not
  optimal: the greedy gap is at least 4.1 points (Annex A.4). (1.2 reported 78.5 % → 100 % with no
  counterfactual.)

  **The same test on the dashboard storm** (50-year scenario with field reports, the storm of the
  headline): no moves 33.1 %, random plans 35.6 % (28.6–42.3 %), flood-blind plan 38.9 %, forecast
  plan 50.6 %, plan made on the storm itself 50.5 % (value of the forecast 1.01). The two
  flood-aware plans tie; the forecast plan's advantage is that it is carried out before the roads
  close. Both forecasts in this test are synthetic and share the event's spatial pattern.
* **C, sensitivity to the OSM tunnel/bridge correction:** recall@20 44 % with the correction, 56 %
  without (1.2: 50 % and 44 %). The result now favours no correction, and we report it as a
  sensitivity run, not as a benefit: without the correction two underpasses that did not flood
  spread over four DEM cells and leave the top 20, and two flooded sags enter it at ranks 18 and
  20. The difference is two links at the cut-off.
* **D, stability:** identical plan in 2 of the 7 runs that can change it (random weights 2 of 5,
  thresholds 0 of 2). The 16 facility-kind runs are all identical, but almost by construction:
  facility kinds hold about 2 % of the demo weight. Over all 23 runs: identical 78 %, first move
  stable 87 %, mean Jaccard 0.86 (1.2: 88 % identical, from one-at-a-time runs only).
* **E, transfer:** a wildfire scenario runs through the same engine: 1 link closed and 26 likely
  closed for cars, 2 team moves, 0.02 s on a laptop.

The dashboard storm steps the synthetic replay up to the 50-year scenario and adds field reports.
Its ambulance coverage reads 83.0 % on the dry network, 33.1 % during the storm and 50.5 % after
two moves (1.2: 86.6 % → 76.2 % → 100 %); fire coverage 87.5 % → 81.5 %, with no fire move
proposed because none adds a full point. What got worse, and why: the routed hydraulics put the
storm's peak on the roads instead of averaging it over the whole storm, so the steep torrent
streets of Beykoz carry 3.1 m/s, above the ARR limiting velocity for passenger vehicles; emergency
vehicles no longer route through links likely to stop them; and coverage counts people instead of
facility points. Beykoz (8.9 % during the storm) and Çekmeköy (17.7 %) are largely cut off; after
the two moves they reach 25.3 % and 44.9 %. **These figures show that the method and its tests
run end to end. They are not a skill score for Istanbul.**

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
| Flooded road points: 6 (IST01–IST03 underpasses; IST04, IST05, IST07 streets) | reported (official statements and news); IST05 is a pedestrian incident. Each checked against an archived source by an AI assistant at the technical lead's request (`verified_by`; §10) and reviewed by Ece İrem ŞAŞ on 2026-12-11 | `flooded_points.geojson` |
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

### D.3 Post-hoc rerun with the 1.3 model (after the frozen run, not preregistered)

> **Post-hoc, after the frozen run, not preregistered.** Same frozen inputs (network fingerprint
> and input SHA-256 verified) and the same preregistered settings; new model code from the 1.3
> round (Annex A). No parameter was fitted to the flooded points, and the result is published
> whatever it shows; but the 1.3 sag and street defaults were chosen after the frozen outcome was
> known, and we cannot exclude that this knowledge shaped them. The frozen run in D.2 remains the
> result of record. Source: `docs/validation/istanbul-oct2026-posthoc.{md,json}` (written by
> `scripts/posthoc_istanbul.py`, code commit a71b778, with the 20-minute move cap and the one-point
> closure rule; 268 s for the whole analysis, tests A–D).

| Metric | Frozen (1.2.0) | Post-hoc (1.3) | B0 random (post-hoc) | B1 underpass + rain (post-hoc) |
|---|---|---|---|---|
| recall top 20 | 17 % | 0 % | 1 % | 0 % |
| recall top 50 | 17 % | 0 % | 2 % | 0 % |
| recall top 100 | 17 % | 0 % | 4 % | 17 % |
| **recall top 1 % (hypotheses)** | 17 % | 17 % | 21 % | 33 % |
| recall top 5 % (descriptive) | 33 % | 83 % | 67 % | 67 % |
| Primary (vs B0, top 1 %): one-sided p | 0.763, not supported | 0.763, not supported | | |
| Secondary (vs B1, top 1 %): one-sided p | 1.000, not supported | 1.000, not supported | | |
| Median first-hit rank, model / B1 | 3,708 / 1,823 | 1,568 / 1,823 (p = 0.375) | | |
| IST02 İncirli, first candidate rank | 9 | 127 | | |
| Links with P > 0 | 241 | 6,342 | | |
| Links with P ≥ 0.5 | 7 | 964 | | |
| Top-1 % links with P = 0 | 278 | 0 | | |
| Test B coverage, no moves → moves | 96.6 % → 98.3 % | 92.4 % → 92.4 % (no move proposed) | | |
| Test C recall@20, with / without correction | 17 % / 0 % | 0 % / 0 % | | |
| Test D identical share | 50 % (4 runs) | 57 % (7 informative runs) | | |

**Reading, without spin.**

* **The hypotheses are still not supported.** Top-1 % recall is unchanged at 17 %, below the
  random expectation (21 %) and the engineer's rule (33 %).
* **The one early hit is gone.** recall@20 falls from 17 % to 0 %: İncirli's first candidate link
  moves from rank 9 to 127. recall@50 and @100 are also 0 % (B1 reaches 17 % at 100).
* **Top 5 % rose to 83 % (5 of 6 points).** This is descriptive only, not a preregistered
  endpoint, and we do not present it as a success: a model that marks many links wet will catch
  more points in a wide cut-off.
* **The model is now too wet.** 6,342 links have some chance of stopping a car (frozen: 241) and
  964 have P ≥ 0.5 (frozen: 7): 686 sags, 252 underpasses and 26 torrents. Every one of the 4,061
  sags has P > 0. The main cause is the 1.3 sag default: a 16,000 m² catchment drains into a pond
  of `V(h) = 120 h + 400 h²`, which reaches car depth (0.30 m, 72 m³) with 4.5 mm of excess runoff,
  and kerb overflow onto footways is not modelled. A sag's status therefore turns on whether the
  rain crosses a narrow band, not on a measured property. The uniform underpass default (all 874
  pumped at 0.15 m³/s) adds the rest; the Monte Carlo spreads are assumptions. The top 1 % is 304
  sags, 212 underpasses and 3 torrent links, and no top-1 % link has P = 0 any more. The fix is
  data (İSKİ's inventory, catchments from flow accumulation) and a kerb-overflow cap, not further
  tuning.
* **Test B: no move worth proposing.** With synthetic teams at OSM hospitals, no move adds a full
  point of coverage, so the forecast, dry and hindcast plans are all empty (92.4 % → 92.4 %);
  20 random plans average 92.2 % (91.2–92.9 %), and the value of the forecast is undefined. The
  frozen +1.7 points came from repositioning unoptimised synthetic teams, not from the flood
  forecast.
* **Test C:** recall@20 is 0 % with and without the correction, so the frozen run's evidence for
  the correction (17 % against 0 %) does not survive the model change.
* **Test D:** 7 informative runs (the two hospital-only weight runs are skipped because they
  cannot change the plan); identical plan in 57 % (random weights 2 of 5, thresholds 2 of 2),
  mean Jaccard 0.57. The base plan has no move, so "identical" means "also no move", and the
  reported first-move stability of 100 % is a convention for an empty plan, not evidence of
  stability.
* **Run time:** one Monte Carlo run on Istanbul takes 16–19 s (N = 400, 36 steps); the whole
  post-hoc analysis 268 s.

## Annex E. Prototype: what a juror can run

| Prototype element | How to see it |
|---|---|
| Online dashboard, no installation | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> (English; serverless snapshot computed by the real engine) |
| Six-minute guided tour | [JURY_GUIDE.md](../JURY_GUIDE.md) |
| Full engine, API and all 288 demonstration scenarios | `pip install -e ".[dev]"` then `resiroute serve` |
| Synthetic validation | `resiroute validate` |
| Measured validation, frozen run of record (about 105 s in our runs before the freeze; one machine; not logged in an artefact) | `python -m resiroute.validation.measured --out docs/validation` (tag v1.2.0) |
| Post-hoc rerun with the 1.3 model (not preregistered; 268 s in our run) | `python scripts/posthoc_istanbul.py` (writes `docs/validation/istanbul-oct2026-posthoc.*`) |
| Test suite | `pytest`, CI on Python 3.11–3.13 |

## Annex F. Glossary

**Road segment (link):** a piece of road between two junctions; Istanbul's modelled network has
51,865 of them.

**P(blocked):** the estimated chance that a road segment is impassable for one vehicle type.

**Likely closed:** the label for a road with a chance of being blocked of 10 % or more (5 % for
emergency vehicles) but below 80 %, *or* with missing or out-of-date data. ResiRoute never calls
a road "safe".

**Coverage:** the share of people, weighted by their expected need for an ambulance, at
facilities and in residential areas that an ambulance can reach within 8 minutes (fire: 10
minutes).

**Expected coverage:** coverage averaged over 100 Monte Carlo draws of the flooded network, once
if teams re-route around the closures they meet and once if they keep the planned route.

**Day-ahead plan / plan made during the storm:** team moves computed from the forecast the day
before, or from the flood state once the storm is under way.

**A random guess (B0):** the result you would expect from flagging roads at random.

**The engineer's rule (B1):** no model at all; check the underpasses where the most rain fell.

**The roads flagged first (top 1 %):** the 519 road segments the model ranks highest.

**Preregistered:** the test, its data and its pass mark were fixed and published before the
result was known.

**Measured / simulated / synthetic / assumed:** every number carries one of these labels.
Measured comes from an instrument or an official count; simulated from a model; synthetic
values are invented for the demonstration; assumed values are our estimates.

**Shadow pilot:** the city runs ResiRoute next to its normal work, but nothing it produces is
sent to anyone.

**CAP:** the international standard format for public alerts (OASIS CAP 1.2).

**Tamper-evident decision log:** each entry carries a fingerprint of the one before it, so a
later edit is detectable.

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
* Ford Transit 2015 owner's manual, water wading ("maximum depth of 8 inches (200 millimeters)", "at a maximum speed of 6 mph (10 km/h)", "in an emergency only"; "take extra care when driving through flowing water"; accessed 2026-12-10): <https://www.manualsdir.com/manuals/601992/ford-2015-transit-v1.html?page=177>
* Smith G. P., Modra B. D., Tucker T. A., Cox R. J. (2017), *Vehicle Stability Testing for Flood Flows*, WRL Technical Report 2017/07, Table 2-1 (after Shand et al. 2011), as recorded in `core/vehicles.py`: <https://www.unsw.edu.au/content/dam/pdfs/engineering/civil-environmental/water-research-laboratory/publications/WRL-TR2017-07-Vehicle-Stability-Testing-for-Flood-Flows.pdf>
* 4x4 ambulance: Mercedes-Benz Sprinter 4x4 press release (2013 model, fording depth 610 mm; "Sprinter 4x2: 500 mm"), read in a reposted copy (accessed 2026-12-10), as recorded in `core/vehicles.py`: <https://forums.mbclub.co.uk/threads/sprinter-4x4-press-release.163367/>. Fire / high-water vehicle 0.76 m: assumption; context only, Mercedes-Benz Atego fording option "up to 800 mm": <https://special.mercedes-benz-trucks.com/en/atego.html>. Both to be confirmed with 112 and İBB İtfaiye in pilot phase 1
* ODOT Hydraulics Manual (2014), Appendix D (gutter flow, inlet clogging factor), as recorded in `flood/hydrology.py` and `flood/montecarlo.py`: <https://www.oregon.gov/odot/hydraulics/Docs_Hydraulics_Manual/Hydraulics-13-D.pdf>
* Şen Z., Aksu H. (2021), Teknik Dergi 32(1), Istanbul standard-duration rainfall maxima: <https://dergipark.org.tr/en/pub/tekderg/article/647558>
* Tokuda Y. et al. (2010), ambulance use by age in Tokyo, *Journal of Epidemiology* 20(6), 468–472, Table 1 (as recorded in `network/model.py`)
* FHWA, *Empirical Studies on Traffic Flow in Inclement Weather*, Figure ES.3 (as recorded in `engine/routing.py`)
* Yin J., Yu D., Yin Z., Liu M., He Q. (2016), Evaluating the impact and risk of pluvial flash flood on intra-urban road network: a case study in the city center of Shanghai, China, *Journal of Hydrology* 537, 138–145, doi:10.1016/j.jhydrol.2016.03.037
* Coles D., Yu D., Wilby R. L., Green D., Herring Z. (2017), Beyond "flood hotspots": modelling emergency service accessibility during flooding in York, UK, *Journal of Hydrology* 546, 419–436
* Green D., Yu D., Pattison I., Wilby R. et al. (2017), City-scale accessibility of emergency responders operating during flood events, *Natural Hazards and Earth System Sciences* 17, 1–16, doi:10.5194/nhess-17-1-2017
* Pregnolato M., Ford A., Wilkinson S. M., Dawson R. J. (2017), The impact of flooding on road transport: a depth-disruption function, *Transportation Research Part D* 55, 67–81, doi:10.1016/j.trd.2017.06.020
* Arrighi C., Pregnolato M., Dawson R. J., Castelli F. (2019), Preparedness against mobility disruption by floods, *Science of the Total Environment* 654, 1010–1022, doi:10.1016/j.scitotenv.2018.11.191
* Daskin M. S. (1983), A maximum expected covering location model: formulation, properties and heuristic solution, *Transportation Science* 17(1), 48–70, doi:10.1287/trsc.17.1.48
* Gendreau M., Laporte G., Semet F. (2001), A dynamic model and parallel tabu search heuristic for real-time ambulance relocation, *Parallel Computing* 27(12), 1641–1653, doi:10.1016/S0167-8191(01)00103-X
* Nemhauser G. L., Wolsey L. A., Fisher M. L. (1978), *Mathematical Programming* 14, 265–294.
* OASIS CAP 1.2: <https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.html>
* Waze CIFS: <https://developers.google.com/waze/data-feed/road-closure-information>
* Ankara underpass sensors, planned (Sözcü, 8 Dec 2023): <https://www.sozcu.com.tr/ankara-da-alt-gecitlerde-yeni-onlem-su-baskinini-onceden-algilayan-sistem-kurulacak-p6296>
