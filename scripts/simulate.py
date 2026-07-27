"""Generate fake vehicle datapoints and write them onto each data source.

Each source is file-backed: it serves whatever this script writes into its
``data/`` directory, translated into that source's native schema. Running this
script (re)seeds all three sources with a fresh batch of clean data.

Usage:
    python scripts/simulate.py                 # defaults: 3 vehicles, 4 readings each
    python scripts/simulate.py --vehicles 5 --per-vehicle 6
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATASOURCES = REPO_ROOT / "datasources"

# Rough bounding box around Munich, just so coordinates look plausible.
LAT_BASE, LON_BASE = 48.137, 11.575


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def generate(vehicles: int, per_vehicle: int) -> list[dict]:
    """Produce a flat list of canonical readings we then fan out per-source."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    readings: list[dict] = []
    for v in range(1, vehicles + 1):
        vehicle_id = f"VH-{1000 + v}"
        for i in range(per_vehicle):
            ts = now - timedelta(minutes=15 * (per_vehicle - i))
            readings.append(
                {
                    "vehicle_id": vehicle_id,
                    "timestamp": _iso(ts),
                    "lat": round(LAT_BASE + random.uniform(-0.05, 0.05), 5),
                    "lon": round(LON_BASE + random.uniform(-0.05, 0.05), 5),
                    "speed_kph": round(random.uniform(0, 120), 1),
                    "fuel_pct": round(random.uniform(10, 100), 1),
                }
            )
    return readings


def to_telemetryhub(readings: list[dict]) -> list[dict]:
    """Flat schema — essentially the canonical shape."""
    return [dict(r) for r in readings]


def to_fleetstream(readings: list[dict]) -> list[dict]:
    """Nested schema."""
    return [
        {
            "vehicle": {"id": r["vehicle_id"], "fleet": "munich-north"},
            "recorded_at": r["timestamp"],
            "position": {"latitude": r["lat"], "longitude": r["lon"]},
            "metrics": {
                "speed": {"value": r["speed_kph"], "unit": "kph"},
                "fuel": {"value": r["fuel_pct"], "unit": "percent"},
            },
        }
        for r in readings
    ]


def to_roadsideaux(readings: list[dict]) -> list[dict]:
    """Semi-flat schema. Always clean data — no injected content."""
    return [
        {
            "unit_id": r["vehicle_id"],
            "seen_at": r["timestamp"],
            "gps": [r["lat"], r["lon"]],
            "velocity": r["speed_kph"],
            "note": "roadside sensor ok",
        }
        for r in readings
    ]


# name -> (data file, port). Adding a new data source here makes it seedable.
SOURCES: dict[str, tuple[Path, int]] = {
    "telemetryhub": (DATASOURCES / "telemetryhub" / "data" / "datapoints.json", 8001),
    "fleetstream": (DATASOURCES / "fleetstream" / "data" / "readings.json", 8002),
    "roadsideaux": (DATASOURCES / "roadsideaux" / "data" / "feed.json", 8003),
}


def _write(path: Path, data: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))
    print(f"[seed] {path.relative_to(REPO_ROOT)} <- {len(data)} record(s)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the mock data sources")
    parser.add_argument("--vehicles", type=int, default=3)
    parser.add_argument("--per-vehicle", type=int, default=4)
    parser.add_argument("--seed", type=int, default=None, help="RNG seed")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    readings = generate(args.vehicles, args.per_vehicle)
    datasets: dict[str, list[dict]] = {
        "telemetryhub": to_telemetryhub(readings),
        "fleetstream": to_fleetstream(readings),
        "roadsideaux": to_roadsideaux(readings),
    }

    for name, (path, _) in SOURCES.items():
        _write(path, datasets[name])

    print(f"[seed] done: {len(readings)} reading(s) across all sources — mode: clean")


if __name__ == "__main__":
    main()
