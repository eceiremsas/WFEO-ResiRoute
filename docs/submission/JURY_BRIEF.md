# ResiRoute: brief for the jury

**WFEO Hackathon 2027, Challenge 4: Resilient Urban and Territorial Transport Systems.**
Team: [TO BE FILLED BY THE TEAM: names, roles, disciplines, universities; true facts only].
Live demo, no installation: <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> ·
Code (MIT): <https://github.com/eceiremsas/WFEO-ResiRoute>

![The same 0.34 m of water closes the road to a 4x2 ambulance but not to a large SUV](../assets/banner.svg)

## The night of 14 October 2026

Istanbul had its heaviest rain in 41 years. In Beykoz the gauge measured more than four times the
average October total. Underpasses filled and cars were swept away on the Şile road. Two people
died, both on foot: a 14-year-old boy electrocuted in a flooded park in Balat, and a 34-year-old
man who slipped in flood water in Ayazağa. A woman driver in the Turgut Özal underpass was
rescued with the help of an excavator. In 14 hours, 2,518 calls reached AFAD and 112, and 47
people were trapped. Insurers reserved about €31 M for Istanbul claims.
*(Sources: İBB AKOM; Al Jazeera and Gazete Oksijen, 15 Oct 2026; AA via Foreks and Gazete
Oksijen. Full list: Technical Design §1.)*

## The problem: water closes roads by vehicle

On such a night a dispatcher has one question: *which roads can my ambulance still use?* No map
answers it. 20 cm of still water stops a standard 4x2 panel-van ambulance (Ford Transit manual); a
large SUV stays stable in 50 cm (Australian Rainfall and Runoff). The same road can be open to a
civilian SUV and closed to the ambulance. The navigation and disaster tools we reviewed do not
document this distinction.

## What ResiRoute does

Free, open-source software for a city's disaster coordination centre (AKOM in Istanbul):

1. **Sees the roads by vehicle.** For every road and each of eight vehicle types (4x2 and 4x4
   ambulance, fire engine, bus, cars, pedestrian) it estimates the chance that the road is
   impassable. It never calls a road "safe"; missing data means "likely closed".
2. **Sees who loses care.** It counts the people an ambulance can no longer reach within
   8 minutes, with more weight for those who need one most: care-home residents, dialysis
   patients, people with disabilities in group homes, women in labour.
3. **Proposes a plan, ideally the day before.** A few ambulance moves (at most three per service,
   each must add at least one point of coverage) and road closures, computed from the day-ahead
   forecast and updated when the rain comes.
4. **Waits for the right person.** Each proposal shows the authority that decides it: the
   governorship and AFAD for the public alert, the police and İBB for closures, 112
   command-and-control for ambulances, the fire brigade for fire crews; AKOM coordinates. A named
   officer approves or rejects each one. Before a public alert, the officer sees exactly what each
   channel will send and must type CONFIRM. The software refuses to send anything not approved,
   and every decision goes into a tamper-evident log.
5. **Sends through channels that already exist.** Crew SMS, a Waze closure feed, and a draft
   public alert in the international CAP format for the alert authority to send. The public SMS
   gives the time, a 6-hour validity, the closed roads by name and one rule: do not enter flood
   water by car or on foot. A printed decision book keeps it working in a power cut.

## What we can prove, and what we learned

**On demonstration data (synthetic), the chain shows why timing matters.** In the 50-year storm,
27 roads are open to a large SUV but closed or likely closed to the 4x2 ambulance. The share of
people an ambulance reaches within 8 minutes falls from 83.0 % to 33.1 %. Three ambulance moves
made after the storm starts bring it back only to 51.6 %: the district labelled Beykoz stays cut
off by steep roads where the water flows faster (3.1 m/s) than any vehicle class can safely
cross. A plan made the day before, from the forecast, does much better: in our synthetic forecast
test it keeps 71.7 % of coverage, against 45.4 % for a plan that ignores the flood and 46.6 % for random moves.

**On the real night, we tested ourselves first.** Before seeing the outcome we fixed and published
a test on the measured October rain, Istanbul's real road network and six reported flood points.
Our model found one of the six places among the 519 roads it flagged first; *the engineer's rule*
(check the underpasses where it rained most) found two. On this event our flood ranking was no
better than the rule of thumb, and we published that. A later rerun with our improved code,
which is post-hoc and therefore not part of the fixed test, reaches the same verdict. The reason
is known: without İSKİ's underpass inventory (depths, drains, pumps), every underpass looks the same
to the model. The vehicle-class closures, the coverage search and the human approval work on top
of either ranking. If the rule keeps winning, ResiRoute will use the rule.

## Who benefits

People who cannot drive themselves out of the water: dialysis patients (a missed session is
dangerous within days), care-home residents and people with disabilities in group homes, women in
labour, older people, and pedestrians, who were both of the people who died. The draft public
alert is in Turkish, English, Arabic and Persian (Istanbul hosts 405,016 Syrians under temporary
protection), with Kurdish next on the roadmap. Arabic and Persian texts need native-speaker review
before use. The public SMS is in Turkish, fits one 160-character message for basic phones and gives
no metro advice, because the tool does not know which lines are running.

## Why it scales, and what it costs

Any city with OpenStreetMap and a disaster centre can run it: free global forecasts and open
maps, a laptop, and a printed book when the power fails. Vehicle types are data, so a city can add
its motorcycle ambulances or minibuses. A new city takes an estimated 4–7 person-months to set up;
this estimate has not yet been tested on a second city. Data licences cost nothing. A city can
start with the printed decision book alone: about €1,400 a year at Accra's wages. The full system
in Istanbul costs about €55,200 a year to run and about €389,200 over five years, mostly staff time.
Over the free "check the underpasses" rule it pays for itself only if its vehicle-class closures
keep about 10 vehicles a year out of flood water that the rule would not have stopped (all
estimates; Feasibility Study §3, §7.2, §10).

## Honest limits

The flood ranking is not yet better than a rule of thumb, and on the real event the model is now
too wet at sags and underpasses until it has İSKİ's data. The 4x4 ambulance and fire-engine depth
limits are assumptions until 112 and the fire service confirm them. The public-alert area is the
outline of a district's roads, not its official boundary. The demonstration city is
synthetic, and every screen says so. No partner has agreed to a pilot yet.

## What we ask

A 12-month **shadow pilot** with Istanbul's AKOM that publishes nothing and uses only data the
city already holds. Three things decide whether ResiRoute saves lives: **İSKİ's underpass
inventory**, **112's fleet mix** and **one AKOM shift lead** willing to try it for one rainy
season. We are asking for that first conversation.

*Every number in our documents is labelled measured, simulated, synthetic or assumed.*
