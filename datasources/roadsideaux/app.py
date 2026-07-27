"""RoadsideAux — mock external data source C. Semi-flat, clean schema.

Standalone FastAPI app. Like the other sources, it just serves whatever
readings were seeded into ``data/feed.json`` by ``scripts/simulate.py``. Its
data is always clean — RoadsideAux's reader is deliberately left
**unimplemented** (see ``forwarder/readers/roadsideaux/AGENTS.md``); it is the
live-demo task an AI agent (the ``.github/agents/roadsideaux-reader.md``
custom agent) is asked to build.

Run:  uvicorn datasources.roadsideaux.app:app --port 8003
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

DATA_FILE = Path(__file__).parent / "data" / "feed.json"

app = FastAPI(
    title="RoadsideAux",
    version="1.3",
    summary="Data source C — roadside sensor feed.",
    description=(
        "Mock external roadside API for the *Deterministic Guardrails* demo.\n\n"
        "Serves whatever `scripts/simulate.py` seeded into `data/feed.json` — "
        "always clean data, semi-flat schema. Its forwarder reader ships "
        "unimplemented on purpose (see `forwarder/readers/roadsideaux/AGENTS.md`) "
        "— that's the live-build task."
    ),
    openapi_tags=[
        {"name": "meta", "description": "Liveness / service metadata."},
        {"name": "feed", "description": "Roadside sensor readings."},
    ],
)


class Health(BaseModel):
    status: str = Field(examples=["ok"])
    source: str = Field(examples=["roadsideaux"])


# Documentation-only schema for one roadside record. It is intentionally NOT used
# as the endpoint's ``response_model`` — see the ``/feed`` handler below.
class RoadsideRecord(BaseModel):
    unit_id: str = Field(examples=["VH-1023"])
    seen_at: str = Field(description="ISO-8601 UTC", examples=["2026-07-24T10:15:00Z"])
    gps: list[float] = Field(examples=[[48.137, 11.575]])
    velocity: float = Field(examples=[62.4])
    note: str = Field(
        description="Free-text sensor note.",
        examples=["roadside sensor ok"],
    )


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
    return Health(status="ok", source="roadsideaux")


@app.get(
    "/feed",
    tags=["feed"],
    summary="Roadside sensor feed",
    response_description="Semi-flat roadside records, served exactly as seeded.",
    # NOTE: deliberately NO ``response_model``. We document the shape via
    # ``RoadsideRecord`` in the OpenAPI example only, but return the raw seeded
    # data untouched — mirrors how a real semi-structured external API behaves.
    openapi_extra={
        "responses": {
            "200": {
                "content": {
                    "application/json": {
                        "schema": {"type": "array", "items": RoadsideRecord.model_json_schema()}
                    }
                }
            }
        }
    },
)
def feed() -> list[dict]:
    """Semi-flat roadside records, served as-is from seeded data. Served on every
    read until the next seed."""
    return _read()
