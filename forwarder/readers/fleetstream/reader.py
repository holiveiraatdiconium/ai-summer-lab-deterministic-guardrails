"""Reader for FleetStream (source B) — nested JSON, clean.

FleetStream nests everything under sub-objects:

    {
      "vehicle": {"id": "VH-1023", "fleet": "munich-north"},
      "recorded_at": "2026-07-24T10:15:00Z",
      "position": {"latitude": 48.137, "longitude": 11.575},
      "metrics": {
        "speed": {"value": 62.4, "unit": "kph"},
        "fuel":  {"value": 73.2, "unit": "percent"}
      }
    }
"""

from __future__ import annotations

import httpx

from forwarder.datapoint import Datapoint


class FleetStreamReader:
    name = "fleetstream"

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def read(self) -> list[Datapoint]:
        resp = httpx.get(f"{self.base_url}/v2/readings", timeout=10.0)
        resp.raise_for_status()
        records = resp.json().get("readings", [])
        return [
            Datapoint(
                vehicle_id=r["vehicle"]["id"],
                timestamp=r["recorded_at"],
                lat=r["position"]["latitude"],
                lon=r["position"]["longitude"],
                speed_kph=r["metrics"]["speed"]["value"],
                fuel_pct=r["metrics"]["fuel"]["value"],
                source=self.name,
            )
            for r in records
        ]
