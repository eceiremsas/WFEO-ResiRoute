<p align="center">
  <img src="docs/assets/banner.svg" alt="ResiRoute: on a synthetic sag in Beykoz with a simulated median depth of 0.19 m, the 4x2 ambulance is likely closed while a large SUV meets no known obstruction" width="100%">
</p>

<p align="center">
  <a href="https://eceiremsas.github.io/WFEO-ResiRoute/"><img alt="Live demo" src="https://img.shields.io/badge/live_demo-open_dashboard-c8102e?style=for-the-badge"></a>
  <a href="docs/JURY_GUIDE.md"><img alt="Jury guide" src="https://img.shields.io/badge/jury_guide-6_minutes-14324a?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="https://github.com/eceiremsas/WFEO-ResiRoute/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/eceiremsas/WFEO-ResiRoute/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/eceiremsas/WFEO-ResiRoute/actions/workflows/pages.yml"><img alt="Live demo deployment" src="https://github.com/eceiremsas/WFEO-ResiRoute/actions/workflows/pages.yml/badge.svg"></a>
  <img alt="Python 3.11 | 3.12 | 3.13" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-1f6fa8">
  <a href="https://github.com/astral-sh/ruff"><img alt="Ruff" src="https://img.shields.io/badge/lint-ruff-261230"></a>
  <img alt="OASIS CAP 1.2" src="https://img.shields.io/badge/OASIS-CAP_1.2-e0a100">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-3d5568"></a>
</p>

<p align="center">
  <b>Open-data decision support for multi-vehicle transport access during disasters.</b><br>
  WFEO Hackathon 2027 · Challenge 4 · <a href="#türkçe-özet">Türkçe özet</a>
</p>

---

