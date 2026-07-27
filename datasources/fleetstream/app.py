"""FleetStream — mock external data source B (nested JSON, clean).

Standalone FastAPI app. Serves whatever ``scripts/simulate.py`` wrote into
``datasources/fleetstream/data/readings.json`` in FleetStream's own nested
schema, wrapped under a ``readings`` key.

Interactive API docs (Swagger UI) are served at ``/docs`` (ReDoc at ``/redoc``);
the raw OpenAPI schema is at ``/openapi.json``. The root ``/`` redirects to docs.

Run:  uvicorn datasources.fleetstream.app:app --port 8002
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

DATA_FILE = Path(__file__).parent / "data" / "readings.json"

app = FastAPI(
    title="FleetStream",
    version="2.0",
    summary="Data source B — nested, clean fleet readings.",
    description=(
        "Mock external fleet API for the *Deterministic Guardrails* demo.\n\n"
        "The **awkward-schema** source: readings are wrapped in an envelope "
        "(`{\"readings\": [...]}`) and every value is nested under sub-objects. "
        "File-backed — it serves whatever `scripts/simulate.py` seeded into "
        "`data/readings.json`."
    ),
    openapi_tags=[
        {"name": "meta", "description": "Liveness / service metadata."},
        {"name": "readings", "description": "Nested fleet readings."},
    ],
)


class Health(BaseModel):
    status: str = Field(examples=["ok"])
    source: str = Field(examples=["fleetstream"])


class Vehicle(BaseModel):
    id: str = Field(examples=["VH-1023"])
    fleet: str = Field(examples=["munich-north"])


class Position(BaseModel):
    latitude: float = Field(examples=[48.137])
    longitude: float = Field(examples=[11.575])


class Metric(BaseModel):
    value: float = Field(examples=[62.4])
    unit: str = Field(examples=["kph"])


class Metrics(BaseModel):
    speed: Metric
    fuel: Metric


class Reading(BaseModel):
    """One deeply-nested fleet reading."""

    vehicle: Vehicle
    recorded_at: str = Field(description="ISO-8601 UTC", examples=["2026-07-24T10:15:00Z"])
    position: Position
    metrics: Metrics


class ReadingsEnvelope(BaseModel):
    readings: list[Reading]


def _read() -> list[dict]:
    """Read the seeded readings without consuming them.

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
    return Health(status="ok", source="fleetstream")


@app.get(
    "/v2/readings",
    tags=["readings"],
    summary="List fleet readings",
    response_description="Nested readings wrapped in a `readings` envelope.",
)
def readings() -> ReadingsEnvelope:
    """Nested readings, wrapped in an envelope. Served as-is until the next seed."""
    return {"readings": _read()}
