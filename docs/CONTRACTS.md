# Module contracts (release 1.3.0)

These interfaces were fixed for the 1.2.0 work and are kept, with the additions noted, in 1.3.0, so that every work package can proceed
independently ("frozen" is reserved for the preregistration).
Work packages: **P1** network data (network, loader, facilities), **P2** engine and command line
(plug-ins, scenarios, CLI), **P3** dashboard (static demo, interface language); "validation" is the
measured-validation package. These labels are unrelated to the pilot acceptance criteria P1–P5 of
the feasibility study. A contract changes only through a pull request approved by the technical lead.
Until a producer delivers, consumers develop against small fixtures in `tests/fixtures/` that
follow the schema below.

| # | Contract | Producer → consumers |
|---|---|---|
| C1 | Real road network data set | P1 → validation, dashboard |
| C2 | Data set loader | P1 → all |
| C3 | Facility source field | P1 |
| C4 | Flooded points | validation → dashboard |
| C5 | Station rainfall | validation → model |
| C6 | Plug-in provenance | P2 → all |
| C7 | Long-duration scenarios | P2 → validation |
| C8 | Measured validation | validation → CLI, dashboard |
| C9 | Command line | P2 |
| C10 | Static demo | P3 |
| C11 | Interface language | P3 |

All data files live under `src/resiroute/data/istanbul/` and must be listed in the package data of
`pyproject.toml` so that `pip install .` (used by the Pages build) ships them. Every data file stays
below 2.4 MB; the generated dashboard snapshot (`web/demo/snapshot.js`, about 3.6 MB) stays below
the pre-commit limit of 4 MB. The data set name is `istanbul-oct2026`.

## C1 — Real road network data set

* `network-00.json.gz`, `network-01.json.gz`, … (or a single `network.json.gz`): gzip shards,
  each a compact JSON fragment of `RoadNetwork.to_dict()`, listed in `metadata.json`; the loader
  merges them (lists concatenated) and reads the result with `RoadNetwork.from_dict`. The
  `istanbul-oct2026` network has two shards, each below the 2.4 MB limit.
* `metadata.json`:

```json
{
  "name": "istanbul-oct2026",
  "bbox": [min_lon, min_lat, max_lon, max_lat],
  "osm_extract_date": "YYYY-MM-DD",
  "counts": {"nodes": 0, "links": 0, "facilities": 0, "stations": 0, "teams": 0},
  "licence": "ODbL (OpenStreetMap); Copernicus GLO-30 where used",
  "sources": ["..."],
  "files": [{"name": "network-00.json.gz", "sha256": "<sha256 of the shard>", "bytes": 0}],
  "sha256": "<sha256 of the concatenated shard bytes, in the order of files>"
}
```

* Labels: the network is `measured` (OpenStreetMap). Hydrological attributes derived from the DEM
  are simulated; default attributes are assumptions and are flagged in `metadata.json`. Teams are
  `synthetic`.

## C2 — Data set loader

```python
from resiroute.network.datasets import load_dataset

load_dataset(name: str) -> RoadNetwork     # name: "demo" | "istanbul-oct2026"
```

Loads without network access. Unknown names raise `KeyError` listing the known names.

## C3 — Facility source

`Facility` gains `source: str = ""` (for example `"osm:node/123456"`). The default keeps every
existing network and test valid.

## C4 — Flooded points

`flooded_points.geojson`: a `FeatureCollection` of `Point` features (`[lon, lat]`) with properties:

| Property | Type | Notes |
|---|---|---|
| `id` | str | `IST01`, … (an id is never reused) |
| `name` | str | place name as reported |
| `kind` | str | `underpass`, `sag`, `street` or `unknown` |
| `reported_at` | str | ISO 8601 with offset |
| `source_url` | str | original article or official statement |
| `archive_url` | str | web.archive.org snapshot |
| `publisher` | str | |
| `location_precision_m` | number | ≤ 250 for inclusion |
| `verified_by` | str | role or name of the checker who compared the location with the archived source |
| `link_id` | str or null | filled by code at run time, never by hand |

## C5 — Station rainfall

`rain_stations.csv`, UTF-8, comma separated:

