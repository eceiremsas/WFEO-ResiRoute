# ResiRoute: brief for the jury

**WFEO Hackathon 2027, Challenge 4: Resilient Urban and Territorial Transport Systems.**
Team: Rümeyda SÜRMELİ (team leader), Ece İrem ŞAŞ (project coordinator), Beyzanur YAVUZ (technical lead), Rümeysa Esilay SARI and Muratcan AYKAN, Computer Engineering undergraduates at Recep Tayyip Erdoğan University (Rize, Türkiye).
Live demo, no installation: <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> ·
Code (MIT): <https://github.com/eceiremsas/WFEO-ResiRoute>

![A synthetic sag in Beykoz (demo data) with a simulated median depth of 0.19 m: likely closed for the 4x2 ambulance (P 0.46) and the car (P 0.23), no known obstruction for a large SUV (P 0.03)](../assets/banner.png)

## The night of 14 October 2026

Istanbul had its heaviest rain in 41 years. In Beykoz the gauge measured about four times the
average October total. Underpasses filled and cars were swept away on the Şile road. Two people
died that night, both on foot: a 14-year-old boy electrocuted after stepping into a puddle in Balat, and a
34-year-old pedestrian who slipped in flood water in Ayazağa. By 19 October the governor's office
counted six deaths in Istanbul, as people swept away in Ayazağa were found. A woman driver in the Turgut Özal underpass
was rescued with the help of an excavator. In 14 hours, 2,518 calls reached AFAD and 112, and 47
people were trapped. Insurers reserved about €31 M for Istanbul claims.
*(Sources: İBB AKOM; Al Jazeera and Gazete Oksijen, 15 Oct 2026; Gazete Oksijen, 19 Oct 2026 (toll); AA via Foreks and Gazete
Oksijen. Full list: Technical Design §1.)*

## The problem: water closes roads by vehicle

On such a night a dispatcher has one question: *which roads can my ambulance still use?* The maps
in use do not answer it. A Ford Transit panel-van ambulance may wade 20 cm of still water (owner's
manual); a large SUV stays stable in 50 cm (Australian Rainfall and Runoff). The same road can be
open to a civilian SUV and closed to the ambulance. The limit depends on the fleet: a Mercedes
Sprinter 4x2 is rated 50 cm, so each city sets it for its own vans. The navigation and disaster
tools we reviewed do not document a distinction by vehicle.

## What ResiRoute does

Free, open-source software for a city's disaster coordination centre (AKOM in Istanbul):

1. **Sees the roads by vehicle.** For every road and each of eight vehicle classes (three car
   sizes, 4x2 and 4x4 ambulance, fire engine, bus, pedestrian) it estimates the chance that the road is
   impassable. It never calls a road "safe"; missing data means "likely closed".
2. **Sees who loses care.** It counts the people an ambulance can no longer reach within
   8 minutes, with extra weight for care-home residents, dialysis patients, people in disability
   group homes and women in labour. On the demo network most weight sits with ordinary residents,
   so the facility weights matter most where facilities are dense; the pilot sets them with 112.
3. **Proposes a plan, ideally the day before.** A few ambulance moves (at most three per service,
   each adding at least one point of coverage and taking at most 20 minutes) and road closures,
   computed from the day-ahead forecast and updated as the rain arrives.
4. **Waits for the right person.** Each group of proposals names the body that decides it: the
   governorship and AFAD for the public alert, the police with İBB's transport department for
   closures (the highways directorate on its own roads), the provincial health command centre for
   ambulances, the fire brigade for fire crews; AKOM coordinates and approves nothing. A named
   officer approves or rejects each item; a role that is not competent is blocked (the role is
   self-asserted until a pilot adds sign-on). Before a public alert, the officer sees exactly what each channel will send
   and must type CONFIRM. The software refuses to send anything not approved, and every decision
   goes into a tamper-evident log. Public outputs name the approving role and the decision ID,
   never the person.
5. **Sends through channels that already exist.** Crew SMS, a Waze closure feed, and a draft
   public alert in the international CAP format for the alert authority to send. The public SMS
   gives the time, a 6-hour validity, the closed roads by name and one rule: do not enter flood
   water by car or on foot. A printed decision book keeps it working in a power cut.

## What we can prove, and what we learned

