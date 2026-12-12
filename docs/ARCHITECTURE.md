# Architecture

## 1. Layers

ResiRoute consists of four layers (proposal, section 2):

1. **Hazard plug-ins** (`resiroute.hazards`) — each plug-in reads the open source that observes
   its hazard fastest and returns, per road link, either a water-depth sample or a direct
   blockage probability.
2. **Shared engine** (`resiroute.engine`, `resiroute.access`) — combines plug-in outputs into a
   passability state per link and vehicle class, builds one routing graph per vehicle class and
   measures access to critical facilities.
3. **Decision and distribution** (`resiroute.decision`, `resiroute.dissemination`) — turns
   findings into recommendations, enforces human approval with an audit trail and publishes
   approved decisions in standard formats.
4. **Demand management** (`resiroute.wallet`) — Green and Resilience credits in one transit
   wallet.

Shared by all layers: `resiroute.core` (vehicle classes, link status rules), `resiroute.network`
(road network model, demo lattice, data set loader), `resiroute.flood` (scenario library, SCS-CN
runoff, Monte Carlo sample used by the flood plug-in) and `resiroute.validation` (synthetic and
measured tests).

## 2. Data flow

```
HazardPlugin.assess(network, now) ──► HazardAssessment
        (flood: FloodSimulation; others: block_probability)
                     │
                     ▼
assess_passability(network, assessments, now) ──► PassabilityResult
        states[vehicle][link] = LinkState(p_block, status, depth, drivers, data_current)
                     │
         ┌───────────┼───────────────────────────────────┐
         ▼           ▼                                   ▼
 vehicle_graph   service_coverage / plan_relocation   emergency_corridors,
 (per class,     (GraphCache, multi-source Dijkstra)   safety & priority closures,
  directed)      expected_coverage (Monte Carlo draws) reopening candidates
                 plan_counterfactuals (validation B)
                     │
                     ▼
run_scenario(...) ──► ScenarioRun.brief()  (JSON decision brief)
                     │
                     ▼
register_recommendations(run, DecisionRegister) ──► proposed recommendations
                     │   approve(rec_id, operator) / reject(...)  → AuditLog (SHA-256 chain)
                     ▼
dissemination of decisions: build_cap_alert, build_cifs_json/xml, public_alert_sms,
               team_move_sms, closure_sms     (each calls require_approved)
situation and planning products: links_layer, facilities_layer, build_decision_book
               (no approval guard: they show the computed state or pre-event proposals,
                and every decision book page states that its content takes effect only
                after human approval)
```

## 3. Key design decisions

| Decision | Rationale |
|---|---|
| GIS-library-free core (`RoadNetwork`, NumPy, NetworkX) | Runs on any laptop, in CI and offline; OSM import is an optional adapter. |
| Plug-in interface with two output kinds (depth sample, blockage probability) | New hazards are added without touching the engine (proposal, section 2). |
| Independent-mechanism combination `1 - Π(1 - p_i)` | Transparent and conservative; documented in the methodology. |
| Status classification in one function (`classify_status`) | A single place guarantees that missing/stale data never yields "no known obstruction". |
| One routing graph per vehicle class | Mirrors proposal section 5; the same weights could be exported to OSRM/pgRouting (exporter not yet implemented). Graphs are directed when the network carries OSM `oneway` (the frozen Istanbul shards do not). Emergency classes use a risk rule (no link with P ≥ 0.3, expected stall delay below it) instead of the status classes alone. |
| One vectorised vehicle envelope (`flood.montecarlo.exceeds_envelope`) | `P_exceed` and the per-draw expected coverage use the same rule, so the two cannot drift apart. |
| Class-default correction at model input (`flood.defaults`) | The frozen Istanbul shards keep their bytes and fingerprint; links carrying the flat sag and street defaults are corrected each time the model runs. |
| `GraphCache` of single-source Dijkstra trees | Greedy MCLP and closure ranking evaluate thousands of configurations in milliseconds. |
| `require_approved` guard in every channel that publishes a decision (CAP, Waze CIFS, SMS) | Makes "recommends, never commands" a property of the code, not of the UI. GeoJSON status layers and the printed decision book are situation and planning products, not decisions, and are not guarded. Draft helpers without the guard (`build_cap_template`, `cifs_incident_draft`, `team_move_text`, `public_alert_text`) exist only for the static dashboard, which applies the approval in the browser. |
| Hash-chained JSON Lines audit log | Tamper evidence without external infrastructure. In memory by default; `--audit-path FILE` (serve, export) persists it, verifies it on load, refuses a broken chain and continues the recommendation ids. Entry details are restricted to `str`, `list[str]` and integers within ±(2^53 − 1), the values that Python and the browser serialise identically. |
| Wallet package does not import the engine (tested) | Enforces the ethics rule that credits never influence safe routing. |
| Decision book rendered with ReportLab and a Unicode TTF | Works offline; Turkish characters print correctly; falls back to transliteration. |

