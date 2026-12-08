# Module contracts (release 1.2.0)

These interfaces are frozen for the 1.2.0 work so that every work package can proceed
independently. A contract changes only through a pull request approved by the technical lead.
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
`pyproject.toml` so that `pip install .` (used by the Pages build) ships them. Every file stays below
2.4 MB (the pre-commit limit is 2.5 MB). The data set name is `istanbul-oct2026`.

## C1 — Real road network data set

* `network.json.gz`: gzip of `json.dumps(RoadNetwork.to_dict())`, read back with
  `RoadNetwork.from_dict`.
* `metadata.json`:

```json
{
  "name": "istanbul-oct2026",
  "bbox": [min_lon, min_lat, max_lon, max_lat],
  "osm_extract_date": "YYYY-MM-DD",
  "counts": {"nodes": 0, "links": 0, "facilities": 0, "stations": 0, "teams": 0},
  "licence": "ODbL (OpenStreetMap); Copernicus GLO-30 where used",
  "sources": ["..."],
  "sha256": "<sha256 of network.json.gz>"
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
| `id` | str | `FP-001`, … |
| `name` | str | place name as reported |
| `kind` | str | `underpass`, `sag`, `street` or `unknown` |
| `reported_at` | str | ISO 8601 with offset |
| `source_url` | str | original article or official statement |
| `archive_url` | str | web.archive.org snapshot |
| `publisher` | str | |
| `location_precision_m` | number | ≤ 250 for inclusion |
| `verified_by` | str | person who checked the location against the source |
| `link_id` | str or null | filled by code at run time, never by hand |

## C5 — Station rainfall

`rain_stations.csv`, UTF-8, comma separated:

```
station_id,name,lat,lon,district,window_start,window_end,total_mm,source_url,provenance,location_note
```

`window_*` are ISO 8601 with offset; `provenance` is `measured` for gauge totals.
Hourly temporal profiles and the day-ahead forecast use:

```
station_id,time,precipitation_mm,source_url,provenance
```

(`rain_profile_hourly.csv`, `forecast_day1_hourly.csv`; `provenance` is `simulated`).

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
resiroute export --approve-as NAME --approve R0001 R0004 ...   # no bulk approval
resiroute validate --dataset istanbul-oct2026                  # calls measured.main
```

## C10 — Static demo

`window.RESIROUTE_SNAPSHOT` in `web/demo/snapshot.js` keeps its current schema. The measured case
is written to `web/demo/istanbul.js` as `window.RESIROUTE_ISTANBUL` (≤ 2.4 MB). CAP messages are
built in the browser from approved items only; the snapshot carries `outputs.cap_template` with the
placeholders `{{operator}}`, `{{n}}` and `{{districts}}`. Generated files are committed only on the
release branch.

## C11 — Interface language

`web/i18n.js` exports `{tr: {...}, en: {...}}` with identical keys. `#lang=en` in the URL selects
English; otherwise the browser language decides.
