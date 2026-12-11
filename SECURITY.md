# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 1.3.x | Yes |
| 1.2.x | Yes |
| 1.1.x | Yes |
| 1.0.x | Security fixes only |
| < 1.0 | No |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private vulnerability reporting
(*Security → Report a vulnerability*). You will receive an acknowledgement within five working
days and a fix or mitigation plan within thirty days.

## Security-relevant design properties

Reports are especially welcome if any of the following can be bypassed:

| Property | Where it is enforced |
|---|---|
| No recommendation is disseminated without a named human approval | `decision.workflow.require_approved`, called by every dissemination channel (CAP, Waze CIFS, SMS); the API answers HTTP 409 for CAP and Waze without an approved item and returns only approved SMS |
| The engine cannot approve its own recommendations | `DecisionRegister._decide` |
| A role that is not competent for an item cannot approve it | `decision.roles.check_role`, called by `ResiRouteService.decide` when a role is given (HTTP 403); the static dashboard applies the same rule |
| Approve and reject over HTTP need a bearer token when `RESIROUTE_API_TOKEN` is set (401 otherwise; constant-time comparison) | `api.app.create_app` (`require_token`) |
| A CLI approval applies only to the recommendations the operator listed | `resiroute export --run-fingerprint`: the 12-hex fingerprint of the listing must match the recomputed recommendations (`decision.workflow.run_fingerprint`), else exit 2 and nothing is approved |
| A public alert never announces a closure nobody approved | `ResiRouteService._approved_alert` rebuilds districts and closure count from approved closures; CAP answers 409 and SMS has no public text without one |
| The audit trail is tamper-evident | SHA-256 hash chain in `decision.audit`, verified on every `/api/audit` and `/api/health` call and when a persisted log (`--audit-path`) is loaded; a broken chain is refused, never extended. Entry details are limited to `str`, `list[str]` and integers within ±(2^53 − 1) so that the browser verifies the same bytes |
| Missing or stale data never yields "no known obstruction" | `core.status.classify_status` |
| Credits never influence emergency routing | `resiroute.wallet` does not import the engine (tested) |
| Wallet reports cannot identify individuals | pseudonymisation and k-anonymity (k = 10) in `wallet.credits` |
| The dashboard's map library is the reviewed file | MapLibre GL JS 4.7.1 and the Fira Sans fonts are bundled in `web/vendor/` with their licences and served by the application; nothing is loaded from a CDN |
| An approval of a stale proposal is refused | `DecisionRegister._decide`: a proposal can be approved only within `VALID_FOR` (3 h) of its creation; rejection stays possible |

## Deployment notes

Set `RESIROUTE_API_TOKEN` before starting `resiroute serve` anywhere but on your own machine.
Without it the server runs in demo mode: anyone who can reach it can approve or reject, and the
operator name is self-asserted (the server prints a warning at start). The token protects only
the two decision endpoints; it is a shared secret, not user authentication, so the server is still
meant to run inside an institution's network behind its existing identity provider. Do not expose
`resiroute serve` directly to the internet. The browser dashboard does not send the token.

The audit log is kept in memory unless `--audit-path FILE` is given; persist it for anything
beyond a demonstration. A hash chain shows tampering but does not stop someone who can rewrite the
whole file; anchor the head hash outside the system (for example in the shift log, or by
registered e-mail to a second institution).
Personal data: in a deployment the institution that runs ResiRoute is the data controller under
KVKK (Law 6698); a company that operates it is a processor under a written processing agreement,
and each institution that supplies crew or approver data stays the controller of that data
(docs/submission/FEASIBILITY.md §6). Field reports should carry structured fields only, so that no
health data (a special category under KVKK Art. 6) enter the system.
The static dashboard (GitHub Pages) contains synthetic demonstration data and, when the measured
tab is built, the Istanbul validation derived from public sources; it holds no personal data.

## Known limits and roadmap

These limits apply to version 1.3.x. They are why ResiRoute is not yet fit for live use; the
pilot plan in [docs/submission/FEASIBILITY.md](docs/submission/FEASIBILITY.md) (§2.2 phase 3, §6)
schedules each fix before the shadow pilot starts.

| Limit today | Consequence | Planned fix |
|---|---|---|
| One shared bearer token for the decision endpoints; the operator name is typed in | The "named official" in the audit chain is self-asserted, not authenticated | Per-user accounts through the institution's identity provider (single sign-on with İBB's directory, or e-Devlet for approvers outside İBB), one role per approving body, multi-factor login for approvers |
| Roles are self-asserted | The competent role of each item is enforced (`decision/roles.py`: a non-competent role is blocked in the browser and refused by the API with HTTP 403, and the role is written to the audit chain), and an approval without a role is refused (HTTP 403 in the API, `--role` required in the CLI), but the operator chooses the role; anyone with the token can therefore claim the competent role | Per-user sign-on (SSO) with the role taken from the account and required on every approval |
| Operator names stored in the hash chain | A name cannot be erased without breaking the chain (KVKK Art. 7) | Pseudonymous approver IDs in the chain; the ID-to-person map kept outside it and destroyed on a retention schedule. The CAP note names the approving role and the decision ID ("Approved by <role> (exercise role; decision R…)"); CIFS and the public SMS carry no approver; no public output names a person |
| Without `RESIROUTE_API_TOKEN` the server runs in demo mode, and the container listens on all interfaces | Anyone who can reach it can approve | Production images refuse to start without authentication configured |
| The background basemap tiles (OpenStreetMap) come from the internet; MapLibre and the fonts are bundled | Without internet the roads, statuses and facilities still show but the background map does not; operators' IP addresses reach the OSM tile servers, whose usage policy allows light use only | Serve a self-hosted OSM vector-tile extract (ODbL) |
| Logs stay on the server | No central monitoring | Forward server logs to the host institution's security monitoring |
| No external security test yet | Unknown weaknesses | External penetration test before the shadow pilot's security criterion (P4) and before any go-live |
