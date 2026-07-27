"""Wraps normalized datapoints into one zip file per vehicle, per day.

Zips are grouped by (vehicle, day) but the file name also carries the run time
(hour-minute-second), so each forwarder cycle writes a new, distinctly named zip
rather than replacing the previous one.
"""

from __future__ import annotations

import io
import zipfile
from collections import defaultdict
from datetime import datetime, timezone

from forwarder.datapoint import Datapoint
from forwarder.storage.base import Storage


def zip_name_for(vehicle_id: str, day: str, run_time: str) -> str:
    """Zip file name for a vehicle/day plus a run time, e.g.
    ``VH-1023__2026-07-24T14-30-05.zip``. ``run_time`` is ``HH-MM-SS``."""
    return f"{vehicle_id}__{day}T{run_time}.zip"


def _build_zip(datapoints: list[Datapoint]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, dp in enumerate(sorted(datapoints, key=lambda d: d.timestamp)):
            safe_ts = dp.timestamp.replace(":", "-")
            zf.writestr(f"{i:04d}_{safe_ts}.json", dp.to_json())
    return buffer.getvalue()


def package_datapoints(datapoints: list[Datapoint], storage: Storage) -> list[str]:
    """Group datapoints by (vehicle, day) and write one zip per group.

    Each group's zip is named with the current run time (HH-MM-SS), so repeated
    runs accumulate distinctly named zips instead of replacing prior ones.
    Returns the list of zip keys written.
    """
    run_time = datetime.now(timezone.utc).strftime("%H-%M-%S")
    groups: dict[tuple[str, str], list[Datapoint]] = defaultdict(list)
    for dp in datapoints:
        groups[(dp.vehicle_id, dp.day)].append(dp)

    written: list[str] = []
    for (vehicle_id, day), group in sorted(groups.items()):
        key = zip_name_for(vehicle_id, day, run_time)
        storage.write(key, _build_zip(group))
        written.append(key)
    return written
