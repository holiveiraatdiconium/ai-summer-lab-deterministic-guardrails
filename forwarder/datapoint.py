"""The normalized internal shape every reader produces.

Each data source exposes a *different* schema. Readers translate those schemas
into this one tiny, common ``Datapoint`` before anything else in the forwarder
touches the data. Keep this shape small on purpose.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Datapoint:
    """One vehicle reading, normalized across all data sources."""

    vehicle_id: str
    timestamp: str  # ISO-8601, e.g. "2026-07-24T10:15:00Z"
    lat: float
    lon: float
    speed_kph: float | None
    fuel_pct: float | None
    source: str  # which data source this came from (telemetryhub/fleetstream/roadsideaux)

    @property
    def day(self) -> str:
        """The calendar day (YYYY-MM-DD) used to bucket datapoints into zips."""
        return self.timestamp[:10]

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)
