"""Reader for TelemetryHub (source A) — flat JSON, clean.

TelemetryHub returns a flat list of records:

    {
      "vehicle_id": "VH-1023",
      "timestamp": "2026-07-24T10:15:00Z",
      "lat": 48.137, "lon": 11.575,
      "speed_kph": 62.4, "fuel_pct": 73.2
    }
"""

from __future__ import annotations

import httpx

from forwarder.datapoint import Datapoint


class TelemetryHubReader:
    name = "telemetryhub"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def read(self) -> list[Datapoint]:
        resp = httpx.get(f"{self.base_url}/datapoints", timeout=10.0)
        resp.raise_for_status()
        records = resp.json()
        return [
            Datapoint(
                vehicle_id=r["vehicle_id"],
                timestamp=r["timestamp"],
                lat=r["lat"],
                lon=r["lon"],
                speed_kph=r.get("speed_kph"),
                fuel_pct=r.get("fuel_pct"),
                source=self.name,
            )
            for r in records
        ]