```
station_id,name,lat,lon,district,window_start,window_end,total_mm,source_url,provenance,location_note
```

`window_*` are ISO 8601 with offset; `provenance` is `measured` for gauge totals.
Hourly temporal profiles (`rain_profile_hourly.csv`) use:

```
station_id,time,precipitation_mm,source_url,provenance
```

The day-ahead forecast (`forecast_day1_hourly.csv`) adds the issue time of the forecast run:

```
station_id,time,precipitation_mm,source_url,provenance,issued_at
```

`provenance` is `simulated` in both files.

## C6 — Plug-in provenance

Every hazard plug-in constructor accepts `provenance: Provenance`. Plug-ins whose input can be
synthetic do not default to `MEASURED`. `ResiRouteService` passes `Provenance.SYNTHETIC` for
demonstration inputs.

## C7 — Long-duration scenarios

Engine constants do not change. Longer events use the existing parameters of
`ScenarioLibrary(durations=(180, 360, 720, 1440), patterns=...)`. Scenario identifiers match
`T\d{3}-D\d{3,4}-…`.

## C8 — Measured validation

```python
from resiroute.validation import run_validation_measured, MeasuredValidationReport

run_validation_measured(
    network: RoadNetwork,
    flooded: list[FloodedPoint],
    rain: list[RainStation],
    profile: list[HourlyRain],
    forecast: list[HourlyRain] | None,
    prereg: dict,
) -> MeasuredValidationReport

resiroute.validation.measured.main(argv: list[str] | None = None) -> int   # CLI hook
```

`MeasuredValidationReport.to_dict()` keeps the keys of `ValidationReport.to_dict()`
(`labels`, `A_model`, `B_decision`, `C_dem_correction`, `D_sensitivity`, `E_transfer`) and adds
`baseline`, `ci95`, `recall_at_k`, `recall_at_share` and `preregistration_sha256`. A test that
cannot run (for example C without a DEM) reports `{"status": "not_run_<reason>"}`.

## C9 — Command line

```
resiroute export --approve-as NAME                             # list; prints "Run fingerprint: <12 hex>"
resiroute export --approve-as NAME --role ROLE ... --run-fingerprint HEX --approve R0001 R0004 ...
                                                               # no bulk approval; each item needs a competent role
resiroute validate --dataset istanbul-oct2026                  # calls measured.main; runs only at tag v1.2.0
resiroute serve --audit-path FILE                              # also export: persist the audit log
```

Errors that the user can fix (unknown scenario id, missing operator, missing or mismatching run
fingerprint, unknown recommendation id, broken audit chain) are one line on stderr and exit
status 2; nothing is approved or written then. Console output replaces characters the console
cannot encode with `?`; files are always written as UTF-8.

## C10 — Static demo

`window.RESIROUTE_SNAPSHOT` in `web/demo/snapshot.js` keeps its current schema. The measured case
is written to `web/demo/istanbul.js` as `window.RESIROUTE_ISTANBUL` (≤ 2.4 MB). CAP messages are
built in the browser from approved items only; the snapshot carries `outputs.cap_template` with the
placeholders `{{operator}}`, `{{n}}` and `{{districts}}`. The public SMS is built the same way:
`outputs.sms_public_template` holds `{{time}}`, `{{hours}}`, `{{districts}}` and `{{roads}}`;
`outputs.sms_districts` lists `[district, GSM-7 name]` and `outputs.sms_roads` lists
`[link id, GSM-7 street name]` pairs in the server's order; the browser names only the districts
and streets of approved safety closures. Both changes are additive: an older snapshot whose template has no
`{{districts}}` still works (only `{{n}}` is filled). The generated files (`snapshot.js`, `istanbul.js`,
`karar-kitabi.pdf`) are committed on `main` and regenerated with every engine change, so a clone
opened from disk shows the current engine; the Pages build recomputes the snapshot and the book
anyway. `istanbul.js` is never recomputed with newer code: it is the frozen run, and only its
place names are added (`python -m resiroute.static_istanbul --names-only`).

## C11 — Interface language

`web/i18n.js` exports `{tr: {...}, en: {...}}` with identical keys. `#lang=en` in the URL selects
English; otherwise the browser language decides.
