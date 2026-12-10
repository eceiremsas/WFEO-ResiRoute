# Roadmap

The phases and months below are the pilot plan of the feasibility study
([submission/FEASIBILITY.md §2.2](submission/FEASIBILITY.md#22-phases)); the acceptance criteria
P1–P6 and the go/no-go matrix are defined there in §2.3, the payer and the procurement route in
§2.5, and the costs in §3. AKOM (Istanbul Metropolitan Municipality Disaster Coordination Centre)
is the proposed pilot host and coordinating viewer; each output is approved by its competent
authority (health command-control, İBB İtfaiye, İBB Ulaşım with the police, KGM, AFAD/Valilik;
FEASIBILITY §2.1). No partner has agreed yet.

Months are counted from the signature of phase 0; phase 0 itself takes 3–9 months (6 central), so
the decision gate falls 15–21 months after the first letter of intent.

| Phase | Months | Goal | Main work |
|---|---|---|---|
| −1. Letters of intent | up to 3 months before phase 0 | Choose the funding route | AKOM walkthrough; letters of intent; team company in a technopark; GovTech İstanbul problem submission or TÜBİTAK 1001 application |
| 0. Agreement | 3–9 months | Agree how the pilot runs | Protocols with AKOM and the data owners; output-to-service-group mapping with AFAD İstanbul; KVKK assessment and VERBİS entry; shadow-mode rules (no output leaves the system); named İBB counterpart |
| 1. Calibration | +1–4 | Replace illustrative coefficients; the measured October 2026 test showed the underpass ranking needs real inventory data | MGM IDF coefficients (paid data); İSKİ drainage and pump inventory; underpass geometry; 112 fleet mix and wading depths; staging points |
| 2. Network | +3–6 | Run on the whole Istanbul network (all 39 districts) | OSM to PostGIS; catchments from the Copernicus DEM with the OSM underpass/bridge correction; OSRM/pgRouting profiles for the 8 vehicle classes; road owner per link |
| 3. Live feeds and security | +5–8 | Connect the open sources (only the ECMWF gauge forecast is read live, as an optional view) and close the security gaps | EUMETSAT H SAF H60B/H90, ECMWF open ensemble, AKOM gauges, field reports; staleness rules; per-user accounts via İBB's identity provider; bundled map assets and fonts; penetration test |
| 4. Shadow operation | +7–12 | Record recommendations next to each approver's real decisions, never published | Each significant rain event is preregistered and scored; shadow analyst in AKOM on event nights; 112 dispatch logs compared after events; approver feedback recorded |
| 5. Decision gate | +12 | İBB and the approvers decide by the go/no-go matrix | Stop, extend shadow mode, limited go-live (conservative closures and the B1 ranking) or full go-live |
| Go-live | +13–18, only after a positive gate | Production use | High availability on two domestic sites, single sign-on, 112 and police integration, Waze for Cities, CAP agreement with AFAD, handover to İBB Bilgi İşlem |

After the pilot: a second city at the tier it can afford (FEASIBILITY §7.2) and a second hazard
(wildfire and earthquake plug-ins calibrated with local data).

Each phase keeps the design rules: human approval by the competent authority, provenance labels,
no "safe" label and conservative handling of missing data.