**On demonstration data (synthetic), flood-aware planning protects access.** In the 50-year demo
storm, 15 roads are open to a large SUV but likely closed to the 4x2 ambulance at the same 10 %
threshold (27 with the stricter 5 % threshold for emergency vehicles). The share of people an
ambulance reaches within 8 minutes falls from 83.0 % to 33.1 % (30.9 % if teams re-route, 26.5 % if they
keep the planned route, averaged over 100 simulated floods). Two moves proposed during the storm bring it back to 50.5 %. On the same storm,
a plan made the day before from a synthetic forecast reaches 50.6 %, as good as the plan made
during the storm, against 38.9 % for a plan that ignores the flood and 35.6 % for random moves. Its
advantage is timing: the teams move before the roads close. The district labelled Beykoz stays
largely cut off by steep roads where the water flows at 3.1 m/s, above the 3.0 m/s limit for
passenger vehicles that we also apply to emergency vehicles.

**The core does not depend on our flood model.** The vehicle-class closures, the coverage search
and the human approval work on top of whichever flood ranking feeds them, our model or the
engineer's rule. ResiRoute's cheapest tier pairs *the
engineer's rule* (check the underpasses first, then road sags and steep streamside roads, starting
where it rained most) with the printed decision book, which opens with the rule's own list.

**On the real night, we tested ourselves first.** Before seeing the outcome we fixed and published
a test on the measured October rain, Istanbul's real road network and six reported flood points.
Our model found one of the six places among the 519 roads it flagged first (the top 1 % of
51,865 road links); the engineer's rule found two. A difference of one point in six cannot be
separated from chance (paired 95 % interval −50 to 0 points), so the
honest verdict is that our flood ranking is not yet better than the rule, and we published it
unchanged. A later rerun with our improved code, which is post-hoc and therefore not part of the
fixed test, reaches the same verdict. The path to a better ranking is known: İSKİ's underpass
inventory (depths, drains, pumps), without which every underpass looks the same to the model. If
the rule keeps winning, ResiRoute will use the rule, and everything else still works.

**The real night also tested our timing idea, and the result is sobering.** Our synthetic forecast
knew where the storm would fall. The real one did not: the free day-ahead forecast (ECMWF) saw
only a 2-year storm, while the gauges measured a record one. Under the v1.3 rules (post-hoc) a
plan made from it finds no move worth a point; the frozen run's +1.7 points came from
repositioning unoptimised synthetic teams.
That is why ResiRoute never relies on the forecast alone: it steps up one storm level when
observations disagree, re-plans as the gauges report, and the printed decision book already holds
the worse scenarios.

## Who benefits

People without a car come first. Istanbul has about 196 cars per 1,000 residents, so most people
move by bus, minibus, rail or on foot, and both people who died on the night itself were on foot.
ResiRoute marks the roads unsafe for a bus and the streets unsafe on foot, as it does for the
ambulance (on the demo storm 26 links closed or likely closed for a bus and 25 on foot, against 49 for the
4x2 ambulance); turning that into
bus-line diversions needs the operator's route data and is a pilot addition. Then the people who
cannot get themselves out of the water: dialysis patients (a missed session is
dangerous within days), care-home residents and people with disabilities in group homes, women in
labour and older people. The draft public
alert is in Turkish, English, Arabic and Persian (Istanbul hosts 405,016 Syrians under temporary
protection), with Kurdish next on the roadmap. Arabic and Persian texts need native-speaker review
before use. The public and crew SMS are in Turkish only: each a single 160-character message for basic
phones, with no metro advice, because the tool does not know which lines are running.

## Why it scales, and what it costs

