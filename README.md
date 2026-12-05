# ResiRoute

**Satellite- and open-data-based decision support for multi-vehicle transport access during disasters.**
WFEO Hackathon 2027 — Challenge 4.

[![CI](https://img.shields.io/badge/CI-GitHub_Actions-informational)](.github/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

> During a disaster the road network does not close for everyone at once — it closes **by vehicle
> class**. A 2x4 panel-van ambulance may wade 0.20 m of water (Ford Transit manual); a large SUV is
> designed for 0.50 m (ARR Project 10). The same road can be open to civilians and closed to the
> ambulance. Current navigation and disaster systems do not make this distinction. ResiRoute does.

ResiRoute takes each hazard from the open data source that sees it fastest, computes the
probability that every road link is passable **for every vehicle class**, derives the loss of
access to critical facilities, and proposes team relocations, road closures and emergency
corridors. Approved decisions are distributed in standard formats to institutions (decision book,
GeoJSON), crews (vehicle-specific routes), drivers (Waze CIFS) and citizens (multilingual OASIS
CAP 1.2). A single transit wallet manages the demand side. The system is software only, needs no
sensors, and keeps working on a pre-computed printed decision book when power or internet fail.

The full technical proposal (Turkish) is in [`docs/proposal/`](docs/proposal/).

---

## Contents

1. [Demonstration result](#1-demonstration-result)
2. [Quick start](#2-quick-start)
3. [Architecture](#3-architecture)
4. [What is implemented](#4-what-is-implemented)
5. [Validation](#5-validation)
6. [Data provenance and limitations](#6-data-provenance-and-limitations)
7. [Repository layout](#7-repository-layout)
8. [Development](#8-development)
9. [Türkçe özet](#9-türkçe-özet)

---

## 1. Demonstration result

Replay of the 14 October 2026 Istanbul event on the synthetic Asian-side demonstration network
(`resiroute demo`). The observed rainfall field is matched to the nearest library scenario
(25-year, 180 min, northern convective cell) and, because infrared rainfall may underestimate
convective bursts, the system steps up one level to the 50-year scenario.

| Vehicle class | Closed | Likely closed |
|---|---:|---:|
| Passenger car | 3 | 5 |
| Large SUV | 3 | 2 |
| **Ambulance (2x4 panel van)** | **15** | **4** |
| Ambulance (4x4) | 3 | 1 |
| Fire / high-water vehicle | 3 | 1 |

**14 links are open for a large SUV but closed or likely closed for a 2x4 ambulance.**

| Service | Before event | During event | After proposed relocation |
|---|---:|---:|---:|
| Ambulance (8 min) | 86.6 % | 76.2 % | 100.0 % |
| Fire (10 min) | 82.5 % | 82.5 % | 88.8 % |

Access loss is concentrated in Beykoz (Gini 0.75 across districts). Three ambulance moves are
proposed; none takes effect until a named operator approves it. Full chain runtime: ~0.4 s.

> All figures above come from **synthetic** inputs (network, team positions, rainfall replay) and
> demonstrate the method, not a forecast for Istanbul. See [section 6](#6-data-provenance-and-limitations).

## 2. Quick start

Requirements: Python 3.11 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"

resiroute demo                         # run the replay and print the decision summary
resiroute serve                        # dashboard + API on http://127.0.0.1:8000
resiroute validate                     # validation tests A-E -> outputs/validation.md
resiroute decision-book                # printed decision book, 18 scenarios -> outputs/karar-kitabi.pdf
resiroute export --approve-as "Name"   # CAP / Waze / GeoJSON / SMS after explicit approval
```

Or with Docker:

```bash
docker build -t resiroute .
docker run -p 8000:8000 resiroute
```

The interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### Dashboard

The operator dashboard (Turkish) shows link status per vehicle class on the map. Selecting a link
opens the **depth ladder**: the simulated median and 90th-percentile water depth against the
threshold of every vehicle class. The right-hand panel holds coverage figures, team moves,
facilities that lose access, the approval queue, approved-only outputs, the audit trail, the
validation report and the wallet summary.

## 3. Architecture

```
 ┌──────────────────────┐   ┌─────────────────────────────┐   ┌──────────────────────────┐
 │ 1. Hazard plug-ins   │   │ 2. Shared engine            │   │ 3. Distribution          │
 │ flood  (H SAF, MTG-LI│──▶│ passability per vehicle     │──▶│ institution: decision    │
 │         ECMWF)       │   │ class (Monte Carlo)         │   │   book PDF, GeoJSON      │
 │ wildfire (FRP, FIRMS)│   │ vehicle-class Dijkstra      │   │ crews: routes, SMS       │
 │ landslide (LHASA)    │   │ weighted coverage, Gini     │   │ drivers: Waze CIFS       │
 │ earthquake (AFAD)    │   │ constrained MCLP relocation │   │ citizens: CAP 1.2        │
 │ field reports        │   │ corridors and closures      │   │   (TR, EN, AR, FA)       │
 │ post-event (GFM)     │   │ → recommendation            │   │ outage: SMS, print       │
 └──────────────────────┘   │   (human decides, audited)  │   └────────────┬─────────────┘
                            └─────────────────────────────┘                │
                                          ┌───────────────────────────────▼─────────────┐
                                          │ 4. Single wallet: Green + Resilience credit │
                                          │ daily green travel; during alerts: postpone,│
                                          │ shift to safe rail, keep corridors clear    │
                                          └─────────────────────────────────────────────┘
```

Plug-ins attach to the engine through one interface (`HazardPlugin.assess`), so adding a hazard
type never changes the engine. Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
Equations and parameters: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## 4. What is implemented

| Proposal section | Module | Status |
|---|---|---|
| 3 Hazard plug-ins (flood, wildfire, landslide, earthquake, field reports, post-event) | `resiroute.hazards` | Implemented; FIRMS CSV and AFAD JSON parsers |
| 4.1 Scenario library (return period × duration × pattern × drainage × soil) | `resiroute.flood.scenarios` | 216 scenarios on the demo |
| 4.2 SCS-CN runoff, drainage, underpass ponding, DEM correction | `resiroute.flood.hydrology` | Implemented |
| 4.3 Monte Carlo exceedance and status classes | `resiroute.flood.montecarlo`, `resiroute.core.status` | Implemented |
| 4.4 Operating modes and live scenario selection | `resiroute.flood.selection` | Implemented |
| 5 Vehicle-class thresholds, Pregnolato speed function, per-class graphs | `resiroute.core`, `resiroute.engine` | Implemented |
| 6.1 Weighted coverage, Gini | `resiroute.access` | Implemented |
| 6.2 Constrained greedy MCLP, sensitivity analysis | `resiroute.access.relocation` | Implemented |
| 6.3 Corridors, closures, human approval, audit log | `resiroute.decision` | Implemented; SHA-256 hash chain |
| 7 CAP 1.2, Waze CIFS, GeoJSON, SMS, printed decision book | `resiroute.dissemination` | Implemented |
| 8 Green + Resilience wallet | `resiroute.wallet` | Implemented with caps, k-anonymity |
| 10 Validation tests A-E | `resiroute.validation` | Implemented |
| Real OSM network import | `resiroute.network.osm` | Implemented (optional `osmnx`) |

## 5. Validation

`resiroute validate` runs the validation design of the proposal (section 10):

| Test | Metric | Demo result |
|---|---|---|
| A. Model | recall@20 of 16 flooded points | 50 % (8/16); every miss explained |
| B. Decision | access protected by relocation chosen from the 13 Oct forecast only | +21.5 points |
| C. DEM correction | recall with vs without OSM tunnel/bridge correction | 50 % vs 44 % |
| D. Sensitivity | share of identical recommendations (weights ±50 %, thresholds ±20 %) | 88 %; first move stable in 100 % |
| E. Transfer | wildfire through the same engine | 1 closed + 13 likely closed links, 0.02 s |

The misses are reported, not hidden: three are ordinary streets where ponding came from drain
blockage that the model does not represent, and five low points received a simulated depth below
the ranking cut-off. See [`docs/VALIDATION.md`](docs/VALIDATION.md).

## 6. Data provenance and limitations

Every output carries a provenance label: `measured`, `simulated`, `synthetic` or `estimate`.

* **Synthetic in this repository:** the demonstration road network, hydrological attributes,
  facilities, stations, team positions, field reports, wildfire hotspots, landslide cells, the
  short-duration rainfall replay of 14 October 2026, the flooded-point list and fare-card taps.
* **From the proposal and its sources:** vehicle thresholds, status classes, equations, weights,
  coverage thresholds and validation design.
* **Illustrative coefficients to be calibrated:** IDF curve (MGM), earthquake fragility (national
  bridge inventory), civil-congestion factor (traffic counts), emission factors (official national
  factors).

Design principles and known limits (proposal, section 12) are enforced in code: the system
recommends and never commands; it never calls a road "safe"; missing or stale data defaults to
"likely closed"; the ambulance threshold rests on a single manufacturer manual; free satellites
cannot see water in an individual underpass. Full list:
[`docs/DATA_AND_LIMITATIONS.md`](docs/DATA_AND_LIMITATIONS.md).

## 7. Repository layout

```
src/resiroute/
  core/            vehicle classes, status classes, depth-speed function
  flood/           rainfall, hydrology, scenario library, Monte Carlo, live selection
  hazards/         plug-in interface and six plug-ins, open-data parsers
  network/         network model, synthetic demo network, OSM import
  engine/          passability per vehicle class, vehicle-class routing
  access/          coverage, equity, relocation (MCLP), sensitivity
  decision/        recommendations, approval workflow, audit log
  dissemination/   CAP 1.2, Waze CIFS, GeoJSON, SMS, decision book PDF
  wallet/          Green + Resilience credits
  validation/      tests A-E
  pipeline.py      end-to-end orchestration
  service.py       application service used by API and CLI
  api/             FastAPI application
  web/             operator dashboard
  cli.py           command-line interface
tests/             pytest suite mirroring the package
docs/              proposal, architecture, methodology, validation, limitations
```

## 8. Development

```bash
pip install -e ".[dev]"
pytest              # 140 tests
ruff check src tests
```

Branching model, commit conventions and quality gates: [`CONTRIBUTING.md`](CONTRIBUTING.md).
Release history: [`CHANGELOG.md`](CHANGELOG.md).

## 9. Türkçe özet

ResiRoute, afet anında ulaşım ağının **araç sınıfına göre** kapandığı fikrine dayanır. Panelvan
ambulansın su geçiş sınırı 0,20 m, büyük SUV'un 0,50 m'dir; aynı yol sivile açıkken ambulansa
kapalı olabilir. Sistem her tehlikeyi en hızlı gören açık veri kaynağından alır, her yol parçası
ve her araç sınıfı için geçilebilirliği Monte Carlo ile olasılık olarak hesaplar, kritik
tesislere erişim kaybını ölçer ve ekip kaydırma, yol kapatma ve acil koridor önerileri üretir.
Hiçbir öneri otomatik uygulanmaz: her karar adı belirtilen bir operatörün onayıyla yürürlüğe
girer ve hash zincirli denetim kaydına yazılır. Onaylanan kararlar CAP 1.2 (TR/EN/AR/FA), Waze
CIFS, GeoJSON, 160 karakterlik SMS ve basılı karar kitabı olarak dağıtılır. Yeşil + Dayanıklılık
Kredisi cüzdanı GPS kullanmadan talep tarafını yönetir.

Bu depodaki demo ağı ve olay verileri **sentetiktir** ve her çıktıda öyle etiketlenir; yöntem,
eşikler ve doğrulama tasarımı teknik belgeyle birebir uyumludur. Çalıştırmak için:
`pip install -e ".[dev]"` ardından `resiroute serve` ve tarayıcıda `http://127.0.0.1:8000`.

## License

MIT — see [`LICENSE`](LICENSE). OpenStreetMap data © OpenStreetMap contributors (ODbL).
