# HTTP API

`resiroute serve` starts the API and the dashboard on `http://127.0.0.1:8000`. Interactive
OpenAPI documentation is served at `/docs`, the schema at `/openapi.json`.

All responses are JSON unless noted. Every run carries a provenance label.

## Situation and scenarios

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Service status, version and audit-chain integrity |
| GET | `/api/meta` | Network summary and bounds, vehicle classes and thresholds, hazard plug-ins |
| GET | `/api/scenarios?pattern=&drainage=` | Scenario library (return period × duration × pattern × drainage × soil) |
| GET | `/api/live-selection?uncertain=true` | Operating mode and the scenario selected from the observed rainfall |

## Runs

| Method | Path | Description |
|---|---|---|
| POST | `/api/runs` | Run a scenario. Body: `{"scenario_id": "...", "hazards": ["flood", "field_reports"], "max_moves": 3}`. Returns `run_id` and the decision brief |
| GET | `/api/runs` | Run ids computed in this session |
| GET | `/api/runs/{run_id}/brief` | Decision brief: coverage, equity, relocation, cut-off facilities, differential links |
| GET | `/api/runs/{run_id}/links?vehicle=ambulance_2x4` | GeoJSON: status, P(block), depth P50/P90, velocity and drivers per link for one vehicle class |
| GET | `/api/runs/{run_id}/facilities?service=ambulance` | GeoJSON: critical facilities with travel time and coverage |
| GET | `/api/runs/{run_id}/teams?after=true` | GeoJSON: stations and team positions before / after relocation |
| GET | `/api/runs/{run_id}/route?origin=n0000&destination=n0909&vehicle=ambulance_2x4` | Fastest route on that vehicle class's graph |

## Decisions

| Method | Path | Description |
|---|---|---|
| GET | `/api/recommendations?run_id=` | Recommendations with status (`proposed`, `approved`, `rejected`) |
| POST | `/api/recommendations/{id}/approve` | Body `{"operator": "Name, unit", "note": "..."}`. Requires a named operator; 409 if already decided |
| POST | `/api/recommendations/{id}/reject` | Same body |
| GET | `/api/audit` | Hash-chained audit trail and `intact` flag |

## Approved outputs

Only approved recommendations are ever published. CAP and Waze return **HTTP 409** while
nothing that they would carry has been approved; SMS returns only the approved items (an empty
set of messages if there are none). The decision book is a planning product, not a decision, and
has no approval guard: every page states that its content takes effect only after human approval.

| Method | Path | Format |
|---|---|---|
| GET | `/api/runs/{run_id}/outputs/cap.xml` | OASIS CAP 1.2, `info` blocks in tr, en, ar, fa; 409 without an approved alert |
| GET | `/api/runs/{run_id}/outputs/waze.json` | Waze CIFS (JSON); 409 without an approved closure |
| GET | `/api/runs/{run_id}/outputs/waze.xml` | Waze CIFS (XML); 409 without an approved closure |
| GET | `/api/runs/{run_id}/outputs/sms` | GSM-7 messages of at most 160 characters, approved items only |
| GET | `/api/runs/{run_id}/outputs/decision-book.pdf` | Printed decision book page for the run (no approval guard, see above) |

## Validation and wallet

| Method | Path | Description |
|---|---|---|
| GET | `/api/validation` | Tests A–E as JSON |
| GET | `/api/validation.md` | Same report as Markdown |
| GET | `/api/wallet/demo?n=5` | Green + Resilience credit summary on synthetic card taps |

## Example

```bash
curl -s -X POST http://127.0.0.1:8000/api/runs \
     -H "Content-Type: application/json" \
     -d '{"hazards": ["flood", "field_reports"]}' | jq '.brief.coverage'

curl -s -X POST http://127.0.0.1:8000/api/recommendations/R0005/approve \
     -H "Content-Type: application/json" \
     -d '{"operator": "Duty officer, AFAD Istanbul"}'
```
