<p align="center">
  <img src="docs/assets/banner.svg" alt="ResiRoute: the same 0.34 m of water closes the road to a 4x2 ambulance but not to a large SUV" width="100%">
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
  <b>Satellite- and open-data-based decision support for multi-vehicle transport access during disasters.</b><br>
  WFEO Hackathon 2027 · Challenge 4 · <a href="#türkçe-özet">Türkçe özet</a>
</p>

---

On the night of 14 October 2026 Istanbul had its heaviest rain in 41 years. Underpasses filled,
cars were swept away on the Şile road, and two people died, both on foot. Between 06:00 and 20:00,
2,518 calls reached AFAD and 112 and 47 people were trapped
([sources](docs/submission/TECHNICAL_DESIGN.md#1-the-night-of-14-october-2026)). On such a night a
dispatcher has one question: *which roads can my ambulance still use?*

No map answers it, because the road network does not close for everyone at once: it closes **by
vehicle class**. A 2x4 panel-van ambulance may wade 0.20 m of water (Ford Transit owner's manual);
a large SUV is stable up to 0.50 m (Australian Rainfall and Runoff, Project 10). The same road can
be open to civilians and closed to the ambulance, and the navigation and disaster tools we reviewed
do not document that distinction.

**ResiRoute makes it.** It computes, for every road link and **every vehicle class**, the
probability that the link is impassable, measures the loss of ambulance access to dialysis centres,
care homes, maternity units and schools, and proposes team relocations, closures and emergency
corridors. Nothing takes effect until a named person approves it. Approved decisions go out as a
draft public alert in the CAP format for the alert authority, a Waze closure feed, map layers,
160-character SMS and a printed decision book that works without power or internet.
<!-- SYNC: public text -->

**What we learned on the real event.** In a test fixed before scoring, our flood ranking found one
of six reported flood points among its top 1 % of roads; the engineer's rule (underpasses where it
rained most) found two. Without İSKİ's underpass inventory the model cannot tell underpasses apart;
the vehicle-class, coverage and approval layers work on top of either ranking
([Validation](#validation)). <!-- SYNC: model numbers -->

<p align="center">
  <a href="https://eceiremsas.github.io/WFEO-ResiRoute/#vehicle=ambulance_2x4&link=L0707h">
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
(invented roads under real district names). The synthetic replay rainfall matches the 25-year,
180-minute northern convective scenario; because
infrared satellite rainfall can underestimate convective bursts, the system steps up one level to
the 50-year scenario. None of these figures is a measurement of the real event.

<table>
<tr>
<td width="50%" valign="top">

**Same water, different answers**

| Vehicle class | Closed | Likely closed |
|---|---:|---:|
| Passenger car | 3 | 5 |
| Large SUV | 3 | 2 |
| **Ambulance, 2x4 panel van** | **15** | **4** |
| Ambulance, 4x4 | 3 | 1 |
| Fire / high-water vehicle | 3 | 1 |

**14 links** are open for a large SUV but closed or likely closed for a 2x4 ambulance.
<!-- SYNC: model numbers -->

</td>
<td width="50%" valign="top">

**Critical access (weighted coverage)**

| Service | Before | During | After moves |
|---|---:|---:|---:|
| Ambulance, 8 min | 86.6 % | **76.2 %** | **100 %** |
| Fire, 10 min | 82.5 % | 82.5 % | 88.8 % |

Scenario: the stepped-up 50-year replay with field reports, as shown on the live dashboard. All
loss falls in the district labelled Beykoz (Gini 0.75, the maximum for four districts). Three
ambulance moves and one fire-crew move (at most three per service) restore access; the full chain
runs in **about one second or less** on a laptop (hardware-dependent). <!-- SYNC: model numbers -->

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

resiroute serve                        # dashboard + API on http://127.0.0.1:8000 (all 216 scenarios)
resiroute demo                         # replay the event and print the decision summary
resiroute validate                     # validation tests A-E -> outputs/validation.md
resiroute validate --dataset istanbul-oct2026   # measured validation against the frozen preregistration
resiroute decision-book                # printed decision book, 18 scenarios -> outputs/karar-kitabi.pdf
resiroute export --approve-as "Name"   # list proposals and print the run fingerprint; approves nothing
resiroute export --approve-as "Name" --run-fingerprint <12 hex> --approve R0001 R0004   # publish only these
resiroute static-demo                  # rebuild the snapshot behind the serverless dashboard
python -m resiroute.static_istanbul    # measured Istanbul tab (release branch only, see ARCHITECTURE)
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
parsers and synthetic inputs, and no live feed is connected yet (live connectors are pilot phase 3,
see [docs/ROADMAP.md](docs/ROADMAP.md)). Every plug-in answers through one interface
(`HazardPlugin.assess`) with either a water-depth sample or a blockage probability, so a new hazard never changes the engine. Mechanisms combine as
`P_block = 1 − (1 − P_exceed) · Π(1 − p_i)`.

**From rainfall to a closed road.** The scenario library (6 return periods × 3 durations × 3
spatial patterns × pumps working/failed × dry/wet soil = 216 scenarios) is computed before the
event with SCS-CN runoff, drainage capacity and fill-and-spill ponding at underpasses and sags;
torrent streets use Manning sheet flow. Each scenario is sampled 400 times (curve number,
drainage, storage area), giving the probability that each vehicle class's envelope is exceeded.

| Status | Condition |
|---|---|
| Closed | P ≥ 0.8 |
| Likely closed | 0.3 ≤ P < 0.8, **or data missing or stale** |
| No known obstruction | P < 0.3 and data current — the system never says "safe" |

**From closures to decisions.** Each team travels on its own vehicle class's graph. Coverage is
`C = Σ wᵢ·1[tᵢ ≤ T] / Σ wᵢ` with weights dialysis 5, care home 4, maternity 3, school 3; a greedy
maximal-covering search moves teams under three constraints (every district keeps a team, a move
limit, staging point reachable within 30 min) and is re-run with weights ±50 % and thresholds
±20 % to report how stable the advice is.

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
| 4.1 · Scenario library | `resiroute.flood.scenarios` | ✅ 216 scenarios |
| 4.2 · SCS-CN runoff, drainage, ponding, DEM correction | `resiroute.flood.hydrology` | ✅ |
| 4.3 · Monte Carlo exceedance, status classes | `resiroute.flood.montecarlo`, `resiroute.core.status` | ✅ |
| 4.4 · Operating modes, live scenario selection | `resiroute.flood.selection` | ✅ |
| 5 · Vehicle thresholds, Pregnolato speed function, per-class graphs | `resiroute.core`, `resiroute.engine` | ✅ 8 classes |
| 6.1 · Weighted coverage, Gini | `resiroute.access` | ✅ |
| 6.2 · Constrained MCLP, sensitivity analysis | `resiroute.access.relocation` | ✅ |
| 6.3 · Corridors, closures, approval, audit | `resiroute.decision` | ✅ SHA-256 hash chain |
| 7 · CAP 1.2, Waze CIFS, GeoJSON, SMS, decision book | `resiroute.dissemination` | ✅ TR · EN · AR · FA |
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
| **A** · Model | Are the 16 flooded points among the 20 top-ranked links (car `P_exceed`)? | recall@20 = **50 %** (8/16), every miss explained |
| **B** · Decision | Would a move chosen from the synthetic day-ahead forecast alone have helped? | **+21.5 points** of critical access (78.5 % → 100 %, scored on the matched 25-year flood-only replay) |
| **C** · DEM correction | Does the OSM tunnel/bridge correction help? | 50 % vs 44 % recall |
| **D** · Sensitivity | Same advice under weights ±50 %, thresholds ±20 %? | **88 %** identical; first move stable in 100 % |
| **E** · Transfer | Does the same engine run a second hazard? | Wildfire: 1 + 13 closures, 2 moves, **0.02 s** |

Misses are reported, not hidden: three are ordinary streets flooded by blocked drains, which a
low-point model cannot represent, and five low points received less simulated water than the
ranking cut-off. Details: [docs/VALIDATION.md](docs/VALIDATION.md).

The table above is the **synthetic** replay; its coverage figures (test B, 78.5 % → 100 %) come
from a different scenario than the dashboard's key results above (86.6 % → 76.2 % → 100 %).
The measured test on the observed 13–15 October 2026 event (30 AKOM gauges, an OpenStreetMap
network box that leaves out Silivri and most of Çatalca and Şile, low points simulated from the Copernicus DEM, class-default
hydraulic attributes, 6 news-reported flooded points) runs under a
[preregistration](docs/PREREGISTRATION.md), frozen on 2026-12-09 before scoring. It tests the
model's recall in the top 1 % of links against a random ranking (B0, primary) and against the
underpass-and-rain baseline B1 (secondary). **Neither hypothesis is supported** by the single
frozen run: the model finds 1 of 6 points in the top 1 % (B1: 2 of 6). Its one hit is a
candidate link within the 75 m snapping radius of İncirli, ranked 9th of 51,865 links (B1 needs
96); the link the sources name ranks 83rd, and on the preregistered nearest-link metric the
model's recall@20 is 0 %. <!-- SYNC: model numbers --> Improving the underpass ranking needs İSKİ's
underpass inventory (depths, pumps, drains), the first data request of the pilot. The result is published as produced, with its
interpretation, in [docs/VALIDATION.md](docs/VALIDATION.md#measured-istanbul-1315-october-2026);
`resiroute validate --dataset istanbul-oct2026` reproduces it. Errors found after the freeze in
the frozen material are listed in [docs/ERRATA.md](docs/ERRATA.md); none changes a frozen number.

## Design rules

These rules from section 12 of the proposal are enforced in code and covered by tests:

- **Recommends, never commands.** The engine cannot approve its own recommendations; every channel
  calls `require_approved` and refuses anything else.
- **Never "safe".** Under uncertainty a road counts as closed; missing or stale data becomes
  "likely closed".
- **Provenance everywhere.** Every value is labelled `measured`, `simulated`, `synthetic` or
  `estimate` in every output, including the printed book and the CAP message (`status: Exercise`).
- **Exercise material, no agency's name.** Public texts are marked as exercise material from a
  demonstrator: the public SMS starts with `TATBIKAT - ResiRoute:`, the CAP sender is
  `resiroute-demo@example.org` and its `senderName` is a generic directorate marked "exercise,
  example". The real alert authority decides whether and how anything is ever sent.
- **Tamper evidence.** Every proposal, approval and rejection is appended to a SHA-256 hash chain
  that is verified on each read, in Python and in the browser.
- **Credits never touch routing.** The wallet package does not import the engine; reports suppress
  groups smaller than ten cards.

## Data provenance and limitations

| Synthetic in the demonstration | From the proposal and its sources | Illustrative, to be calibrated |
|---|---|---|
| Road network and hydrological attributes, facilities, stations, team positions, field reports, wildfire hotspots, landslide cells, rainfall replay and forecast, flooded-point list, fare-card taps | Vehicle thresholds, status classes, equations, weights, coverage thresholds, validation design | IDF curve (MGM), fragility curves (bridge inventory), civil-congestion factor (traffic counts), emission factors |

The measured Istanbul data set is different: gauge totals are measured (AKOM), the six flooded
points are news-reported (checked against archives by an AI assistant; team review outstanding),
the road geometry is OpenStreetMap, low points are simulated from the DEM, hydraulic attributes
are class-default assumptions and teams are synthetic.

Known limits: the ambulance threshold rests on one manufacturer's manual; free satellites cannot
see water inside an underpass; infrared rainfall can underestimate convective bursts, so it
selects a scenario rather than supplying millimetres. Full list:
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
tests/               about 400 tests mirroring the package (incl. Node parity test of the browser backend)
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
pytest                  # about 400 tests (404 collected; Node tests skip without Node.js)
ruff check src tests scripts   # ruff pinned to 0.17.6 in the dev extra
pre-commit install      # optional: lint on every commit
```

Branching model (Git Flow), Conventional Commits and quality gates:
[CONTRIBUTING.md](CONTRIBUTING.md). Release history: [CHANGELOG.md](CHANGELOG.md).
Security: [SECURITY.md](SECURITY.md). Citation: [CITATION.cff](CITATION.cff).

## Türkçe özet

**ResiRoute**, afet anında ulaşım ağının **araç sınıfına göre** kapandığı fikrine dayanır.
Panelvan ambulansın su geçiş sınırı 0,20 m, büyük SUV'unki 0,50 m'dir; aynı yol sivile açıkken
ambulansa kapalı olabilir. İncelediğimiz navigasyon ve afet araçlarının belgelerinde bu ayrım
yer almıyor. 14 Ekim 2026 gecesi İstanbul'da alt geçitler doldu, Şile yolunda araçlar sürüklendi
ve ikisi de yaya olan iki kişi hayatını kaybetti.

Sistem her tehlikeyi en hızlı gören açık veri kaynağından almak üzere tasarlanmıştır (EUMETSAT H
SAF, MTG, ECMWF, FIRMS, LHASA, AFAD, saha raporları; canlı bağlantılar pilotun 3. aşamasında). Her
yol parçası ve her araç sınıfı için geçilebilirliği Monte Carlo ile olasılık olarak hesaplar,
diyaliz merkezi, bakım evi, doğumevi ve okullara erişim kaybını ölçer, ekip kaydırma, yol kapatma
ve acil koridor önerileri üretir.

**Demo sonuçları (sentetik veri; ilçe adları sentetik ızgaradaki etiketlerdir):** 2x4 ambulans için 15 kapalı + 4 muhtemelen kapalı bağlantı,
büyük SUV için 3 + 2; 14 bağlantı SUV'a açık, ambulansa kapalı veya muhtemelen kapalı. Ambulans
kapsaması %86,6'dan %76,2'ye düşüyor, önerilen üç ambulans kaydırmasıyla %100'e çıkıyor (50
yıllık, saha raporlu sentetik senaryo). <!-- SYNC: model numbers --> Tüm zincir bir dizüstü bilgisayarda yaklaşık bir saniye veya daha kısa
sürede çalışıyor.

**Ölçülmüş doğrulama (İstanbul, 13–15 Ekim 2026):** puanlamadan önce dondurulan protokolle
yapılan tek çalıştırmada iki hipotez de desteklenmedi: bağlantıların ilk %1'inde model 6 su basan
noktadan 1'ini, "yağış alan alt geçitler" kuralı (B1) 2'sini buldu. Modelin bulduğu nokta,
İncirli'de 75 m yakalama yarıçapındaki bir aday bağlantıyla 51.865 bağlantı içinde 9. sıradadır;
kaynakların gösterdiği bağlantı 83. sıradadır, en yakın bağlantı ölçütünde ilk 20'deki isabet
oranı %0'dır. Ağ, Silivri ile Çatalca ve Şile'nin büyük kısmını dışarıda bırakan bir kutudur.
<!-- SYNC: model numbers --> Sonuç olduğu gibi yayımlandı; alt geçit sıralamasının iyileşmesi
İSKİ'nin alt geçit envanterine bağlıdır. Dondurmadan sonra bulunan hatalar
[docs/ERRATA.md](docs/ERRATA.md) dosyasındadır.

**Tasarım kuralları:** sistem öneri verir, karar vermez; her karar adı belirtilen bir operatörün
onayıyla yürürlüğe girer ve SHA-256 hash zincirli denetim kaydına yazılır. Belirsizlikte yol kapalı
sayılır, hiçbir yol "güvenli" ilan edilmez. Onaylanan kararlar uyarı makamı için CAP 1.2 taslağı,
Waze CIFS, GeoJSON, 160 karakterlik SMS ve elektrik/internet kesintisinde kullanılacak basılı
karar kitabı olarak dağıtılır. Yeşil + Dayanıklılık Kredisi cüzdanı (GPS kullanmadan talep
tarafı) yalnızca sentetik veride çalışan bir gelecek çalışmadır ve pilotun kapsamı dışındadır.
<!-- SYNC: public text -->

**Denemek için:** [canlı demo](https://eceiremsas.github.io/WFEO-ResiRoute/) (kurulum gerekmez) ya
da `pip install -e ".[dev]"` ardından `resiroute serve` ve `http://127.0.0.1:8000`.
Hakemler için altı dakikalık tur: [docs/JURY_GUIDE.md](docs/JURY_GUIDE.md).

Demo ağı ve demo olay verileri **sentetiktir** ve her ekranda ve çıktıda öyle etiketlenir. Ölçülmüş
İstanbul doğrulaması ise ölçülmüş AKOM istasyon toplamlarını, haberlerden derlenen altı su basan
noktayı ve OpenStreetMap yol ağını kullanır; ekipler orada da sentetiktir. Yöntem, eşikler ve
doğrulama tasarımı teknik belgeyle uyumludur.

## Licence

MIT, see [LICENSE](LICENSE). OpenStreetMap data © OpenStreetMap contributors (ODbL). Elevation:
Copernicus GLO-30 DEM, © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided
under COPERNICUS by the European Union and ESA. Basemap tiles (measured Istanbul view only):
Powered by Esri | Esri, HERE, Garmin, © OpenStreetMap contributors. The synthetic demonstration
map has no basemap.
