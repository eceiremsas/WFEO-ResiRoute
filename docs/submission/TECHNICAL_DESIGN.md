# ResiRoute: Technical Design

| Field | Entry |
|---|---|
| Team name | ResiRoute |
| Challenge | Challenge 4: Resilient Urban and Territorial Transport Systems |
| Team members and roles | [TO BE FILLED BY THE TEAM] |
| Team leader | [TO BE FILLED] |
| Repository | <https://github.com/eceiremsas/WFEO-ResiRoute> |
| Live demo (no installation, English interface) | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> |

**WFEO Hackathon 2027 on Sustainable Transport Engineering, Challenge 4: Resilient Urban and
Territorial Transport Systems.** Written submission, part 1 of 2 (part 2:
[FEASIBILITY.md](FEASIBILITY.md)). Software version 1.2.0 (`pyproject.toml`).

## Executive summary

**Problem.** In a flash flood a road network does not close for everyone at once. Still water of
0.20 m stops a 2x4 panel-van ambulance; a fire or high-water vehicle can still pass 0.76 m (§1). A
map with one threshold per road either sends ambulances into water they cannot wade or gives up
roads that 4x4 ambulances and fire vehicles could still use. On 13–15 October 2026 AKOM gauges in
Istanbul recorded up to 269.5 mm; underpasses and roads flooded through the night, and on 14
October alone AFAD and 112 received 2,518 calls between 06:00 and 20:00 (SOURCES.md, row 6).

**Solution.** ResiRoute is open-source decision-support software for a city's disaster
coordination centre (AKOM in Istanbul). For every road link and each of 8 vehicle classes it
estimates the probability that the link is impassable. Rainfall observations and forecasts select
one of 216 pre-computed flood scenarios; a Monte Carlo run turns it into depths. (The design reads
free EUMETSAT H SAF satellite rainfall and ECMWF open forecasts; today these inputs are read from
files, and live connectors are pilot phase 3.) ResiRoute
then measures which dialysis centres, care homes, maternity units, schools and residents lose
ambulance or fire access within the response-time threshold, and proposes corridors, closures and at most three team moves. Only after a named operator
approves does it write CAP 1.2 alerts (Turkish, English, Arabic, Persian), Waze closure feeds and
SMS; a printed decision book covers power and network loss. Every proposal and decision is
recorded in a SHA-256 audit chain. It recommends and never commands (§7). Challenge 4 asks for
solutions that are "practical and affordable for areas with limited resources": the input data
cost nothing, the engine runs offline on a laptop, and the printed decision book and SMS work
without a control room or a reliable network; outside the Meteosat disk a free GPM IMERG reader
would be needed, which is not built yet (FEASIBILITY §3.2, §7.1). The work serves SDG 11,
Sustainable Cities and Communities (§1.2; FEASIBILITY §11).

**Measured and synthetic.** The demonstration network, team positions and rainfall replay are
**synthetic**. The synthetic tests A–E show that the method runs end to end; they are not a skill
score (§8.1). The Istanbul test (§8.2) uses **measured** totals from 30 AKOM gauges, the real
OpenStreetMap network (37,780 nodes, 51,865 links), an **assumed** peak share (the wettest 3 h
are 0.38 of each gauge total), a **simulated** forecast (ECMWF IFS) for test B, **6 reported** flooded points (3 underpasses, 3 streets), each checked against
an archived source, and **synthetic** teams. Low points come from OSM tags (underpasses) and from
the Copernicus GLO-30 DEM (sags, torrents; labelled simulated); catchment, curve number, drainage
and pumps are class defaults. It is a preregistered small-sample pilot: with 6 points one hit
moves recall by about 17 percentage points.

**Key results (frozen run, 2026-12-09): negative.** **Primary endpoint**, "the
model's recall in the top 1 % of links is higher than that of a random ranking (B0)", exact
one-sided test: not supported (model 17 %, B0
21 %, p = 0.763). **Secondary
endpoint**, the same comparison against baseline B1 (underpasses ordered by rain), one-sided
McNemar test: not supported (model 17 %, B1
33 %, p = 1.000). Descriptive
operational metric: recall@20 17 % (95 % interval 0–50 %);
20 links are 0.04 % of the city network, so this figure cannot be compared with the synthetic
recall@20 on 296 links. **We expected, before freezing, that the model would tie with
B1.** OpenStreetMap gives no underpass depth or pump capacity, so every underpass carries the same
defaults and the model ranks them mostly by rainfall, as B1 does (§8.2; PREREGISTRATION §3b). B1
found one point more (Zincirlikuyu, an underpass the model leaves dry); the model found İncirli at
rank 9 of 51,865, where B1 needs 96 links; no street point was found by either. The result does
not show that the hydraulic ranking beats chance or B1, and it is published as it is
(VALIDATION.md, "Interpretation"). What it does show: the protocol works end to end on a real
city, the OSM tunnel/bridge correction is what puts İncirli in the top 20 (test C), and the
underpass ranking cannot improve without İSKİ's underpass inventory (depths, pumps, drain
records), which is the first data request of the pilot (FEASIBILITY §2.2, phase 1). The parts
that do not depend on the ranking (vehicle-class closures, coverage, approval and dissemination)
are shown on synthetic data only.

**Cost.** About €55,200 a year to run, all-in (3.06 M TRY including 20 % KDV, overhead,
contingency, domestic hosting, a paid on-call rota and security testing), after a pilot year of
about €126,200 and a go-live year of about €97,300; 5-year total cost of ownership about €389,200
(range €332k–524k), about three quarters of it staff time (estimate, FEASIBILITY §3). Against the
free B1 rule, the system pays for itself within five years only if its vehicle-class closures
keep about 10 vehicles a year out of flood water that B1 would not have stopped (range 9–28);
every unit value is an assumption (FEASIBILITY §10). A printed-book configuration for cities with
few resources costs about €6,900 a year in Istanbul and €1,400 in Accra (FEASIBILITY §7.2).

