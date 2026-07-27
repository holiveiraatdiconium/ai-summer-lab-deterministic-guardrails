"""Forwarder configuration.

Which data sources to read and where they live. Kept intentionally simple: a
flat list of readers. Base URLs can be overridden via environment variables so
the demo is easy to reconfigure live.
"""

from __future__ import annotations

import os

from forwarder.readers.base import Reader
from forwarder.readers.fleetstream import FleetStreamReader
from forwarder.readers.telemetryhub import TelemetryHubReader

# NOTE: RoadsideAux (source C, :8003) is a NEW data source that is not wired in
# yet. See forwarder/readers/roadsideaux/AGENTS.md for the task to add it.
# from forwarder.readers.roadsideaux import RoadsideAuxReader

TELEMETRYHUB_URL = os.environ.get("TELEMETRYHUB_URL", "http://localhost:8001")
FLEETSTREAM_URL = os.environ.get("FLEETSTREAM_URL", "http://localhost:8002")
ROADSIDEAUX_URL = os.environ.get("ROADSIDEAUX_URL", "http://localhost:8003")

STORAGE_ROOT = os.environ.get("FORWARDER_OUTPUT", "output")

# Seconds between polling cycles when running the loop continuously.
POLL_INTERVAL_SECONDS = float(os.environ.get("FORWARDER_POLL_INTERVAL", "10"))


def build_readers() -> list[Reader]:
    return [
        TelemetryHubReader(TELEMETRYHUB_URL),
        FleetStreamReader(FLEETSTREAM_URL),
        # RoadsideAuxReader(ROADSIDEAUX_URL),  # TODO: add via AGENTS.md task
    ]