Any city with OpenStreetMap and a disaster centre can run it: free global forecasts and open
maps, a laptop, and a printed book when the power fails. Vehicle types are data, so a city can add
its motorcycle ambulances or minibuses. A new city needs an estimated 3 person-months to start with
the printed decision book alone (Tier 0: the engineer's rule plus our closures by vehicle class,
no model at run time; about €2,250 in the first year and €1,400 a year after at Accra's wages) and
4–7 person-months for the full engine. Neither estimate has been tested in practice, but the unchanged engine already ran on a second
city: Rize's real road network (4,004 links), a design storm and all eight vehicle classes in
about five minutes, almost all of it the map download (a smoke test, not a flood map; Feasibility
Study §7). Our support from Rize and Hatay points to the next people to reach: valley villages cut
off by landslides, and the 108,883 earthquake survivors still in Hatay's container cities in early
2026 (Technical Design §5.4). Data
licences cost nothing. The full system in Istanbul costs about €55,200 a year to run and about
€389,200 over five years, mostly staff time. Over the free "check the underpasses" rule it pays
for itself within five years only if it keeps about 10 vehicles a year out of flood water on
roads beyond the rule's underpass list: emergency vehicles from go-live, civilian cars only once our flood ranking beats the rule.
Nothing is credited to the ranking itself (all estimates; Feasibility Study §3, §7.2, §10).

## UN Sustainable Development Goals and ethics

Challenge 4 asks for engineering that advances **SDG 11**. ResiRoute shows, for each vehicle class,
which roads the water closes, with special attention to people who cannot drive themselves out
(targets 11.2 and 11.5), and fits the city's existing alert and traffic channels through open
standards (11.b). It plans team moves that win back part of the 8-minute ambulance coverage the storm takes away,
weighted for dialysis patients, care-home residents and women in labour (**SDG 3**, target 3.8),
and keeps drivers out of flooded roads (target 3.6); shows which pumped underpasses and links
fail in which storm (**SDG 9**, target 9.1), and covers the 2-year to the 500-year storm, with a
paper tier for cities with few resources (**SDG 13**, target 13.1). It maps onto all four
priorities of the **Sendai Framework** (Feasibility Study §11). The ethics are in the code: a named
official approves every output and only the competent authority warns the public; no road is ever
called "safe"; every decision is logged in a tamper-evident audit chain; and the synthetic demo
city is labelled on every screen.

## Honest limits

The flood ranking is not yet better than a rule of thumb, and on the real event the 1.3 model is
too wet, mostly at road sags, until it has İSKİ's data. The 4x2 ambulance limit depends on the
fleet, and the flowing-water rule behind most of the vehicle-class gap on streets is our
assumption. The 4x4 ambulance and fire-engine depth limits are to be confirmed by 112 and the fire
service. Live scenario selection uses 3-hour rain totals only, so short bursts are under-rated. The
team-move search is greedy and not optimal. The public-alert area is the outline of a district's
roads, not its official boundary. The demonstration city is synthetic, and every screen says so.
No partner has agreed to a pilot yet. Before submission our university's rector and department,
senior staff of Rize's AFAD and provincial health directorates, and the mayor of Altınözü (Hatay)
gave positive verbal feedback and said they would support the project; none of it is written or
institutional yet (Feasibility Study §2.4). The design is also built against the documented reasons
flood tools go unused, with a public-agency precedent for each building block, such as a Dutch
dispatch centre that adopted relocation advice after a 12-week pilot (Feasibility Study §1.2–1.3).

## How we worked

Five Computer Engineering students at Recep Tayyip Erdoğan University (Rize) built ResiRoute,
each with a named role: Rümeyda SÜRMELİ led the team and makes the submission; Ece İrem ŞAŞ
coordinated the repository and wrote the core, flood, network and engine modules; Beyzanur YAVUZ
led the measured Istanbul validation, the dashboard, the tests and the written submission;
Rümeysa Esilay SARI built the source archives, the live-forecast option and the PDF builder;
Muratcan AYKAN did source research and records and edits the video. Work ran in a public
repository with a written branching model (feature branches into `develop`, releases into
`main`) and 22 pull requests, a changelog, and automated checks that lint the code and run 544
tests on Python 3.11, 3.12 and 3.13 on every push. We fixed and published the real-event test
before seeing the outcome, so the team could not tune it to the result. AI tools assisted in
coding, writing and source checking; how, and what people checked, is declared in Technical
Design §10.

## What we ask

A **shadow pilot** with Istanbul's AKOM: 12 months after a 3–9-month agreement phase, publishing
nothing. Three things decide whether ResiRoute saves lives: **İSKİ's underpass inventory**,
**112's fleet mix** and **one shift lead each at AKOM and at the provincial health command
centre** willing to try it through the pilot. We are asking for that first conversation.

*Every number in our documents is labelled measured, simulated, synthetic or assumed.*
