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
| The audit trail is tamper-evident | SHA-256 hash chain in `decision.audit`, verified on every `/api/audit` call |
| Missing or stale data never yields "no known obstruction" | `core.status.classify_status` |
| Credits never influence emergency routing | `resiroute.wallet` does not import the engine (tested) |
| Wallet reports cannot identify individuals | pseudonymisation and k-anonymity (k = 10) in `wallet.credits` |

## Deployment notes

The reference server has no authentication: it is meant to run inside an institution's network
behind its existing identity provider. Do not expose `resiroute serve` directly to the internet.
The static dashboard (GitHub Pages) contains synthetic demonstration data and, when the measured
tab is built, the Istanbul validation derived from public sources; it holds no personal data.
