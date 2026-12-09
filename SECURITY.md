# Security policy

## Supported versions

| Version | Supported |
|---|---|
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
| Approve and reject over HTTP need a bearer token when `RESIROUTE_API_TOKEN` is set (401 otherwise; constant-time comparison) | `api.app.create_app` (`require_token`) |
| A CLI approval applies only to the recommendations the operator listed | `resiroute export --run-fingerprint`: the 12-hex fingerprint of the listing must match the recomputed recommendations (`decision.workflow.run_fingerprint`), else exit 2 and nothing is approved |
| A public alert never announces a closure nobody approved | `ResiRouteService._approved_alert` rebuilds districts and closure count from approved closures; CAP answers 409 and SMS has no public text without one |
| The audit trail is tamper-evident | SHA-256 hash chain in `decision.audit`, verified on every `/api/audit` and `/api/health` call and when a persisted log (`--audit-path`) is loaded; a broken chain is refused, never extended. Entry details are limited to `str`, `list[str]` and integers within ±(2^53 − 1) so that the browser verifies the same bytes |
| Missing or stale data never yields "no known obstruction" | `core.status.classify_status` |
| Credits never influence emergency routing | `resiroute.wallet` does not import the engine (tested) |
| Wallet reports cannot identify individuals | pseudonymisation and k-anonymity (k = 10) in `wallet.credits` |
| The dashboard's map library is the reviewed file | MapLibre GL JS 4.7.1 from unpkg with Subresource Integrity (`integrity="sha384-..."`) in `web/index.html` |

## Deployment notes

Set `RESIROUTE_API_TOKEN` before starting `resiroute serve` anywhere but on your own machine.
Without it the server runs in demo mode: anyone who can reach it can approve or reject, and the
operator name is self-asserted (the server prints a warning at start). The token protects only
the two decision endpoints; it is a shared secret, not user authentication, so the server is still
meant to run inside an institution's network behind its existing identity provider. Do not expose
`resiroute serve` directly to the internet. The browser dashboard does not send the token.

The audit log is kept in memory unless `--audit-path FILE` is given; persist it for anything
beyond a demonstration. A hash chain shows tampering but does not stop someone who can rewrite the
whole file; anchor the head hash outside the system (for example in the shift log).
The static dashboard (GitHub Pages) contains synthetic demonstration data and, when the measured
tab is built, the Istanbul validation derived from public sources; it holds no personal data.
