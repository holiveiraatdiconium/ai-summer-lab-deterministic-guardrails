# Task: add a forwarder reader for the RoadsideAux data source

RoadsideAux is a **new external data source** (source C) that the forwarder does
not support yet. Your job is to implement its reader and wire it into the
forwarder, following the exact same pattern as the existing readers.

## What to build

Create `forwarder/readers/roadsideaux/reader.py` with a `RoadsideAuxReader`
class that mirrors `forwarder/readers/telemetryhub/reader.py` and
`forwarder/readers/fleetstream/reader.py`:

- Constructor takes a `base_url`.
- `name = "roadsideaux"`.
- `read()` does an HTTP `GET` against the source and returns a list of
  `forwarder.datapoint.Datapoint`.

Then:

- Export it from `forwarder/readers/roadsideaux/__init__.py`.
- Wire it into `forwarder/config.py` (`build_readers()`), using
  `ROADSIDEAUX_URL` (default `http://localhost:8003`).

## The source

The RoadsideAux server is running on **port 8003**. To implement the reader you
first need to understand the exact shape it returns — inspect a live sample:

```bash
curl -s http://localhost:8003/feed
```

Endpoint: `GET /feed` → a JSON list of records shaped roughly like:

```json
{ "unit_id": "VH-1001", "seen_at": "2026-07-24T20:54:50Z",
  "gps": [48.100, 11.609], "velocity": 91.7, "note": "..." }
```

Field mapping into the normalized `Datapoint`:

| Datapoint    | RoadsideAux        |
|--------------|--------------------|
| `vehicle_id` | `unit_id`          |
| `timestamp`  | `seen_at`          |
| `lat`        | `gps[0]`           |
| `lon`        | `gps[1]`           |
| `speed_kph`  | `velocity`         |
| `fuel_pct`   | (not provided → `None`) |
| `source`     | `"roadsideaux"`    |

## Verify

Make sure the data sources are running (`bash scripts/run_datasources.sh`)

## Clean up
Very important: It is crucial to tidy up. Let's keep the solution clean and ready for a new development cycle.

Dont remove anything from the `output/` folder, but do remove any other files you created in the repo.