## 4. Scaling to city scale

| Component | Demo | City deployment |
|---|---|---|
| Network | 168-node synthetic lattice | OSM via `load_osm_network`, stored in PostGIS |
| Routing | NetworkX Dijkstra | OSRM or pgRouting profiles per vehicle class, weights from `vehicle_graph` |
| Monte Carlo | 400 samples, 5-minute storage routing, vectorised NumPy in link chunks (16–19 s per scenario on the 51,865-link Istanbul network on a laptop) | Same code; per-district batching; pre-computed per scenario before the event |
| Raster hydrology | Inventoried attributes | rasterio + richdem/whitebox (sink filling, flow direction) to derive catchments |
| Map | MapLibre with GeoJSON | MapLibre / deck.gl with vector tiles |

The scenario library is computed before the event; during the event only scenario selection and
relocation run (sub-second on the demo network).

## 5. Interfaces

* **CLI** — `resiroute demo | serve | validate | decision-book | export | static-demo`.
* **REST API** — FastAPI; OpenAPI documentation at `/docs`. Approve and reject need a bearer
  token when `RESIROUTE_API_TOKEN` is set (demo mode otherwise). Only approved items are published:
  CAP and Waze return HTTP 409 while nothing they would carry is approved, SMS returns only the
  approved items, and the decision book is an unguarded planning product ([API.md](API.md)).
* **Dashboard** — static page at `/`, no build step. MapLibre GL JS and the Fira Sans fonts are
  bundled in `web/vendor` with their licences, so the dashboard works offline; only the optional
  basemap tiles of the Istanbul view need a connection and fall back to a label without one.
  Operator-facing text uses names, not engine ids: queue titles,
  corridor lists and the team SMS name vehicle classes, districts, roads and the nearest named
  facility or station of a moved team. The *Decision* tab lists the closed and likely-closed links
  of the vehicle class on the map as buttons, so the depth ladder can be opened without a mouse.
  The ladder draws each vehicle's threshold at its depth and labels P90 in a gutter right of the
  gauge; its text alternative gives every vehicle's verdict.
* **Approval flow** — the queue is grouped by output type, ambulance moves first, and each group
  names the authority that decides it (`decision/roles.py`, seven roles): Valilik / AFAD issue
  the public alert; Emniyet or İBB Ulaşım close roads, open corridors and reopen city roads, KGM
  on motorways and trunk roads (none in the demo); İl Sağlık SKKM (112) moves ambulances; İBB
  İtfaiye moves fire crews; AKOM coordinates and approves nothing. The operator enters a name and
  chooses a role. A role that is not competent for an item is blocked in the browser and refused
  by the API with HTTP 403 (`RoleError`); the role is written to the audit chain. The role is
  self-asserted (no sign-on) but required: an approval without a role is refused with HTTP 403
  in the API, the CLI (`export --role`) and the browser (SECURITY.md). A group can be approved at once behind a confirmation dialog, each
  item logged separately. A public alert is approved only from a dialog that previews the SMS, the
  CAP message and the Waze feed with the area, the named roads and a recipient estimate (synthetic
  population cells), after the operator types `ONAY` (Turkish) or `CONFIRM` (English). A proposal
  can be approved for 3 hours after it is made (`decision.workflow.VALID_FOR`, an assumption tied
  to the 180-minute design storm); after that the server refuses it and the scenario must be
  rerun. Known open item: server mode has no SMS preview in this dialog. The CAP sender name is
  "ResiRoute exercise message (not an official agency)", not an agency's name.
* **Public SMS format** — `dissemination.sms.PUBLIC_SMS_TEMPLATE`, one 160-character GSM-7
  message: `TATBIKAT-ResiRoute {{time}}, {{hours}} sa gecerli. Sel: {{districts}}. Kapali:
  {{roads}}. Suya aracla/yaya girmeyin, gereksiz yola cikmayin. Acil 112`. The time is Turkish
  local time (TRT, UTC+03:00), the default validity 6 hours, and districts and roads come from the
  approved safety closures only; roads that do not fit give way first (`+n`), then districts
  (`+n ilce`). Team SMS carry the decision ID, the approval time and "3 sa gecerli" (valid for
  3 hours). The safety
  advice follows the US National Weather Service "Turn Around Don't Drown"; there is no metro
  advice, because the tool does not know which lines run in a district at a given hour.
* **CAP lifecycle** — `dissemination.cap.build_cap_alert` writes an Alert, an Update, an all clear
  (Update with `responseType` AllClear) or a Cancel; the last three carry `references` to the
  earlier message, and `sent` is the approval time. The alert area of each district is the convex
  hull of its road nodes, not the official boundary (a limitation: a deployment should load the
  district boundary polygons).
