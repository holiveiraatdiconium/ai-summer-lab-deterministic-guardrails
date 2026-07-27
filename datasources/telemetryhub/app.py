"""TelemetryHub — mock external data source A (flat JSON, clean).

Standalone FastAPI app. Serves whatever ``scripts/simulate.py`` wrote into
``datasources/telemetryhub/data/datapoints.json`` in TelemetryHub's own flat
schema.

Interactive API docs (Swagger UI) are served at ``/docs`` (ReDoc at ``/redoc``);
the raw OpenAPI schema is at ``/openapi.json``. The root ``/`` redirects to docs.

Run:  uvicorn datasources.telemetryhub.app:app --port 8001
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

DATA_FILE = Path(__file__).parent / "data" / "datapoints.json"

app = FastAPI(
    title="TelemetryHub",
    version="1.0",
    summary="Data source A — flat, clean vehicle telemetry.",
    description=(
        "Mock external telemetry API for the *Deterministic Guardrails* demo.\n\n"
        "The **easy** source: a flat JSON list of vehicle records, one object per "
        "reading. File-backed — it serves whatever `scripts/simulate.py` seeded "
        "into `data/datapoints.json`."
    ),
    openapi_tags=[
        {"name": "meta", "description": "Liveness / service metadata."},
        {"name": "telemetry", "description": "Vehicle telemetry readings."},
    ],
)


class Health(BaseModel):
    status: str = Field(examples=["ok"])
    source: str = Field(examples=["telemetryhub"])


class Datapoint(BaseModel):
    """One flat vehicle reading."""

    vehicle_id: str = Field(examples=["VH-1023"])
    timestamp: str = Field(description="ISO-8601 UTC", examples=["2026-07-24T10:15:00Z"])
    lat: float = Field(examples=[48.137])
    lon: float = Field(examples=[11.575])
    speed_kph: float | None = Field(default=None, examples=[62.4])
    fuel_pct: float | None = Field(default=None, examples=[73.2])


def _read() -> list[dict]:
    """Read the seeded feed without consuming it.

    The same seeded data is served on every read; it stays available until
    ``scripts/simulate.py`` seeds a fresh batch (which overwrites the file).
    """
    if not DATA_FILE.is_file():
        return []
    return json.loads(DATA_FILE.read_text())


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["meta"], summary="Health check")
def health() -> Health:
    return Health(status="ok", source="telemetryhub")


@app.get(
    "/datapoints",
    tags=["telemetry"],
    summary="List vehicle datapoints",
    response_description="A flat list of vehicle telemetry records.",
)
def datapoints() -> list[Datapoint]:
    """Flat list of vehicle records, served as-is until the next seed."""
    return _read()