On the night of 14 October 2026 Istanbul had its heaviest rain in 41 years. Underpasses filled,
cars were swept away on the Şile road, and two people died that night, both on foot; by 19 October
the governor's office counted six deaths in Istanbul, as people swept away in Ayazağa were found
([ERRATA E14](docs/ERRATA.md#e14-death-toll-two-on-the-night-at-least-six-by-19-october)). Between 06:00 and 20:00,
2,518 calls reached AFAD and 112 and 47 people were trapped
([sources](docs/submission/TECHNICAL_DESIGN.md#1-the-night-of-14-october-2026)). On such a night a
dispatcher has one question: *which roads can my ambulance still use?*

The maps in use do not answer it, because the road network does not close for everyone at once:
it closes **by vehicle class**. A Ford Transit panel-van ambulance may wade 0.20 m of water
(owner's manual); a large SUV is stable up to 0.50 m (Australian Rainfall and Runoff, Project 10).
The van limit depends on the fleet (a Mercedes Sprinter 4x2 is rated 0.50 m), so it is a parameter
each city sets. The same road can be open to civilians and closed to the ambulance, and the
navigation and disaster tools we reviewed do not document that distinction.

**ResiRoute makes it.** It computes, for every road link and **each of eight road-user classes**, the
probability that the link is impassable, measures how many people lose ambulance access (with
more weight for care homes, dialysis centres, group homes for people with disabilities and
maternity units), and proposes team relocations, closures and emergency corridors. Nothing takes
effect until a named person approves it, and each kind of decision is shown with the authority
that owns it. Approved decisions go out as a draft public alert in the CAP format for the alert
authority, a Waze closure feed, map layers, 160-character SMS and a printed decision book that
works without power or internet.

**What works on any flood map, and what the real night taught us.** ResiRoute's core, closures by
vehicle class, people-weighted ambulance coverage and approval by the competent authority, works
on top of whichever flood ranking feeds it. We then tested our own ranking against the real event,
with the test fixed and published before scoring. Among its top 1 % of roads it found one of six
reported flood points; the engineer's rule (underpasses where it rained most) found two. One point
apart on six points is a gap this test cannot separate from chance (paired 95 % interval −50 to 0
points), so our ranking is not yet better than the rule, and neither hypothesis is supported
([Validation](#validation)). ResiRoute is therefore useful today with the rule as its ranking:
its cheapest tier pairs the rule with the printed decision book. Its own ranking has a known path to
improve: İSKİ's underpass inventory, without which every underpass looks the same to the model. A
later rerun with the v1.3 code, which is post-hoc and not preregistered, gives the same verdict.

<p align="center">
  <a href="https://eceiremsas.github.io/WFEO-ResiRoute/#vehicle=ambulance_2x4&link=L0605v">
    <img src="docs/assets/dashboard.png" alt="Operator dashboard: road links coloured by status for a 4x2 ambulance, depth ladder for a flooded sag in Beykoz, coverage figures and proposed team moves" width="100%">
  </a>
  <br><sub>Operator dashboard, 4x2 ambulance view. The depth ladder compares the simulated water depth with each vehicle class's threshold. Click the image to open this exact view.</sub>
</p>

## Contents

- [Key results](#key-results)
- [Try it](#try-it)
- [How it works](#how-it-works)
- [What is implemented](#what-is-implemented)
- [Validation](#validation)
- [Design rules](#design-rules)
- [Data provenance and limitations](#data-provenance-and-limitations)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Development](#development)
- [Türkçe özet](#türkçe-özet)

## Key results

Synthetic replay of the 14 October 2026 event on the synthetic Asian-side demonstration network
(invented roads under real district names), computed with the v1.3 engine. The synthetic replay
rainfall matches the 25-year, 180-minute northern convective scenario; because infrared satellite
rainfall can underestimate convective bursts, the system steps up one level to the 50-year
scenario. None of these figures is a measurement of the real event.

<table>
<tr>
<td width="50%" valign="top">

**Same water, different answers**

| Vehicle class | Closed | Likely closed |
|---|---:|---:|
| Passenger car | 12 | 14 |
| Large SUV | 4 | 18 |
| **Ambulance, 4x2 panel van** | **16** | **33** |
| Ambulance, 4x4 | 4 | 18 |
| Fire / high-water vehicle | 4 | 17 |

**15 links** (of 296) are open for a large SUV but likely closed for a 4x2 ambulance
(`ambulance_2x4`) when both classes use the same 10 % threshold: 6 sags, 4 streets, 3 torrent
roads and 2 underpasses. With the stricter 5 % emergency threshold the count is **27** (15
streets, 7 sags, 3 torrent roads, 2 underpasses). None is "closed" for the 4x2; most street links
close through the assumed 0.10 m flowing-water rule.

</td>
<td width="50%" valign="top">

**Critical access (weighted coverage)**

| Service | Before | During | After moves |
|---|---:|---:|---:|
| Ambulance, 8 min | 83.0 % | **33.1 %** | **50.5 %** |
| Fire, 10 min | 87.5 % | 81.5 % | 81.5 % |

Scenario: the stepped-up 50-year replay with field reports. Coverage counts people, weighted by
how often they need an ambulance. The deterministic 33.1 % is optimistic: over 100 Monte Carlo
draws of the flood, expected coverage is 30.9 % if teams re-route around the closures they meet
and 26.5 % if they keep the planned route. The district labelled Beykoz is hit hardest: its steep
torrent roads carry water at 3.1 m/s, above 3.0 m/s, the ARR limit for passenger vehicles that we
also apply to ambulances and fire trucks, and its coverage falls to 8.9 % (access-loss Gini 0.41).
Two ambulance moves, each adding at least one point and taking at most 20 minutes, bring coverage
to 50.5 %; no fire-crew move adds a full point, so none is proposed. On **the same storm**, a plan
made the day before from a synthetic forecast reaches **50.6 %**, as good as the plan made during
the storm (50.5 %), against 38.9 % for a plan that ignores the flood and 35.6 % for random moves;
its advantage is that teams move before the roads close. The synthetic forecast has the storm in
the right place. On the real night the free ECMWF forecast saw only a 2-year storm; under the
v1.3 rules (post-hoc) the Istanbul plan finds no move worth a point, and the frozen run's
+1.7 points came from repositioning unoptimised synthetic teams ([Validation](#validation)). That
is why ResiRoute steps up one
storm level and re-plans as the gauges report. The full chain runs in **about one second or
less** on a laptop (hardware-dependent).

</td>
</tr>
</table>

> All figures come from **synthetic** inputs (network, team positions, rainfall replay) and
> demonstrate the method, not a forecast for Istanbul.

## Try it

### In the browser (no installation)

**[Open the live demo](https://eceiremsas.github.io/WFEO-ResiRoute/)**. The dashboard runs on a
snapshot pre-computed by the real engine (12 runs). Approvals, rejections and the SHA-256 audit
chain run in your browser and are kept only until the page is reloaded (the banner says so).
Keyboard and screen-reader users open a link's depth ladder from the list of closed links on the
*Decision* tab. The [jury guide](docs/JURY_GUIDE.md) walks through it in six minutes.

### Locally

Requires Python 3.11 or newer.

```bash
git clone https://github.com/eceiremsas/WFEO-ResiRoute.git
cd WFEO-ResiRoute
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
# exact versions of the tested run: pip install -r requirements-lock.txt, then pip install -e . --no-deps

python main.py                         # same as `resiroute serve`, and opens the browser
resiroute serve                        # dashboard + API on http://127.0.0.1:8000 (all 288 scenarios)
python -m resiroute serve              # the same CLI without the console script
resiroute demo                         # replay the event and print the decision summary
resiroute validate                     # validation tests A-E -> outputs/validation.md
resiroute validate --dataset istanbul-oct2026   # frozen measured validation; runs only at tag v1.2.0 (code fingerprint lock)
resiroute decision-book                # printed decision book, B1 watch list + 28 scenarios, 50 pages -> outputs/karar-kitabi.pdf
resiroute export --approve-as "Name"   # list proposals and print the run fingerprint; approves nothing
resiroute export --approve-as "Name" --role skkm emniyet --run-fingerprint <12 hex> --approve R0001 R0004   # publish only these; each item needs a competent role
resiroute static-demo                  # rebuild the snapshot behind the serverless dashboard
resiroute live-forecast                # today's ECMWF rain forecast for the gauges (needs internet)
python -m resiroute.static_istanbul --names-only   # place names in the frozen Istanbul tab (see ARCHITECTURE)
```

`export` works in two steps. The first call lists the proposed recommendations and prints
`Run fingerprint: <12 hex>`; it approves nothing and writes nothing to an audit file. Recommendation
ids are positional and change with the inputs and options (`--samples`, `--scenario`), so the
second call must repeat the fingerprint: if it is missing or the recomputed recommendations no
longer match it, nothing is approved and the command exits with status 2.

`serve` and `export` keep the SHA-256 audit log in memory unless `--audit-path FILE` is given
(for example `resiroute serve --audit-path audit.jsonl`): the file is verified when it is loaded,
extended with every decision, and refused if its chain is broken; recommendation ids continue
after the highest id in it. Set `RESIROUTE_API_TOKEN` before `resiroute serve` to require
`Authorization: Bearer <token>` on approve and reject; without it the server runs in demo mode
and says so ([docs/API.md](docs/API.md), [SECURITY.md](SECURITY.md)). Command-line errors (an
unknown scenario, a refused approval, a broken audit chain) print one line on stderr and exit
with status 2; characters the console cannot encode are printed as `?`, files are always UTF-8.

Opening `src/resiroute/web/index.html` directly from disk also works: the dashboard switches to
the bundled snapshot when no server answers. The interface is in Turkish and English: add
`#lang=en` or `#lang=tr` to the address, or use the TR/EN switch in the top bar.

### With Docker

```bash
docker build -t resiroute .
docker run -p 8000:8000 resiroute
```

API documentation: `http://127.0.0.1:8000/docs` · Endpoint reference: [docs/API.md](docs/API.md)

<details>
<summary><b>More screenshots</b></summary>
<br>

| Car view of the same event | Validation tab | Phone |
|---|---|---|
| <img src="docs/assets/dashboard-car.png" alt="Dashboard, passenger car view" width="420"> | <img src="docs/assets/dashboard-validation.png" alt="Validation tests A to E in the dashboard" width="420"> | <img src="docs/assets/dashboard-mobile.png" alt="Dashboard on a phone" width="160"> |

</details>

## How it works

```mermaid
flowchart LR
    subgraph P["1 · Hazard plug-ins (designed inputs; live feeds: pilot phase 3)"]
        F["Flood<br/>H SAF H60B/H90 · MTG LI · ECMWF"]
        W["Wildfire<br/>LSA SAF FRP · FIRMS"]
        L["Landslide<br/>NASA LHASA"]
        E["Earthquake<br/>AFAD · ShakeMap"]
        R["Field reports<br/>112 · crews · drivers"]
        O["Post-event<br/>Copernicus GFM · OPERA"]
    end
    subgraph X["2 · Shared engine"]
        PB["Passability per vehicle class<br/>Monte Carlo P(blocked)"]
        G["One routing graph<br/>per vehicle class"]
        C["Weighted coverage · Gini"]
        M["Constrained MCLP relocation<br/>+ sensitivity"]
        K["Corridors · closures"]
    end
    subgraph D["3 · Human decision"]
        A["Approval queue<br/>named operator"]
        H[("SHA-256<br/>audit chain")]
    end
    subgraph Y["4 · Distribution"]
        I["Institutions<br/>decision book · GeoJSON"]
        T["Crews<br/>vehicle routes · SMS"]
        V["Drivers<br/>Waze CIFS"]
        Z["Citizens<br/>CAP 1.2 TR·EN·AR·FA"]
    end
    WL["Green + Resilience<br/>credit wallet"]
    P --> PB --> G --> C --> M --> A
    PB --> K --> A
    A --> H
    A --> I & T & V & Z
    Z -.-> WL
```

The sources in block 1 are what each plug-in is designed to read; the repository ships file
parsers and synthetic inputs. One live source is connected, as an optional view: the ECMWF rain
forecast for the Istanbul gauges, read from Open-Meteo by the dashboard's Istanbul tab or by
`resiroute live-forecast`; it is labelled simulated and drives no recommendation. The other live
connectors are pilot phase 3 (see [docs/ROADMAP.md](docs/ROADMAP.md)). Every plug-in answers through one interface
(`HazardPlugin.assess`) with either a water-depth sample or a blockage probability, so a new hazard never changes the engine. Mechanisms combine as
`P_block = 1 − (1 − P_exceed) · Π(1 − p_i)`.

**From rainfall to a closed road.** The scenario library (8 return periods from 2 to 500 years ×
3 durations × pumps working/failed × dry/wet soil = 96 scenarios per spatial rainfall pattern; 288
on the demo network with three patterns) is computed before the event. Rain is routed in
5-minute steps: SCS-CN runoff fills the storage at underpasses and sags, drains empty it, and the
depth comes from the highest storage; streets carry the overflow as kerb gutter flow, read at the
wheel track; torrent streets use the peak 5-minute flow. Each scenario is sampled 400 times
(curve number, drainage, storage area and other stated uncertainties), giving
P(exceed | scenario), the probability that each vehicle class's limit (still-water depth,
depth × velocity, velocity ≤ 3.0 m/s) is exceeded. The rainfall intensity curves are illustrative,
not fitted to Istanbul data.

| Status | Condition |
|---|---|
| Closed | P ≥ 0.80 |
| Likely closed | P ≥ 0.10 (civilian vehicles) or P ≥ 0.05 (emergency vehicles), **or data missing or stale** |
| No known obstruction | below those thresholds and data current — the system never says "safe" |

Emergency routes never use a link with P ≥ 0.30; below that, each link costs P × 900 s of expected
stall time (an assumption).

**From closures to decisions.** Each team travels on its own vehicle class's graph, at storm
speeds. Coverage `C = Σ wᵢ·1[tᵢ ≤ T] / Σ wᵢ` counts people: each facility or population cell
weighs its occupants times how often they need an ambulance (for example care-home residents
about 6.4 times an adult of working age, from Tokuda et al. 2010; most occupant counts are
assumptions, listed in `network/model.py`). A greedy maximal-covering search moves teams under
three constraints (every district keeps a team, a move limit, staging point reachable within
20 min); a move is proposed only if it adds at least one point of coverage. The search is re-run
with weights perturbed by ±50 % and thresholds by ±20 % to report how stable the advice is.

```mermaid
sequenceDiagram
    autonumber
    participant Engine as ResiRoute engine
    participant Op as Duty operator
    participant Log as Audit chain
    participant Out as CAP · Waze · SMS · GeoJSON
    Engine->>Log: propose R0005 (close L0803h)
    Engine-->>Op: recommendation with rationale and P(blocked)
    Op->>Engine: approve R0005 (named)
    Engine->>Log: approve R0005, hash links to previous entry
    Engine->>Out: publish only approved items
    Note over Engine,Out: Unapproved items are never published (CAP and Waze answer HTTP 409)
```

Full equations and parameters: [docs/METHODOLOGY.md](docs/METHODOLOGY.md) ·
Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## What is implemented

| Proposal section | Module | Status |
|---|---|---|
| 3 · Hazard plug-ins (flood, wildfire, landslide, earthquake, field reports, post-event) | `resiroute.hazards` | ✅ with FIRMS CSV and AFAD JSON parsers |
| 4.1 · Scenario library | `resiroute.flood.scenarios` | ✅ 96 scenarios per rainfall pattern (288 on the demo) |
| 4.2 · SCS-CN runoff, 5-minute storage routing, kerb gutter flow, DEM correction | `resiroute.flood.hydrology` | ✅ |
| 4.3 · Monte Carlo exceedance, status classes | `resiroute.flood.montecarlo`, `resiroute.core.status` | ✅ |
| 4.4 · Operating modes, live scenario selection | `resiroute.flood.selection` | ✅ |
| 5 · Vehicle thresholds, Pregnolato speed function, per-class graphs | `resiroute.core`, `resiroute.engine` | ✅ 8 classes |
| 6.1 · Weighted coverage, Gini | `resiroute.access` | ✅ |
| 6.2 · Constrained MCLP, sensitivity analysis | `resiroute.access.relocation` | ✅ |
| 6.3 · Corridors, closures, approval, audit | `resiroute.decision` | ✅ SHA-256 hash chain |
| 7 · CAP 1.2, Waze CIFS, GeoJSON, SMS, decision book | `resiroute.dissemination` | ✅ CAP in TR · EN · AR · FA; SMS and book in Turkish |
| 8 · Green + Resilience wallet | `resiroute.wallet` | ✅ caps, ethics rule, k-anonymity |
| 10 · Validation tests A–E | `resiroute.validation` | ✅ |
| OpenStreetMap network import | `resiroute.network.osm` | ✅ optional `osmnx` |
| Istanbul data set `istanbul-oct2026` | `resiroute.data.istanbul`, `resiroute.network.datasets` | ✅ 51,865 links (OSM + Copernicus GLO-30), 30 gauges, 6 reported flooded points |
| Measured validation, preregistered | `resiroute.validation.measured`, `.observed`, `.metrics` | ✅ frozen 2026-12-09, run once; both hypotheses not supported |
| Live data connectors | — | Not yet: pilot phase 3 |
| Operator dashboard, API, CLI, serverless demo | `resiroute.web`, `resiroute.api`, `resiroute.cli` | ✅ |

## Validation

`resiroute validate` runs the validation design of the proposal (section 10).

| Test | Question | Result (synthetic) |
|---|---|---|
| **A** · Model | Are the 16 flooded points among the 20 top-ranked links (car `P_exceed`)? | recall@20 = **44 %** (7/16), every miss explained |
| **B** · Decision | Does a plan made from the synthetic day-ahead forecast protect access? | On the dashboard storm: forecast plan **50.6 %**, plan made during the storm 50.5 %, plan that ignores the flood 38.9 %, 20 random plans 35.6 %, no moves 33.1 %. On the 25-year replay: 71.7 %, 67.6 %, 45.4 %, 46.6 %, 38.9 % |
| **C** · DEM correction | Does the OSM tunnel/bridge correction change the ranking? | 44 % with vs 56 % without; a sensitivity run, not a benefit |
| **D** · Sensitivity | Same advice with weights ±50 % and thresholds ±20 %? | Identical in 2 of the 7 runs that can change the plan (random weights 2/5, thresholds 0/2); the 16 facility-kind runs are identical by construction (78 % of all 23) |
| **E** · Transfer | Does the same engine run a second hazard? | Wildfire: 1 closed + 26 likely closed (car), 2 moves, **0.02 s** |

Misses are reported, not hidden: three are ordinary streets flooded by blocked drains, which a
low-point model cannot represent, and six low points (three underpasses, three sags) received
less simulated water than the ranking cut-off. On the 25-year replay the forecast plan scores
4.1 points above the plan made with hindsight, which shows that the greedy search is not optimal.
Both synthetic forecasts share the event's spatial pattern. Details:
[docs/VALIDATION.md](docs/VALIDATION.md).
The measured test on the observed 13–15 October 2026 event (30 AKOM gauges, an OpenStreetMap
network box that leaves out Silivri and most of Çatalca and Şile, low points simulated from the Copernicus DEM, class-default
hydraulic attributes, 6 news-reported flooded points) runs under a
[preregistration](docs/PREREGISTRATION.md), frozen on 2026-12-09 before scoring. It tests the
model's recall in the top 1 % of links against a random ranking (B0, primary) and against the
underpass-and-rain baseline B1 (secondary). **Neither hypothesis is supported** by the single
frozen run: the model finds 1 of 6 points in the top 1 % (B1: 2 of 6). Its one hit is a
candidate link within the 75 m snapping radius of İncirli, ranked 9th of 51,865 links (B1 needs
96); the link the sources name ranks 83rd, and on the preregistered nearest-link metric the
model's recall@20 is 0 %. Improving the underpass ranking needs İSKİ's
underpass inventory (depths, pumps, drains), the first data request of the pilot.

**Post-hoc rerun (not preregistered).** After the frozen run we reran the same frozen inputs with
the v1.3 code ([report](docs/validation/istanbul-oct2026-posthoc.md)). Both hypotheses are still
not supported (top 1 %: model 1 of 6, random 21 %, B1 2 of 6). The İncirli hit falls from rank 9
to 127, so recall@20 is now 0 %. In the top 5 % of links the model finds 5 of 6 points (B1 4 of 6);
that cut-off was not preregistered, so we report it only as a description. The rerun also shows
the model is now too wet: 964 links have P ≥ 0.5 for a car, 686 of them sags, because the v1.3 sag
default fills a sag to car depth with 4.5 mm of excess runoff (kerb overflow is not modelled); the
uniform pumped-underpass default adds the rest. The v1.3 defaults were chosen after the frozen
outcome was known. The real day-ahead forecast (ECMWF) saw only a 2-year storm; under the v1.3
rules the Istanbul plan finds no move worth a point (the frozen run's +1.7 points came from
repositioning unoptimised synthetic teams). The frozen run stays the result of
record (reproducible at tag v1.2.0). The result is published as produced, with its
interpretation, in [docs/VALIDATION.md](docs/VALIDATION.md#measured-istanbul-1315-october-2026);
`resiroute validate --dataset istanbul-oct2026` reproduces it at that tag (`git checkout v1.2.0`); on
`main` it refuses to run, because the preregistration pins the SHA-256 of the frozen model code. Errors found after the freeze in
the frozen material are listed in [docs/ERRATA.md](docs/ERRATA.md); none changes a frozen number.

## Design rules

These rules from section 12 of the proposal are enforced in code and covered by tests:

- **Recommends, never commands.** The engine cannot approve its own recommendations; every channel
  calls `require_approved` and refuses anything else.
- **Never "safe".** Under uncertainty a road counts as closed or likely closed; missing or stale
  data becomes "likely closed".
- **Provenance everywhere.** Every value is labelled `measured`, `simulated`, `synthetic` or
  `estimate` in every output, including the printed book and the CAP message (`status: Exercise`).
- **Exercise material, no agency's name.** Public texts are marked as exercise material from a
  demonstrator: the public SMS starts with `TATBIKAT-ResiRoute`, the CAP sender is
  `resiroute-demo@example.org`, its `senderName` reads "ResiRoute exercise message (not an official agency)" and its
  headline starts with "EXERCISE:" ("TATBİKAT:" in Turkish); Waze descriptions start with
  "TATBİKAT / EXERCISE (ResiRoute)". The real alert authority decides whether and how anything is ever sent.
- **The right authority approves.** Each queue group names the body that decides it: Valilik/AFAD
  issue the public alert, the police with İBB Ulaşım close roads (KGM on its own roads), the
  provincial health command centre (İl Sağlık SKKM) moves ambulances, İBB İtfaiye moves fire crews,
  and AKOM coordinates and approves nothing. A role that is not competent for an item is blocked
  in the dashboard and refused by the API (HTTP 403); the role is self-asserted until a pilot adds
  sign-on (SECURITY.md). A public alert is approved only
  after a preview of every channel (SMS, CAP, Waze) with its area, named roads and a recipient
  estimate, and after the operator types `ONAY` / `CONFIRM`; name and role go into the audit
  chain. Public outputs name the approving role and the decision ID, never a person.
- **Public text that people can act on.** The public SMS gives the issue time (Turkish time,
  TRT), a 6-hour validity, the districts and named roads closed, and the advice not to enter water
  by car or on foot, after the US National Weather Service "Turn Around Don't Drown" guidance. It
  gives no metro advice, because the tool does not know which lines run. CAP messages follow the
  Alert / Update / All clear / Cancel lifecycle with references; `sent` is the approval time.
- **Tamper evidence.** Every proposal, approval and rejection is appended to a SHA-256 hash chain
  that is verified on each read, in Python and in the browser.
- **Credits never touch routing.** The wallet package does not import the engine; reports suppress
  groups smaller than ten cards.

## Data provenance and limitations

| Synthetic in the demonstration | From the proposal and its sources | Illustrative, to be calibrated |
|---|---|---|
| Road network and hydrological attributes, facilities, stations, team positions, field reports, wildfire hotspots, landslide cells, rainfall replay and forecast, flooded-point list, fare-card taps | Vehicle thresholds, status classes, equations, weights, coverage thresholds, validation design | IDF curve (MGM), fragility curves (bridge inventory), civil-congestion factor (traffic counts), emission factors |

The measured Istanbul data set is different: gauge totals are measured (AKOM), the six flooded
points are news-reported (checked against archives by an AI assistant, then reviewed by Ece İrem ŞAŞ on 2026-12-11),
the road geometry is OpenStreetMap, low points are simulated from the DEM, hydraulic attributes
are class-default assumptions and teams are synthetic.

Known limits: the 4x2 ambulance threshold is a fleet parameter (0.20 m from one van's manual,
0.50 m for another van) and its flowing-water rule is an assumption; free satellites cannot see
water inside an underpass; infrared rainfall can underestimate convective bursts, so it selects a
scenario rather than supplying millimetres; by default live selection matches 3-hour
totals (30- and 60-minute maxima can be matched, but the demo does not feed them), so short bursts
are under-selected there; P is conditional on the chosen scenario and not yet calibrated; team
moves come from a greedy search that is not optimal; the CAP alert area is the outline of the
district's road nodes, not the official district boundary. Full list:
[docs/DATA_AND_LIMITATIONS.md](docs/DATA_AND_LIMITATIONS.md).

## Repository layout

```
src/resiroute/
├── core/            vehicle classes, status classes, depth–speed function
├── flood/           rainfall, hydrology, scenario library, Monte Carlo, live selection
├── hazards/         plug-in interface, six plug-ins, open-data parsers
├── network/         network model, synthetic demo network, OSM import
├── engine/          passability per vehicle class, vehicle-class routing
├── access/          coverage, equity, relocation (MCLP), sensitivity
├── decision/        recommendations, approval workflow, audit chain
├── dissemination/   CAP 1.2, Waze CIFS, GeoJSON, SMS, decision book
├── wallet/          Green + Resilience credits
├── validation/      tests A–E (synthetic suite) and the measured Istanbul validation
├── data/istanbul/   measured data set: network shards, gauges, flooded points, preregistration, SOURCES.md
├── web/             operator dashboard, static backend, demo snapshot
├── api/             FastAPI application
├── pipeline.py      end-to-end orchestration
├── service.py       application service shared by API and CLI
├── provenance.py    provenance labels (measured, simulated, synthetic, estimate)
├── demo_data.py     synthetic event inputs of the demonstration
├── static_demo.py   snapshot builder for the serverless dashboard
├── static_istanbul.py  data for the measured Istanbul tab
└── cli.py           command-line interface
tests/               544 tests mirroring the package (incl. Node parity test of the browser backend)
docs/                jury guide, architecture, methodology, validation, preregistration, API, roadmap,
                     contracts, written submission, proposal
scripts/             network build, rain timing fetch, result filling, screenshot capture
```

## Documentation

| Document | Contents |
|---|---|
| [Jury guide](docs/JURY_GUIDE.md) | Six-minute walkthrough of the live demo and common questions |
| [Architecture](docs/ARCHITECTURE.md) | Layers, data flow, design decisions, scaling to a city |
| [Methodology](docs/METHODOLOGY.md) | Every equation and parameter with the module that implements it |
| [Validation](docs/VALIDATION.md) | Measured Istanbul test and synthetic tests A–E in detail |
| [Preregistration](docs/PREREGISTRATION.md) | Parameters and hypothesis of the measured Istanbul validation, frozen before scoring |
| [Errata](docs/ERRATA.md) | Errors found after the freeze in the frozen preregistration, data set and report |
| [Data and limitations](docs/DATA_AND_LIMITATIONS.md) | Sources, provenance labels, what is synthetic, calibration needs |
| [Istanbul sources](src/resiroute/data/istanbul/SOURCES.md) | Every source, quote and archive link of the measured data set |
| [Contracts](docs/CONTRACTS.md) | Stable interfaces between work packages (data sets, loaders, reports, CLI) |
| [API](docs/API.md) | HTTP endpoints |
| [Roadmap](docs/ROADMAP.md) | From demonstration to pilot |
| [Written submission](docs/submission/) | WFEO Hackathon 2027 submission: technical design, feasibility study, video script, criteria map, checklist |
| [Technical proposal](docs/proposal/) | Original proposal (Turkish, PDF) |

## Development

```bash
pip install -e ".[dev]"
pytest                  # 544 tests collected (Node tests skip without Node.js)
ruff check src tests scripts   # ruff pinned to 0.17.6 in the dev extra
pre-commit install      # optional: lint on every commit
```

Branching model (Git Flow), Conventional Commits and quality gates:
[CONTRIBUTING.md](CONTRIBUTING.md). Release history: [CHANGELOG.md](CHANGELOG.md).
Security: [SECURITY.md](SECURITY.md). Citation: [CITATION.cff](CITATION.cff).

## Türkçe özet

**ResiRoute**, afet anında ulaşım ağının **araç sınıfına göre** kapandığı fikrine dayanır.
Ford Transit panelvan ambulansın su geçiş sınırı 0,20 m, büyük SUV'unki 0,50 m'dir; aynı yol
sivile açıkken ambulansa kapalı olabilir. Panelvan sınırı filoya bağlıdır (Mercedes Sprinter 4x2
için 0,50 m), bu yüzden her şehir kendi değerini girer. İncelediğimiz navigasyon ve afet araçlarının belgelerinde bu ayrım
yer almıyor. 14 Ekim 2026 gecesi İstanbul'da alt geçitler doldu, Şile yolunda araçlar sürüklendi
ve o gece ikisi de yaya olan iki kişi hayatını kaybetti; kayıplar bulundukça İstanbul'daki can
kaybı 19 Ekim'e kadar altıya çıktı.

Sistem her tehlikeyi en hızlı gören açık veri kaynağından almak üzere tasarlanmıştır (EUMETSAT H
SAF, MTG, ECMWF, FIRMS, LHASA, AFAD, saha raporları; canlı bağlantılar pilotun 3. aşamasında). Her
yol parçası ve her araç sınıfı için geçilebilirliği Monte Carlo ile olasılık olarak hesaplar,
ambulans erişimini kaybeden kişi sayısını ölçer (bakım evi, diyaliz merkezi, engelli bakım evi ve
doğumevi sakinleri daha yüksek ağırlıkla), ekip kaydırma, yol kapatma ve acil koridor önerileri
üretir.

**Demo sonuçları (sentetik veri, v1.3 motoru; ilçe adları sentetik ızgaradaki etiketlerdir):**
4x2 ambulans için 16 kapalı + 33 muhtemelen kapalı bağlantı, büyük SUV için 4 + 18. İki sınıf
için aynı %10 eşiği kullanıldığında 296 bağlantıdan 15'i büyük SUV'a açık, 4x2 ambulansa
muhtemelen kapalı; acil araçlar için daha sıkı %5 eşiğiyle bu sayı 27. Kişi ağırlıklı 8 dakikalık
ambulans kapsaması kuru ağda %83,0'tan fırtınada %33,1'e düşüyor (100 Monte Carlo çekilişinde
beklenen değer: ekipler yeniden rota çizerse %30,9, planlanan rotada kalırsa %26,5). Fırtına sırasında önerilen iki ambulans kaydırması (her biri en az bir
puan katmalı ve en çok 20 dakika sürmeli) kapsamayı %50,5'e çıkarıyor (50 yıllık, saha raporlu
sentetik senaryo). Aynı fırtınada bir gün önceki sentetik tahminle yapılan plan %50,6'ya ulaşıyor:
fırtına sırasında tam bilgiyle yapılan plan kadar iyi, ama ekipler yollar kapanmadan yer
değiştiriyor; seli hesaba katmayan plan %38,9'da, rastgele kaydırmalar %35,6'da kalıyor. Sentetik
tahmin fırtınanın yerini biliyordu; gerçek gecede ECMWF tahmini yalnızca 2 yıllık bir fırtına
gördü. v1.3 kurallarıyla (post-hoc, ön kayıt dışı) İstanbul planı hiçbir kaydırma önermiyor;
dondurulmuş koşudaki +1,7 puan, optimize edilmemiş sentetik ekiplerin yeniden yerleşiminden geldi. Bu yüzden ResiRoute gözlem tahminle
uyuşmadığında bir üst senaryoya çıkar ve yağış geldikçe planı yeniler. Beykoz etiketli ilçe dik
sel yollarıyla kesiliyor (akış hızı 3,1 m/s; binek araçlar için ARR sınırı 3,0 m/s, acil araçlara
da ihtiyatla uygulanıyor; kapsama %8,9). Tüm zincir bir dizüstü bilgisayarda yaklaşık bir saniye
veya daha kısa sürede çalışıyor.

**Ölçülmüş doğrulama (İstanbul, 13–15 Ekim 2026):** puanlamadan önce dondurulan protokolle
yapılan tek çalıştırmada iki hipotez de desteklenmedi: bağlantıların ilk %1'inde model 6 su basan
noktadan 1'ini, "yağış alan alt geçitler" kuralı (B1) 2'sini buldu. Modelin bulduğu nokta,
İncirli'de 75 m yakalama yarıçapındaki bir aday bağlantıyla 51.865 bağlantı içinde 9. sıradadır;
kaynakların gösterdiği bağlantı 83. sıradadır, en yakın bağlantı ölçütünde ilk 20'deki isabet
oranı %0'dır. Ağ, Silivri ile Çatalca ve Şile'nin büyük kısmını dışarıda bırakan bir kutudur.
Sonuç olduğu gibi yayımlandı; alt geçit sıralamasının iyileşmesi İSKİ'nin alt geçit envanterine
bağlıdır. Dondurulmuş çalıştırmadan sonra aynı girdilerle v1.3 koduyla yapılan, ön kayda bağlı
olmayan (post-hoc) tekrar çalıştırmada da iki hipotez desteklenmedi (ilk %1: model 6'da 1, B1
6'da 2); İncirli isabeti 9. sıradan 127. sıraya indi. İlk %5'te model 6 noktanın 5'ini buluyor
(B1 4'ünü), ancak bu eşik ön kayıtta yoktu ve yalnızca betimleyici olarak verilir. Yeni model
fazla ıslaktır: araba için P ≥ 0,5 olan 964 bağlantının 686'sı çukur noktadır (v1.3 varsayılanı).
Kayıt sonucu
dondurulmuş çalıştırmadır (v1.2.0 etiketi). Dondurmadan sonra bulunan hatalar
[docs/ERRATA.md](docs/ERRATA.md) dosyasındadır.

**Tasarım kuralları:** sistem öneri verir, karar vermez; her karar adı belirtilen bir operatörün
onayıyla yürürlüğe girer ve SHA-256 hash zincirli denetim kaydına yazılır. Her öneri grubu yetkili
kurumuyla gösterilir: vatandaş uyarısını Valilik/AFAD, yol kapatmayı Emniyet ile İBB Ulaşım (KGM
yollarında KGM), ambulans kaydırmayı İl Sağlık SKKM, itfaiye kaydırmayı İBB İtfaiyesi onaylar;
AKOM koordine eder. Vatandaş uyarısı, her kanalın (SMS, CAP, Waze) alan, yol adları ve tahmini alıcı sayısıyla
önizlemesinden sonra operatör `ONAY` yazınca onaylanır. Vatandaş SMS'i saat (TRT), 6 saatlik
geçerlilik, ilçe ve kapalı yol adlarını ve "suya araçla/yaya girmeyin" uyarısını içerir; metro
önerisi vermez. CAP alanı ilçenin resmî sınırı değil, ilçedeki yol düğümlerinin dış çizgisidir.
Belirsizlikte yol kapalı veya muhtemelen kapalı sayılır, hiçbir yol "güvenli" ilan edilmez. Onaylanan kararlar uyarı makamı için CAP 1.2 taslağı,
Waze CIFS, GeoJSON, 160 karakterlik SMS ve elektrik/internet kesintisinde kullanılacak basılı
karar kitabı olarak dağıtılır. Yeşil + Dayanıklılık Kredisi cüzdanı (GPS kullanmadan talep
tarafı) yalnızca sentetik veride çalışan bir gelecek çalışmadır ve pilotun kapsamı dışındadır.

**Denemek için:** [canlı demo](https://eceiremsas.github.io/WFEO-ResiRoute/) (kurulum gerekmez) ya
da `pip install -e ".[dev]"` ardından `resiroute serve` ve `http://127.0.0.1:8000`.
Hakemler için altı dakikalık tur: [docs/JURY_GUIDE.md](docs/JURY_GUIDE.md).

Demo ağı ve demo olay verileri **sentetiktir** ve her ekranda ve çıktıda öyle etiketlenir. Ölçülmüş
İstanbul doğrulaması ise ölçülmüş AKOM istasyon toplamlarını, haberlerden derlenen altı su basan
noktayı ve OpenStreetMap yol ağını kullanır; ekipler orada da sentetiktir. Yöntem, eşikler ve
doğrulama tasarımı teknik belgeyle uyumludur.

## Licence

MIT, see [LICENSE](LICENSE). OpenStreetMap data © OpenStreetMap contributors (ODbL). Elevation:
the network's sags and torrent links were derived from a filtered (3×3 minimum) Copernicus GLO-30
DEM, which is an adaptation; as the licence requires: "produced using Copernicus WorldDEM-30 © DLR
e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the
European Union and ESA; all rights reserved". The organisations in charge of the Copernicus
programme by law or by delegation do not incur any liability for any use of the Copernicus
WorldDEM-30. Basemap tiles (measured Istanbul view only, optional, loaded online): OpenStreetMap
standard tiles, © OpenStreetMap contributors, used under the OSM tile usage policy (light traffic,
attribution shown). The synthetic demonstration map has no basemap.