* **Serverless dashboard** — the same page opened from disk or from GitHub Pages. `static-api.js`
  detects that no API answers and serves the same endpoints from `demo/snapshot.js`, written by
  `resiroute static-demo` with the real service (live selection under all eight hazard
  combinations plus four further scenarios). Known static hosts (`github.io`, `gitlab.io`,
  `netlify.app`, `pages.dev`), `file://` and pages already holding the snapshot skip the
  `/api/health` probe. Approval, rejection and the audit chain run in the browser and live only
  until the page is reloaded; the chain uses the Python serialisation, and a Node test checks that a chain written in
  Python verifies in JavaScript and stays intact after a browser approval. Outputs (CAP, Waze,
  SMS) contain only what was approved. When the snapshot carries `outputs.cap_template`, the CAP
  message is filled in the browser (`{{operator}}`, `{{n}}`, `{{districts}}`) from the approved
  closures the operator ticks, and only after the issuing operator is named; its note reads
  "Approved by <role> (exercise role; decision R…)", and the operator's name stays in the
  internal audit chain; the issue is appended
  to the audit chain. The public SMS is filled the same way from `outputs.sms_public_template`
  (`{{time}}`, `{{hours}}`, `{{districts}}`, `{{roads}}`) with the districts and named roads of
  the approved safety closures only; trailing names give way to `+n` or `+n ilce` so
  that the text stays within 160 GSM-7 characters, the rule of `dissemination.sms.fill_public_sms`. With the alert approved but no
  safety closure approved, no public SMS is produced.
* **Export** — two steps. `resiroute export --approve-as NAME` lists the proposals and prints
  `Run fingerprint: <12 hex>` (a SHA-256 prefix of the recommendations' ids, kinds and payloads,
  `decision.workflow.run_fingerprint`); it approves nothing and writes nothing to the audit file.
  `resiroute export --approve-as NAME --role ROLE ... --run-fingerprint HEX --approve R0001 R0004 ...`
  then approves exactly the listed recommendations (one audit entry each), each under the first
  given role competent for it (for the demo run, `--role skkm emniyet`); without one it refuses. Ids are positional, so a
  missing fingerprint, or one that no longer matches the recomputed recommendations (other inputs,
  `--samples` or `--scenario`), is refused with exit status 2 and nothing is approved or
  published.
* **Interface language** — `web/i18n.js` holds `{tr: {...}, en: {...}}` with identical keys (a
  Python test checks parity and that every key used by the page exists). `#lang=en` or `#lang=tr`
  selects the language; otherwise the browser language decides (Turkish for `tr-*`, else English).
  The TR/EN toggle in the top bar updates the hash.
* **Measured case tab** — "Measured: Istanbul, 13–15 Oct 2026" reads the optional
  `web/demo/istanbul.js` (`window.RESIROUTE_ISTANBUL`, at most 2.4 MB) written by
  `python -m resiroute.static_istanbul`. It draws the top-ranked links (plus every underpass and
  the links near flooded points), the flooded points with hit, miss and miss reason, the rain
  gauges, recall against baselines B0/B1 with the bootstrap interval, tests B–E, the data label
  of every layer and the preregistration SHA-256. `MeasuredValidationReport.to_dict()` keeps only
  the top k links, so the generator recomputes link probabilities with
  `static_istanbul.link_probabilities` (same ranking rule, public functions only). At start the
  dashboard only sends a HEAD request for the file and loads it when the tab is first opened
  (also through a `#tab=istanbul` link; on `file://` it loads the script at once). Without the
  file the tab stays hidden.

### Release step for the measured case

Generated files (`web/demo/snapshot.js`, `karar-kitabi.pdf`, `istanbul.js`) are committed on
`main`: `resiroute static-demo` regenerates the first two with every engine change, and the Pages
build recomputes them anyway. `istanbul.js` is the frozen run and was produced once, at the
freeze (v1.2.0), with the `istanbul-oct2026` data set and its frozen preregistration:

```bash
python -m resiroute.validation.measured --out docs/validation   # measured report (reused below)
python scripts/fill_results.py                                   # fill {{RESULT:...}} from the report
python scripts/fill_results.py --check                           # must exit 0: no placeholder left
python -m resiroute.static_istanbul \
    --report docs/validation/istanbul-oct2026.json \
    --out src/resiroute/web/demo                                 # writes istanbul.js (<= 2.4 MB)
git add src/resiroute/web/demo/istanbul.js
```

Later code cannot rerun it (the preregistration pins `code_sha256`). Only the test B place names
were added afterwards, without rerunning: `python -m resiroute.static_istanbul --names-only`.

Do not tag a release while `fill_results.py --check` exits 1: the documents would ship
unresolved `{{RESULT:...}}` placeholders. Without `--report` the generator reruns the measured validation itself; `--network PATH` uses a
network file instead of `load_dataset("istanbul-oct2026")` and checks its SHA-256 against the
preregistration. The Pages workflow copies the file when it exists:

```bash
if [ -f src/resiroute/web/demo/istanbul.js ]; then
  cp src/resiroute/web/demo/istanbul.js _site/demo/
fi
```