**Readiness.** Version 1.2.0 runs end to end (automated test suite, CI on Python 3.11–3.13) and
an online dashboard runs on a snapshot computed by the real engine (§9). The citywide Istanbul
network ships with the software, and the full measured run (tests A–D) took about 105 s on it in
our runs before the freeze (one machine; hardware-dependent).
Not yet done: no partner agreement; no live data connectors (rainfall, forecast and other hazard
inputs are read from files); IDF curves, drainage values and vehicle thresholds still illustrative
or conservative; event-time latency at city scale not yet an acceptance test; no skill shown on
measured data. The next step is a 12-month
shadow-mode pilot with AKOM that publishes nothing (FEASIBILITY §2).

## Measurable impact at a glance

Every number below carries its label. **Measured** values come from the report of the frozen Istanbul
run (§8.2); **synthetic** values come from the demonstration network and show that
the method works end to end, not that it works in Istanbul; **assumed** values are estimates whose
basis is given in the feasibility study.

| Label | Indicator | Value | Where |
|---|---|---|---|
| Measured | Primary endpoint: model beats a random ranking (B0) in the top 1 % of links | not supported (model 17 %, B0 21 %, p = 0.763) | §8.2 |
| Measured | Secondary endpoint: model beats baseline B1 (underpasses by rain) in the top 1 % | not supported (model 17 %, B1 33 %) | §8.2 |
| Measured | recall@20 on the citywide network, descriptive (95 % interval); B1 at 20 links | 17 % (0–50 %), the one hit IST02 at rank 9 of 51,865; B1 0 % | §8.2 |
| Measured (synthetic teams) | Test B: plan from the day-ahead forecast, scored on the hindcast-model passability (not observed closures) | ambulance coverage 96.6 % → 98.3 % | §8.2 |
| Measured (input) | Rainfall totals, 30 AKOM gauges, 13–15 Oct 2026; reported flooded points | up to 269.5 mm; 6 points, one hit ≈ 17 percentage points | §1, §8.2 |
| Synthetic | Links open for a large SUV but closed or likely closed for a 2x4 ambulance (dashboard scenario) | 14 | §9; README "Key results" |
| Synthetic | 8-minute ambulance coverage, before → during → after three proposed moves (dashboard scenario: 50-year step-up with field reports) | 86.6 % → 76.2 % → 100 % | §8.1 |
| Synthetic | Test B, plan from the 13 October forecast, scored on the event replay (25-year, flood only) | 78.5 % → 100 % | §8.1 |
| Synthetic | Event-time chain on the 168-node demo network, on a laptop | about 1 s or less | §3.1 |
| Assumed | Running cost a year, all-in; 5-year total cost of ownership (staff about three quarters) | ≈ €55,200; ≈ €389,200 | FEASIBILITY §3 |
| Assumed | Break-even over the free B1 rule, from year 2: vehicles a year kept out of flood water that B1 would not have stopped | ≈ 10 (range 9–28) | FEASIBILITY §10 |

**Pilot KPIs (proposed acceptance criteria, FEASIBILITY §2.3) and how AKOM would measure them.**

| ID | KPI | How it is measured in the shadow pilot |
|---|---|---|
| P1 | Share of inventoried underpasses with calibrated attributes (target: all) | İSKİ/İBB inventory list compared with the network attributes; every replaced default is logged |
| P2 | Event-time chain (selection → relocation) for the whole city (target: under 60 s) | Run time logged by the system for every update on the pilot server; median and maximum reported per event |
| P3 | Model top-1 % recall above B1 on scored events (not met on the October 2026 event) | Each significant rain event preregistered before scoring; ground truth from AKOM's own incident log instead of news reports |
| P4 | Unapproved outputs that leave the system (target: zero) | Security test by İBB IT; `AuditLog.verify()` at each shift change; count of outputs without a matching approval entry |
| P5 | Operators rate the recommendations useful | Structured debrief after each event; approve/reject rates from the audit chain; AKOM's actual decisions recorded next to ResiRoute's recommendations |

> **How to read this document.** Every claim points to the code module, data file or external
> source that supports it. Values are labelled **measured**, **simulated**, **synthetic** or
> **estimated**, following the convention used in the software itself (`resiroute.provenance`).
> Numbers from the measured Istanbul validation come from `docs/validation/istanbul-oct2026.json`,
> the report of the frozen run (preregistration SHA-256
> 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b). Most were written by
> `scripts/fill_results.py`; the others (ranks, tests B–D) were copied from the same file.

---

## 1. Problem

