# HTTP API

`resiroute serve` starts the API and the dashboard on `http://127.0.0.1:8000`. Interactive
OpenAPI documentation is served at `/docs`, the schema at `/openapi.json`.

All responses are JSON unless noted. Every run carries a provenance label.

## Authentication

Approve and reject change the decision register, so they are protected when the environment
variable `RESIROUTE_API_TOKEN` is set (or `create_app(api_token=...)`): those two requests must
send `Authorization: Bearer <token>` and get **HTTP 401** otherwise. No other endpoint needs
a token. Without the variable the API runs in **demo mode**: anyone who can
reach it can approve or reject, and the operator name is self-asserted; `resiroute serve` prints
which mode it is in. The browser dashboard sends no token, so with a token set its approve and
reject buttons are refused; decisions are then taken through a client that sends the header.

## Audit log

By default the audit log lives in memory and is lost when the server stops (`resiroute serve`
prints a reminder). `resiroute serve --audit-path FILE` persists it as hash-chained JSON Lines: an
existing file is verified when it is loaded and extended, recommendation ids continue after the
highest id in it, and a file whose chain is broken is refused (the command exits with status 2).

## Situation and scenarios

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Service status, version, audit-chain integrity (`audit_chain_intact`) and whether decisions need a token (`decisions_require_token`) |
| GET | `/api/meta` | Network summary and bounds, vehicle classes and thresholds, hazard plug-ins |
| GET | `/api/scenarios?pattern=&drainage=` | Scenario library (return period × duration × pattern × drainage × soil) |
| GET | `/api/live-selection?uncertain=true` | Operating mode and the scenario selected from the observed rainfall |

## Runs

| Method | Path | Description |
|---|---|---|
| POST | `/api/runs` | Run a scenario. Body: `{"scenario_id": "...", "hazards": ["flood", "field_reports"], "max_moves": 3}`. Returns `run_id` and the decision brief (see below) |
| GET | `/api/runs` | Run ids computed in this session |
| GET | `/api/runs/{run_id}/brief` | Decision brief: coverage, equity, relocation, cut-off facilities, differential links |
| GET | `/api/runs/{run_id}/links?vehicle=ambulance_2x4` | GeoJSON: status, P(block), depth P50/P90, velocity and drivers per link for one vehicle class |
| GET | `/api/runs/{run_id}/facilities?service=ambulance` | GeoJSON: critical facilities with travel time and coverage |
| GET | `/api/runs/{run_id}/teams?after=true` | GeoJSON: stations and team positions before / after relocation |
| GET | `/api/runs/{run_id}/route?origin=n0000&destination=n0909&vehicle=ambulance_2x4` | Fastest route on that vehicle class's graph |

A run id is the scenario id, then the hazards in alphabetical order joined by `+`, for example
`T050-D180-north_convective-working-wet+field_reports+flood`. Every option that changes the result
is part of the id: `~moves=N` is appended when `max_moves` is not 3 and `~sensitivity` when
`with_sensitivity` is true. Runs with the default options keep the plain form.

## Decisions

| Method | Path | Description |
|---|---|---|
| GET | `/api/recommendations?run_id=` | Recommendations with status (`proposed`, `approved`, `rejected`) and `approvers` (competent role keys). With a token configured, a read without it gets `decided_by` withheld |
| POST | `/api/recommendations/{id}/approve` | Body `{"operator": "Name, unit", "role": "valilik", "note": "..."}`. Requires a named operator (422 if blank or shorter than 2 characters) and a `role` from `/api/meta` `roles` that is competent for the item (**403** if it is missing, unknown or not competent, e.g. Emniyet approving a public alert); 401 without a valid token when one is configured; 404 for an unknown id; 409 if already decided or expired |
| POST | `/api/recommendations/{id}/reject` | Same body and rules, except that `role` is optional |
| GET | `/api/audit` | Hash-chained audit trail and `intact` flag (computed on the full chain). With a token configured, a read without it gets operator names (`actor`) withheld and `names_withheld: true` |

The body is validated before anything is decided: an `operator` shorter than 2 or longer than
80 characters, or a `note` longer than 1,000 characters, is answered with **HTTP 422**.

## Approved outputs

Only approved recommendations are ever published. CAP and Waze return **HTTP 409** while
nothing that they would carry has been approved; SMS returns only the approved items (an empty
set of messages if there are none). A public alert is published only together with its approved
safety closures: its district list and closure count are rebuilt from the closures that were
approved. If the alert is approved but none of its safety closures is, CAP also returns 409 and
the SMS response has no `public` key; it carries `public_blocked: true` and
`public_blocked_reason` (the reason as text) instead, so the missing text is explained. The decision book is a planning product, not a decision, and
has no approval guard: every page states that its content takes effect only after human approval.

| Method | Path | Format |
|---|---|---|
| GET | `/api/runs/{run_id}/outputs/cap.xml` | OASIS CAP 1.2, `info` blocks in tr, en, ar, fa, `status` Exercise; 409 without an approved alert or without an approved closure of that alert |
| GET | `/api/runs/{run_id}/outputs/waze.json` | Waze CIFS (JSON); 409 without an approved closure |
| GET | `/api/runs/{run_id}/outputs/waze.xml` | Waze CIFS (XML); 409 without an approved closure |
| GET | `/api/runs/{run_id}/outputs/sms` | GSM-7 messages of at most 160 characters, approved items only: `public` (only with an approved alert and at least one approved safety closure of it), `closures`, `teams`. With an approved alert but none of its safety closures approved: `public_blocked` (bool, `true`) and `public_blocked_reason` (string) instead of `public` |
| GET | `/api/runs/{run_id}/outputs/decision-book.pdf` | Printed decision book page for the run (no approval guard, see above). Built in a private temporary directory per request and sent as a download (`Content-Disposition: attachment; filename="karar-kitabi-<scenario>.pdf"`) |

Known limitation: a public alert reaches CAP and SMS only through approved road closures. An
event that only cuts off areas without any road to close produces no public text.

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

# with RESIROUTE_API_TOKEN set on the server; in demo mode the header is not needed
curl -s -X POST http://127.0.0.1:8000/api/recommendations/R0005/approve \
     -H "Authorization: Bearer $RESIROUTE_API_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"operator": "Duty officer (exercise)"}'
```