The challenge asks what happens to a city's transport system "when something goes wrong" and names
floods, including a flooded underpass, as an acute shock
([challenge page](https://worldengineeringday.net/hackathon/2027-challenge-4/), accessed
2026-12-08). We take one narrow, engineering-level view of that question.

**A road network does not close for everyone at once. It closes by vehicle class.** The same depth
of standing water is passable for one vehicle and not for another:

| Vehicle class | Still-water limit | Source (as recorded in `core/vehicles.py`) |
|---|---|---|
| Ambulance, 2x4 panel van | 0.20 m, at most 10 km/h | Ford Transit owner's manual |
| Passenger car (< 1,250 kg) | 0.30 m | Australian Rainfall and Runoff (ARR), Project 10 |
| Large SUV (> 2,000 kg) | 0.50 m | ARR Project 10 |
| Ambulance, 4x4 | 0.61 m | Mercedes Sprinter 4x4 documentation |
| Fire / high-water vehicle | 0.76 m | High-water vehicle standards |

So a road can be open to a civilian SUV and closed to an ambulance. Consumer navigation and the
disaster tools we reviewed (§6.1) apply one threshold per road or none. When an emergency
service plans with a one-threshold map, it will either send a panel-van ambulance into water it
cannot wade, or it will give up roads that its 4x4 and fire vehicles could still use.

**Motivating event (measured, cited).** On 13–15 October 2026, AKOM reported rainfall totals of up
to 269.5 mm (Beykoz) for 13 Oct 00:00 to 15 Oct 07:30 Turkey time across 30 gauges
(`src/resiroute/data/istanbul/rain_stations.csv`; source: Anadolu Ajansı, quoted in
`src/resiroute/data/istanbul/SOURCES.md`). Floods in underpasses and on roads were reported through
the night of 14–15 October (SOURCES.md, rows 8–10). The rainfall was very uneven across the city.
District-wide warnings were the same for everyone.

**Engineering question.** For every road link and every vehicle class, what is the probability that
the link is impassable? Which critical facilities lose emergency access as a result? Which small,
human-approved actions restore that access? And how do we get the approved actions to crews,
drivers and citizens through channels they already use?

### 1.1 Scope: why emergency access during pluvial flash floods

The challenge lists several shocks ("a flood, a heat wave, a power outage, a sudden surge in
demand") and several modes ("metro, bus, tram and active travel"). We chose one of them deliberately
and built the rest as extensions of the same engine.

**Why this is the leverage point for Istanbul.** A flash flood after convective rain is the shock
in which a wrong routing decision is immediately dangerous and in which the demand for emergency
services peaks at the same time as the road network fails. On 14 October 2026 alone, AFAD and 112
received 2,518 calls between 06:00 and 20:00, and the Valilik's register for the same hours lists
1,277 water inundations, 47 people trapped and 76 vehicle-related reports (FEASIBILITY §10.1). Every
ambulance, fire crew and bus in the city uses the same road links, but each can wade a different
depth (table above). Getting that one decision right, which roads each emergency vehicle can still
use and who loses access, protects the people who cannot wait for the water to drain: dialysis
patients, care-home residents, women in labour, older people (§2). It needs only data a city
already holds or can get free (FEASIBILITY §3.2).

**How the other parts of the challenge are covered.**

| Challenge element | In ResiRoute today | Status |
|---|---|---|
| Bus | A bus vehicle class (`core/vehicles.py`, key `bus`; link limit equal to a passenger car, marked as an assumption) and a line-level status: a bus line is *suspended* if any of its links is closed for buses and *disrupted* if one is likely closed (`engine/routing.py`, `transit_line_status`). In Istanbul the lines would be İETT's; the demonstration uses synthetic lines | Implemented; synthetic lines only |
| Metro, ferry | Lines flagged as not flood-exposed (underground metro, ferry) keep running and are offered as alternatives (`transit_line_status`) | Implemented as a flag; no station-flooding model |
| Active travel | A pedestrian class (0.50 m still water, `d·v` ≤ 0.22 m²/s, conservative child value after Cox et al. 2010; `core/vehicles.py`) | Implemented; thresholds marked as assumptions |
| Power outage | Pump failure is a scenario axis (pumps working / failed, `flood/scenarios.py`), so the library already contains the effect of a power cut on pumped underpasses. The printed decision book and 160-character SMS keep decisions available without power or internet (§5) | Implemented; the grid state itself is not an input |
| Surge in demand | During an event the call surge of a district multiplies its demand weights in the coverage metric (`access/coverage.py`) | Implemented |
| Other hazards | Wildfire, landslide, earthquake and field-report plug-ins behind the same `HazardPlugin.assess` interface (`hazards/`; §4.6) | Implemented on synthetic inputs only |
| Heat wave | No heat plug-in | Not covered |
| Demand management (Green + Resilience credits wallet) | Separate package that never touches safety routing (§4.7) | Future work; outside the pilot |

### 1.2 The 4R resilience framework and SDG 11

The challenge page frames resilience with four properties: robustness, redundancy, resourcefulness
and rapidity, and links the challenge to SDG 11. ResiRoute is software, so it adds no physical
robustness; what it contributes to each property:

| Property | What ResiRoute contributes | Limit |
|---|---|---|
| Robustness | Shows which links and pumped underpasses fail under which of 216 scenarios, including pump failure (§4.1), so robustness investments can be targeted | Indirect: it builds nothing; its underpass ranking did not beat the B1 rule on the measured event (§8.2) |
| Redundancy | One routing graph per vehicle class finds the routes each vehicle can still use; corridors reserve links for emergency vehicles; unaffected metro and ferry lines are offered as alternatives (§1.1, §4.5) | Corridors and transit alternatives shown on synthetic data only |
| Resourcefulness | Constrained team relocation restores coverage of dialysis centres, care homes, maternity units and schools; the printed decision book and SMS keep decisions usable without power or internet (§4.4, §5) | Teams synthetic; benefit not yet measured |
| Rapidity | The scenario library is computed before the event; during it only selection, passability and relocation run, in about one second or less on the demo network (§3.1) | City-scale latency not yet measured (pilot criterion P2) |

**SDG 11.** The mechanisms behind targets 11.2, 11.5 and 11.b (vehicle-class passability,
vulnerability-weighted access, approval through existing institutions) are listed in FEASIBILITY
§11.

## 2. Users and what each one receives

| User | Decision they make | What ResiRoute gives them | Channel (module) |
|---|---|---|---|
| Duty operator at the city disaster coordination centre (AKOM, İBB) or AFAD İstanbul | Approve or reject closures, corridors, team moves, public alerts | Ranked recommendations with P(blocked), rationale and coverage effect; approval queue | Dashboard and REST API (`resiroute.web`, `resiroute.api`) |
| 112 ambulance and fire dispatch | Where to stage teams; which route to send | Vehicle-class routes; team relocation plan | GeoJSON, route endpoint (`resiroute.dissemination.geojson`) |
| Field crews | Which road to take with *this* vehicle | Route on their own vehicle class's graph; 160-character SMS fallback | SMS (`dissemination/sms.py`) |
| Drivers | Avoid closed roads | Approved closures only | Waze CIFS feed (`dissemination/waze.py`), sent by the authority through Waze for Cities |
| Citizens, including Arabic and Persian speakers | Delay a trip, stay out of underpasses | Approved public alert in TR, EN, AR, FA | OASIS CAP 1.2 file (`dissemination/cap.py`), sent by the competent authority through its official channels |
| Institutions during power or network loss | Act without the system | Printed decision book, one page per pre-computed scenario | PDF (`dissemination/decision_book.py`) |

**Inclusion in the design.** The access metric weights facilities by the vulnerability of the
people who depend on them: dialysis 5, care home 4, maternity 3, school 3, population cell
`1 + share aged 65+` (`network/model.py`, `FACILITY_WEIGHTS`; `access/coverage.py`). Public alerts are produced in four
languages (`dissemination/i18n.py`). The SMS module transliterates Turkish letters so that a full
160-character GSM-7 segment works on basic phones (`dissemination/sms.py`).

## 3. Architecture

Four layers: hazard plug-ins, a shared engine, human decision and distribution
([ARCHITECTURE.md](../ARCHITECTURE.md)). The diagram below shows them. Appendix A gives the same
pipeline as a figure with the module that implements each step (Figure 1, A.1) and the event-time
call sequence (A.2).

Every proposal, approval and rejection is appended to the audit chain. Scenario
selection, the hazard model and the engine run on every update; the scenario library and the
decision book are computed before the event (§3.1).

```
1 Hazard plug-ins           2 Shared engine                       3 Human decision         4 Distribution
──────────────────          ─────────────────────────────         ──────────────────       ─────────────────
Flood (H SAF H60B/H90,      Passability per link and vehicle      Approval queue           CAP 1.2 (TR/EN/AR/FA)
  MTG LI, ECMWF open)  ──►  class: Monte Carlo P(blocked)    ──►  (named operator)    ──►  Waze CIFS
Wildfire (LSA SAF, FIRMS)   One routing graph per class           SHA-256 audit chain      GeoJSON, SMS
Landslide (NASA LHASA)      Weighted coverage, Gini                                        Printed decision book
Earthquake (AFAD)           Constrained MCLP relocation
Field reports (112, crews)  Corridors, closures
Post-event (GFM, OPERA)
```

Column 1 lists the data sources each plug-in is designed to read. No live feed is connected yet:
parsers exist for NASA FIRMS CSV, AFAD event JSON and field-report JSON (`hazards/adapters.py`),
and every other input is read from files. Live connectors are pilot phase 3.

* **Plug-in contract.** Every hazard implements `HazardPlugin.assess(network, now)` and returns,
  per link, either a water-depth sample (flood) or a blockage probability (other hazards)
  (`resiroute.hazards`). A new hazard therefore does not change the engine.
* **Combination.** Independent mechanisms combine as
  `P_block = 1 − (1 − P_exceed) · Π_i (1 − p_i)` (`engine/passability.py`).
* **Core.** No GIS library in the core: `RoadNetwork`, NumPy and NetworkX. OpenStreetMap import is
  an optional adapter (`network/osm.py`, `osmnx`). It runs on a laptop, in CI, offline.
* **Interfaces.** CLI (`resiroute demo | serve | validate | decision-book | export | static-demo`), FastAPI REST
  API with OpenAPI documentation ([API.md](../API.md)), a static dashboard, and a serverless
  version of the same dashboard on GitHub Pages that runs on a snapshot computed by the real
  engine (`static_demo.py`).

### 3.1 Data flow during an event

The scenario library is computed **before** the event. During the event only scenario selection,
graph updates and relocation run. On the 168-node demonstration network the full chain runs in
about one second or less on a laptop (README, "Key results"; synthetic network;
hardware-dependent). The call
sequence, including which functions carry the approval guard, is in Appendix A.2.

## 4. Models

Every equation and parameter is listed with its module in [METHODOLOGY.md](../METHODOLOGY.md).
This section gives the engineering content and the reasons behind each choice.

### 4.1 Flood: scenario library, SCS-CN runoff, ponding, Monte Carlo

**Why scenarios instead of a live rainfall-runoff model?** Free satellite rainfall (EUMETSAT H SAF
H60B/H90, about 4–5 km, 15–30 min) can underestimate short convective bursts, and no free satellite
sees water inside an underpass (DATA_AND_LIMITATIONS, "Known limits"). We therefore use satellite
rainfall to **select** a pre-computed scenario, not to supply millimetres. Uncertainty is carried
as probability.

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
  [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)). Underpass geometry comes from OSM tags (`tunnel=*`, `layer<0`);
  bridges are burned in so that they do not act as false dams (`network/osm.py`).
* **Uncertainty** (`flood/montecarlo.py`): per link and draw, `CN × U(0.92, 1.08)`, drainage
  `× U(0.5, 1.2)` (0 for pumped links under pump failure), storage area `× U(0.8, 1.2)`; N = 400.
  `P_exceed = (1/N) Σ 1[state_k exceeds the vehicle envelope]`.
* **Live selection** (`flood/selection.py`): preparedness, watch, apply and recovery modes. The
  nearest scenario minimises the RMSE of district depths. If the observation is flagged uncertain,
  if the relative error exceeds 15 %, or if any district is under-predicted by more than 15 %, the
  next higher return period is used.

### 4.2 Vehicle-class passability

Eight vehicle classes (`core/vehicles.py`): passenger car, large car, large SUV, ambulance 2x4,
ambulance 4x4, fire/high-water, bus, pedestrian. Each has a still-water depth and a flowing-water
criterion. Values that are our interpretation or a conservative assumption carry
`assumption=True` in code (bus, pedestrian depth, fire `d·v`).

Status classes are set in one function, `core/status.classify_status`:

| Status | Condition |
|---|---|
| Closed | `P ≥ 0.8` |
| Likely closed | `0.3 ≤ P < 0.8`, **or data missing or stale** |
| No known obstruction | `P < 0.3` **and** data current |

The system never labels a road "safe". Missing or stale data cannot produce "no known obstruction".
This is enforced in one place and tested.

Below the threshold, speed falls with depth following Pregnolato et al. (2017):
`v(w) = 0.0009 w² − 0.5529 w + 86.9448` (w in mm, v in km/h), rescaled so that each class reaches
zero at its own still-water limit (`core/speed.py`). Each class gets its own routing graph: closed
links removed, likely-closed links penalised (`t × 4 + 180 s`), the others timed with the depth-speed
function (`engine/`).

### 4.3 Critical access and equity

`C = Σ w_i · 1[t_i ≤ T] / Σ w_i`, with `T = 8 min` for ambulance and `10 min` for fire. `t_i` is
the fastest arrival of any team of that service **on that team's own vehicle-class graph**
(`access/coverage.py`). Equity of the access loss across districts is measured with the Gini
coefficient (`access/equity.py`).

### 4.4 Team relocation: constrained maximal covering (MCLP)

Greedy maximal covering (`access/relocation.py`): at each step, apply the single (team, staging
point) move with the largest coverage gain, subject to:

1. every district that had a team keeps one;
2. at most `M_max` moves (default 3), each team moves at most once;
3. the staging point is reachable for that team's vehicle class within 30 min
   (`MAX_REPOSITION_TIME_S`).

The plan is re-run with each facility weight × {0.5, 1.5} and the time threshold × {0.8, 1.2}; the
report gives the share of identical plans, first-move stability and mean Jaccard similarity.

*Trade-off.* Greedy MCLP is not guaranteed optimal. For maximum-coverage problems with a
cardinality limit, greedy selection achieves at least `1 − 1/e` of the optimum because the
objective is submodular (Nemhauser, Wolsey and Fisher 1978). Our side constraints break the pure
cardinality structure, so we state this as motivation, not as a proven bound. We chose greedy
because it re-runs in milliseconds with `GraphCache`, every step can be explained to an operator
("this move adds X points of coverage"), and with `M_max = 3` an exact solver would give at most
a small gain on demonstration-sized instances. An exact MILP check is on the roadmap for city
scale (§6).

### 4.5 Corridors and closures

`decision/recommendations.py`:

* **Emergency corridor:** closed or likely closed for cars, but with no known obstruction for at
  least one emergency class. These links can be reserved for emergency vehicles.
* **Safety closure:** car status closed or likely closed; closed links first, then by `P_block`,
  links without flood data last.
* **Corridor-priority closure:** links ranked by the emergency coverage gained if civilian traffic
  were removed. The congestion factor 1.8 is an assumption to be calibrated with traffic counts.
  A travel-time lower bound screens out links that cannot add coverage before the exact
  evaluation; on networks with more than 2,000 links at most 200 screened candidates are
  evaluated, so the citywide ranking is an approximation (METHODOLOGY §9).

### 4.6 Other hazards (transfer)

The same engine accepts wildfire (FRP and distance), landslide (LHASA × slope), earthquake (GMPE or
ShakeMap with indicative fragility curves), time-decaying field reports and post-event imagery
(METHODOLOGY §6). Parsers exist for NASA FIRMS CSV and AFAD event JSON. These plug-ins run on
**synthetic** inputs only; their parameters are indicative.

### 4.7 Demand side: Green + Resilience credits (future work)

A transit-wallet module (`wallet/`) rewards public transport every day and staying off the road
during an approved alert, based on paid fare-card taps compared with the card holder's own 4-week
habit, not on GPS. The package does not import the engine; a test checks this, so credits can never
affect safety routing. Reports suppress groups smaller than 10 cards. **It runs only on synthetic
card taps and is outside the scope of the pilot in the feasibility study.**

## 5. Outputs and the audit chain

| Output | Standard | Implementation | Constraint |
|---|---|---|---|
| Public alert | OASIS CAP 1.2, one `info` block per language (tr, en, ar, fa) | `dissemination/cap.py` | Only from an approved public-alert recommendation and its approved closures; default `status = Exercise`, sender `resiroute-demo@example.org`, `senderName` a generic directorate marked "exercise, example", `note` "Exercise material from a demonstrator; not issued by any authority" |
| Road closures for drivers | Waze CIFS (JSON and XML) | `dissemination/waze.py` | Approved closures only |
| Layers for institutions | GeoJSON with status, P(block), depth P50/P90, drivers | `dissemination/geojson.py` | Provenance label on every feature collection |
| Outage mode | SMS ≤ 160 GSM-7 characters | `dissemination/sms.py` | Approved items only. Public text starts with "TATBIKAT - ResiRoute:" (exercise marker, no agency name), needs an approved closure, and drops trailing districts ("vd.") before it would lose the count or the safety advice. Team text names the vehicle class and both districts: `EKIP T-UMR-2 - Ambulans (4x4): Ümraniye > Çekmeköy, kavsak n0909 konuslanin. Sure ~14.1 dk. Karar R0001.` (synthetic demo) |
| Decision book | PDF, one page per scenario (18 scenarios by default) | `dissemination/decision_book.py` | Unicode font; works offline once printed; its SMS draft is worded exactly as the public SMS sent after approval (same function, `public_alert_text`) |

**Audit chain** (`decision/audit.py`). Every proposal, approval and rejection is appended to a
JSON Lines log. Each entry stores the SHA-256 of the previous entry, so editing or deleting any
entry breaks the chain. `AuditLog.verify()` returns the first broken index. The chain is checked on
every read, both in Python and in the browser version; a Node test checks that a chain written in
Python verifies in JavaScript. The server keeps the log in memory unless it is started with
`--audit-path FILE`; a persisted log is verified when it is loaded and a broken one is refused.

*Limit.* A hash chain shows tampering. It does not stop someone who controls the whole file from
rewriting all of it. For operations, the head hash will be anchored outside the system, for
example printed in the shift log or sent to a second institution (FEASIBILITY §5).

## 6. Design decisions and trade-offs

| Decision | Alternative considered | Why we chose it | What we give up |
|---|---|---|---|
| Pre-computed scenario library + selection | Live 2-D hydrodynamic model | Runs in seconds during an event; free satellite rainfall is too coarse to drive a hydraulic model; library also feeds the printed book | Cannot represent a storm unlike any scenario; selection error is a model error |
| Probabilities and three status classes | Binary flood map | Shows uncertainty honestly; "never safe" rule | Operators must learn to read probabilities |
| Low-point (underpass, sag, torrent) hydrology | Full drainage-network model | Needs only inventory data the city holds; low points are where vehicles get trapped | Cannot represent ordinary streets flooded by blocked drains (shown by the misses of test A, synthetic and measured) |
| Per-class graphs (8) | One graph with a single threshold | This is the core idea of the project | 8× routing work (milliseconds on the demo; OSRM/pgRouting profiles at city scale) |
| Greedy MCLP with explicit constraints | Exact MILP | Fast, explainable, re-runs in sensitivity analysis | No optimality proof under side constraints |
| Independent-mechanism combination | Joint hazard model | Transparent, conservative | Ignores correlation (e.g. landslide and flood on the same slope) |
| Software only, no sensors | Underpass sensors (e.g. Ankara: 116 water-level sensors and 116 cameras at 15 underpasses, Sözcü, 8 Dec 2023) | Covers the whole network at near-zero hardware cost | No direct depth measurement; sensors can be added as a field-report plug-in |
| Outputs only after human approval | Automatic publishing | Accountability; avoids false alarms going straight to the public | Adds minutes of delay; mitigated by the pre-approved decision book |

### 6.1 Comparison with existing tools

What each tool documents on its own pages (accessed 2026-12-08). "Not documented" means the pages
we read do not say; it does not mean the tool cannot do it. We did not test any of these products.

| Tool | What it does (from its own pages) | Vehicle-class aware | Probabilistic depth | Emergency-coverage objective | Human approval + audit | Works offline / in outage | Licence cost |
|---|---|---|---|---|---|---|---|
| Waze crowd reports ([flood](https://support.google.com/waze/answer/13809605), [closure](https://support.google.com/waze/answer/13753511)) and Waze for Cities closure feed ([CIFS](https://developers.google.com/waze/data-feed/road-closure-information), [Waze for Cities](https://www.waze.com/ccp)) | Drivers report "Flood" under *Bad weather*; a report is shown to others after several users report it. A closure report "will immediately affect your route". Cities send closure feeds; the CIFS examples carry a polyline, type, times and direction | No vehicle-type field or distinction documented | No: a report or a closure, no depth | Not documented | Crowd confirmation; no named approval documented | Not documented | Waze for Cities: "a free data-sharing partnership" |
| Google Flood Hub ([models](https://support.google.com/flood-hub/answer/15638002), [site](https://sites.research.google/floods/)) | Riverine forecasts with "up to 7 days advance warning" and an inundation model; a separate urban flash-flood model shows areas at risk "within the next 24 hours". The site says flood conditions "are for informational purposes only" | Not documented | Not documented (riverine inundation extent and river water height are described) | Not documented | Not documented | Not documented | Not documented |
| Apple Maps incident reports ([support](https://support.apple.com/en-us/105024)); Google Maps receives Waze for Cities closure feeds ([waze.com/ccp](https://www.waze.com/ccp)) | Users report Crash, Speed Check, Traffic, Roadwork, Hazard or Road Closure | Not documented | No | Not documented | Not documented | Not documented | Not documented |
| İBB AKOM ([akom.ibb.istanbul](https://akom.ibb.istanbul/)) | Disaster coordination centre: coordination, risk reduction, preparedness, crisis management; publishes weather warnings and travel advice ("do not drive your private car unless necessary") | Not documented | Not documented | Not documented | Institutional decisions; audit not documented | Not documented | Public institution |
| İSKİ underpass monitoring ([Reliance SCADA case study](https://www.reliance-scada.com/en/success-stories/transportation/reliance-scada-protects-istanbul-underpasses)) | Water level in underpass rainwater tanks, pump status, remote pump control, SMS alarms to staff; 62 underpasses on major roads, most with automatic pumps; remote system first ordered for 3 underpasses (2013) | No routing or vehicle logic described | No: measured level at instrumented sites | Not documented | Alarm to staff; audit not documented | Not documented | Not documented |
| FloodMapp ([floodmapp.com](https://www.floodmapp.com/); RoadSafe in Norfolk, VA, [Waze forum post](https://www.waze.com/discuss/t/realtime-flood-data-integrated-with-waze-now-live-in-norfolk/264925)) | Street-level flood impact: "what will flood, when, where, and how deep"; RoadSafe marks roads as hazards (< 1 foot) or closures (> 1 foot) and shows them in Waze | One depth pair for all vehicles; no vehicle class documented | Depth yes; probability not documented | Not documented ("We support emergency managers") | Not documented | Not documented | Price on request |
| Commercial traffic-management platforms | Not reviewed: we did not read a specific vendor's documentation | Not documented | Not documented | Not documented | Not documented | Not documented | Not documented |
| **ResiRoute** | Per-link, per-class P(blocked) from a scenario library; coverage loss and team moves; approved outputs only | **Yes**, 8 classes (§4.2) | **Yes**, Monte Carlo `P_exceed`, depth P50/P90 (§4.1) | **Yes**, vulnerability-weighted coverage and constrained MCLP (§4.3–4.4) | **Yes**, named operator, `require_approved`, SHA-256 chain (§5, §7) | **Partly**: runs on a laptop without internet; printed decision book and SMS for outages (§5) | Code MIT; data €0 (FEASIBILITY §3.2) |

**What is new.** None of the tools above documents passability by vehicle class, a probabilistic
depth for every link, or an emergency-coverage objective. ResiRoute does not replace them. It feeds
Waze for Cities through CIFS, can take sensor levels such as İSKİ's as a measured field-report
source, and leaves public warnings to AKOM and the alert authority.

## 7. Safety: recommends, never commands

1. **Every public message needs a named human approval.** `DecisionRegister.approve(rec_id,
   operator)` requires a non-empty operator name; the engine has no code path that approves its own
   recommendations. Every channel that publishes a decision (CAP, Waze CIFS, SMS) calls
   `require_approved` and raises an error for anything else. The API returns **HTTP 409** for a
   CAP or Waze output without an approved recommendation, and its SMS endpoint returns only approved
   items ([API.md](../API.md)). GeoJSON status layers and the printed decision book are situation and
   planning products, not decisions, and carry no approval guard. These are code properties covered
   by tests, not UI conventions.
2. **Never "safe".** Under doubt a road counts as closed or likely closed (§4.2).
3. **Provenance on every output.** Measured, simulated, synthetic and estimated values are labelled
   in the dashboard, the GeoJSON, the decision book and the CAP message (default
   `status = Exercise`, an example sender address and a sender name marked as an exercise example;
   the public SMS starts with "TATBIKAT - ResiRoute:"), so a demonstration alert cannot be mistaken
   for a real one or for a message from a real authority.
4. **ResiRoute does not broadcast to the public itself.** It produces CAP and CIFS files. The
   competent authority sends them through its own official channels (FEASIBILITY §6).
5. **Fails conservatively.** Stale feeds turn links into "likely closed". The printed decision book
   covers power and network loss.

## 8. Validation design

### 8.1 What exists today (synthetic)

`resiroute validate` runs tests A–E on the **synthetic** demonstration network (296 links) and
rainfall replay ([VALIDATION.md](../VALIDATION.md)):

* **A, ranking:** recall@20 = 50 % (8/16), with every miss explained.
* **B, forecast plan versus hindcast plan (model consistency):** the three ambulance moves chosen
  from the 13 October forecast alone, evaluated on the event replay (25-year scenario, flood only),
  raise ambulance coverage from 78.5 % to 100 % (+21.5 points).
* **C, sensitivity to the OSM tunnel/bridge correction:** recall 50 % with the correction, 44 %
  without.
* **D, stability:** 88 % identical plans under weight and threshold perturbation.
* **E, transfer:** a wildfire scenario runs through the same engine in 0.02 s on a laptop.

The dashboard scenario is a different one: the demo replay steps up to the 50-year scenario and
adds field reports, so its ambulance coverage reads 86.6 % before the event, 76.2 % during it and
100 % after three moves (README, "Key results"). **These figures show that the method and its
tests run end to end. They are not a skill score for Istanbul.**

### 8.2 The measured Istanbul test (preregistered)

Code: `resiroute.validation.measured`, `.observed`, `.metrics`. Parameters:
`src/resiroute/data/istanbul/preregistration.json`, explained in
[PREREGISTRATION.md](../PREREGISTRATION.md). The method details (rainfall treatment, snapping,
scenario, secondary metrics) are those fixed in that file; this section does not restate them.

**Data, by label:**

| Input | Label | Source |
|---|---|---|
| 30 AKOM gauge totals, 13 Oct 00:00 – 15 Oct 07:30 TRT | measured | AA quoting AKOM (`rain_stations.csv`, SOURCES.md) |
| Peak share: wettest 3 h = 0.38 × gauge total | assumption (from one MGM station and the SCS Type II curve, PREREGISTRATION §4) | `preregistration.json` |
| Hourly rainfall profile, used only by a sensitivity run | simulated (ERA5 reanalysis via Open-Meteo) | `rain_profile_hourly.csv` |
| Day-ahead forecast for test B | simulated (one ECMWF IFS 0.25° run issued before the forecast cut-off; via Open-Meteo) | `forecast_day1_hourly.csv` |
| Citywide road network: 37,780 nodes, 51,865 links, 874 underpasses, 4,061 DEM sags, 1,129 torrent links, 38 districts (OSM as of 2026-10-12, the day before the event) | OpenStreetMap (ODbL). Low points from OSM tags (underpasses) and Copernicus GLO-30 (sags, torrents; simulated); catchment, curve number, drainage and pumps are class defaults | `network-*.json.gz`, shipped with the package |
| Flooded road points: 6 (IST01–IST03 underpasses, IST04, IST05, IST07 streets) | reported (official statements and news); each checked against an archived source (`verified_by`) | `flooded_points.geojson` |
| Teams and staging points | synthetic | network package |

**Protocol, frozen before scoring (commit 94a59df, 2026-12-09).** Event window, forecast cut-off,
snapping, scenario, Monte Carlo seed, ranking rule, metrics, baselines and hypotheses are fixed in
a canonical JSON file. The report embeds that file's SHA-256, and the code refuses any other
network, input file or model code. Points are snapped by code, never by hand. Excluded
categories (metro stations, buildings, landslides, neighbourhood-only reports) are listed in
advance. After freezing, no parameter, point or ranking rule may change, and the result is
published whatever it is (PREREGISTRATION §9).

**Ranking.** Links are sorted by car `P_exceed` (descending), with deterministic tie-breaks, using
0.38 of each gauge's measured total as the 3 h peak in its Thiessen zone, as preregistered.

**Metrics and baselines.** The endpoints are the two preregistered hypotheses. recall@k values
are descriptive operational metrics: on 51,865 links, the top 20 are 0.04 % of the network, so
recall@20 here cannot be compared with the synthetic recall@20 on 296 links (6.8 % of that
network).

| Quantity | Result |
|---|---|
| **Primary endpoint. Model top-1 % recall > B0 (random ranking); exact one-sided Poisson-binomial test, α = 0.05** | not supported: model 17 % vs B0 expected 21 %, p = 0.763 |
| **Secondary endpoint. Model top-1 % recall > B1; one-sided exact McNemar test, α = 0.05** | not supported: model 17 % vs B1 33 %, discordant points model only / B1 only 0 / 1, p = 1.000 (paired 95 % interval of the difference -50 to +0 percentage points) |
| Flooded points included / excluded | 6 included; 0 excluded (listed in the report notes) |
| Modelled links | 51865 |
| recall in top 1 % / top 5 % of links (descriptive) | 17 % / 33 % |
| recall@20 (descriptive operational metric) | 17 % |
| 95 % bootstrap interval of recall@20 | 0–50 % |
| recall@50 / recall@100 | 17 % / 17 % |
| B0 random ranking, expected recall@20 / top 1 % / top 5 % | 1 % / 21 % / 67 % |
| B1 underpasses ordered by zone rain, recall@20 / top 1 % / top 5 % | 0 % / 33 % / 67 % |
| Missed points | 5 of 6 (IST01, IST03 underpasses; IST04, IST05, IST07 streets); reasons in VALIDATION.md |
| Sensitivity runs (as preregistered), recall@20 / top 1 % | pump failure 0 % / 33 %; peak rule profile 0 % / 0 %; peak share 0.30 17 % / 17 %; peak share 0.45 0 % / 33 %; dry soil 0 % / 17 %; zoning by district mean 17 % / 17 % |
| **Test B:** plan from one ECMWF run issued before the cut-off, scored on the hindcast-model passability (model consistency, not observed closures; synthetic teams) | ambulance coverage 96.6 % → 98.3 % (+1.7 points) |
| **Test C:** sensitivity to the OSM tunnel/bridge correction (network DEM-derived, `dem_available: true`) | recall@20 17 % with the correction, 0 % without (IST02 drops out) |
| Test D (stability on the hindcast-model passability) | identical plan in 50 % of 4 runs, first move stable in 75 %, mean Jaccard 0.60 |
| Test E | `not_run_synthetic_only` (by design) |
| Preregistration SHA-256 / freezing commit | 9ebd5c43b7261d0393f79833e7e9d574a5f8bbd11e3ab77cf84dc402262a0e7b / 94a59df |

**Why both baselines.** B0 is the primary endpoint because it is the one a six-point sample can
decide: does the ranking find flooded roads better than chance? B1 is the comparison that matters
for the hydrology: what an experienced engineer would do with no model, checking the underpasses
where the most rain fell. With six points, the McNemar test can only be supported by five or more
discordant points all in the model's favour, and with class defaults for every underpass we
expected a tie before freezing (PREREGISTRATION §3b). ResiRoute did not beat B1 (B1 found one point
more), so on this event its hydrology adds nothing to ranking over an inventory plus a rain map;
we report that result as it is.

**Known threats to validity (stated before the result).**

* The flooded-point list is compiled from news and official statements. It is biased toward
  visible, central and newsworthy places, and it is small (6 points), so one hit moves recall by
  about 17 percentage points and the confidence interval will be wide.
* Three of the six points are ordinary streets, which a low-point model can reach only if they
  coincide with a modelled sag or torrent link (a structural limit, see VALIDATION.md).
* Catchment, curve number, drainage and pump attributes are class defaults until İBB/İSKİ
  inventories are attached. The model may then behave much like B1.
* The 3 h peak share (0.38 of each total) is an assumption; the preregistered sensitivity runs
  (shares 0.30 and 0.45, ERA5 profile) probe it.
* Several gauge positions are district label points, possibly several kilometres off
  (`location_note` in `rain_stations.csv`). This moves zone boundaries, not totals.
* Test B uses synthetic team positions, so it tests the decision logic, not Istanbul's actual
  fleet.

## 9. Prototype (what a juror can run)

| Prototype element | How to see it |
|---|---|
| Online dashboard, no installation | <https://eceiremsas.github.io/WFEO-ResiRoute/#lang=en> (English interface; serverless snapshot computed by the real engine) |
| Six-minute guided tour | [JURY_GUIDE.md](../JURY_GUIDE.md) |
| Full engine, API and all 216 scenarios | `pip install -e ".[dev]"` then `resiroute serve` |
| Synthetic validation | `resiroute validate` |
| Measured validation (about 105 s on the citywide network in our runs before the freeze; one machine) | `python -m resiroute.validation.measured --out docs/validation` |
| Test suite | `pytest` (full suite, status shown by the README CI badge), CI on Python 3.11–3.13 |

## 10. Limitations

* Thresholds: the 2x4 ambulance threshold rests on one manufacturer's manual. Turkey's ambulance
  fleet mix was not found, so the conservative value is used.
* IDF coefficients, drainage capacities, pump inventory, fragility curves and the congestion factor
  are illustrative until calibrated (DATA_AND_LIMITATIONS, "Parameters requiring calibration").
* The fill-and-spill model has no published accuracy for underpasses. The measured test A (§8.2)
  did not show skill against chance or B1 on six points; with class defaults for every underpass,
  it cannot until İSKİ inventories replace them.
* Free radar satellites cannot see water in dense urban areas or inside underpasses.
* The demonstration network, team positions and rainfall replay are synthetic. Every screen and
  output says so.

## 11. Use of AI tools

The hackathon allows AI tools as long as they do not "mislead or misrepresent the potential or
feasibility of a solution" (information kit). An AI coding assistant was used to write and review
code and to draft and edit text, including this document. All data, sources, numbers and claims
were checked by the team against the cited sources and the code; result numbers come only from the report
of the frozen run, mostly written into the documents by `scripts/fill_results.py`. The video contains no AI-generated imagery,
footage or voices: every screen recording comes from the working prototype.

## Appendix A. Code paths

### A.1 Figure 1: modules along the pipeline

**Figure 1. From data to approved outputs.** Solid arrows: data flow; dashed arrows: audit entries. Every channel in the
dissemination box calls `require_approved` and refuses anything that a named operator has not
approved. The inputs are the data sources the design reads; today they are loaded from files, and
live connectors are pilot phase 3 (FEASIBILITY §2.2).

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
        REL["Team relocation, constrained MCLP<br/>access/relocation.py"]
        REC["Emergency corridors, closures<br/>decision/recommendations.py"]
    end
    subgraph HUM["Human decision"]
        PROP["DecisionRegister.propose<br/>decision/workflow.py"]
        APP{"Named operator:<br/>approve or reject"}
        AUD[("AuditLog, SHA-256 chain<br/>decision/audit.py")]
    end
    subgraph DIS["Dissemination: require_approved"]
        CAP["CAP 1.2 alert, TR/EN/AR/FA<br/>dissemination/cap.py"]
        WAZE["Waze CIFS closures<br/>dissemination/waze.py"]
        SMS["SMS, 160 GSM-7 characters<br/>dissemination/sms.py"]
    end
    subgraph SIT["Situation and planning products: no decision, no approval guard"]
        GEO["GeoJSON status layers<br/>dissemination/geojson.py"]
        BOOK["Printed decision book, one page per scenario<br/>dissemination/decision_book.py"]
    end
    AUTH["Competent authority (AFAD, Valilik, AKOM)<br/>sends public alerts through official channels"]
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

### A.2 Event-time call sequence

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

## References (accessed 2026-12-08 unless stated)

* WFEO Hackathon 2027, Challenge 4: <https://worldengineeringday.net/hackathon/2027-challenge-4/>
* ARR Project 10, Stage 2 report: <https://arr.ga.gov.au/__data/assets/pdf_file/0018/40572/ARR_Project_10_Stage2_Report_Final.pdf>
* Ford Transit 2015 owner's manual, water wading: <https://www.manualsdir.com/manuals/601992/ford-2015-transit-v1.html?page=177>
* Ambulance 4x4 (Mercedes Sprinter 4x4 documentation) and fire / high-water vehicle values: as recorded in `core/vehicles.py`; no public URL recorded, to be confirmed with 112 and İBB İtfaiye in pilot phase 1
* Pregnolato M. et al. (2017), depth-disruption function: <https://research-information.bris.ac.uk/ws/files/191868409/Full_text_PDF_final_published_version_.pdf>
* Nemhauser G. L., Wolsey L. A., Fisher M. L. (1978), "An analysis of approximations for maximizing submodular set functions—I", *Mathematical Programming* 14, 265–294.
* OASIS CAP 1.2: <https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.html>
* Waze CIFS: <https://developers.google.com/waze/data-feed/road-closure-information>
* Ankara underpass sensors (Sözcü, 8 Dec 2023): <https://www.sozcu.com.tr/ankara-da-alt-gecitlerde-yeni-onlem-su-baskinini-onceden-algilayan-sistem-kurulacak-p6296>
* Istanbul event sources (accessed 2026-12-07 and 2026-12-08; each row gives its own access and archive date): `src/resiroute/data/istanbul/SOURCES.md`
