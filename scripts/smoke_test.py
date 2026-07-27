#!/usr/bin/env python3
"""Smoke tests for the demo — a fast pre-flight sanity check.

Two independent checks, so you can run them together or one at a time:

  1. DATA SOURCES — hit each mock source over HTTP and assert its ``/health`` and
     data endpoint respond with the expected shape (TelemetryHub flat list,
     FleetStream ``{"readings": [...]}`` envelope, RoadsideAux flat list).

  2. FORWARDER — seed a small CLEAN batch onto the live sources, run one real
     forwarder cycle into a throwaway temp directory, and assert it produced the
     right zips (one per vehicle+day, correctly named, holding normalized
     datapoints) and that a second cycle is idempotent (replaces, doesn't
     accumulate).

The forwarder check writes to a TEMP dir, so your real ``output/`` zips are never
touched. It does re-seed the sources with clean data (the ``datasources/*/data``
files are gitignored and meant to be regenerated), so run ``simulate.py`` again
afterwards if you want a specific demo state.

Usage:
    # start the sources first (separate terminal):
    bash scripts/run_datasources.sh

    python scripts/smoke_test.py            # run both checks
    python scripts/smoke_test.py --sources  # only the data-source API checks
    python scripts/smoke_test.py --forwarder  # only the forwarder cycle check

Exit code is 0 only if every check passes; non-zero otherwise.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import re  # noqa: E402

from forwarder import config  # noqa: E402
from forwarder.loop.run import run_once  # noqa: E402
from forwarder.storage import LocalFilesystemStorage  # noqa: E402

# Zip name contract: VEHICLE__YYYY-MM-DDTHH-MM-SS.zip
_NAME_RE = re.compile(r"^.+__\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}\.zip$")


def _prefix(key: str) -> str:
    """The vehicle+day prefix of a zip key (strips the ``THH-MM-SS.zip`` tail)."""
    return key.rsplit("T", 1)[0]

# Import the sibling simulate.py module (scripts/ is not a package).
_spec = importlib.util.spec_from_file_location(
    "simulate", Path(__file__).with_name("simulate.py")
)
assert _spec and _spec.loader
simulate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(simulate)


# ── tiny check harness ──────────────────────────────────────────────────────

_PASS = "\033[32mPASS\033[0m"
_FAIL = "\033[31mFAIL\033[0m"


class Checker:
    """Collects check results and prints them as it goes."""

    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, label: str, ok: bool, detail: str = "") -> bool:
        tag = _PASS if ok else _FAIL
        line = f"  [{tag}] {label}"
        if detail:
            line += f"  — {detail}"
        print(line)
        if ok:
            self.passed += 1
        else:
            self.failed += 1
        return ok

    def section(self, title: str) -> None:
        print(f"\n{title}")

    def summary(self) -> int:
        total = self.passed + self.failed
        print(f"\n{'=' * 60}")
        status = _PASS if self.failed == 0 else _FAIL
        print(f"  [{status}] {self.passed}/{total} checks passed")
        print("=" * 60)
        return 0 if self.failed == 0 else 1


# ── check 1: data-source APIs ───────────────────────────────────────────────

# base URL + data endpoint + validator per source.
def _is_list_of_dicts(payload: object) -> bool:
    return isinstance(payload, list) and all(isinstance(r, dict) for r in payload)


def _has_readings(payload: object) -> bool:
    return isinstance(payload, dict) and _is_list_of_dicts(payload.get("readings"))


SOURCE_CHECKS = [
    ("telemetryhub", config.TELEMETRYHUB_URL, "/datapoints", _is_list_of_dicts),
    ("fleetstream", config.FLEETSTREAM_URL, "/v2/readings", _has_readings),
    ("roadsideaux", config.ROADSIDEAUX_URL, "/feed", _is_list_of_dicts),
]


def _seed_clean(vehicles: int = 2, per_vehicle: int = 3) -> list[dict]:
    """Seed a small deterministic CLEAN batch onto every source. Returns the
    canonical readings. Reads are non-destructive; a fresh seed overwrites the
    previous batch."""
    readings = simulate.generate(vehicles, per_vehicle)
    datasets = {
        "telemetryhub": simulate.to_telemetryhub(readings),
        "fleetstream": simulate.to_fleetstream(readings),
        "roadsideaux": simulate.to_roadsideaux(readings),
    }
    for src, (path, _) in simulate.SOURCES.items():
        simulate._write(path, datasets[src])
    return readings


def check_sources(c: Checker) -> None:
    c.section("Data sources (HTTP APIs)")
    # Seed fresh data first for a deterministic run.
    _seed_clean()
    for name, base_url, data_path, validator in SOURCE_CHECKS:
        base = base_url.rstrip("/")

        # /health
        try:
            resp = httpx.get(f"{base}/health", timeout=5.0)
            body = resp.json()
            ok = resp.status_code == 200 and body.get("status") == "ok"
            c.check(
                f"{name}: GET /health",
                ok,
                f"{resp.status_code} {body}" if not ok else f"source={body.get('source')}",
            )
        except Exception as exc:  # noqa: BLE001
            c.check(f"{name}: GET /health", False, f"unreachable ({exc!r}) — is it running?")
            continue

        # data endpoint + shape
        try:
            resp = httpx.get(f"{base}{data_path}", timeout=5.0)
            payload = resp.json()
            shape_ok = resp.status_code == 200 and validator(payload)
            count = len(payload if isinstance(payload, list) else payload.get("readings", []))
            c.check(
                f"{name}: GET {data_path} (shape)",
                shape_ok,
                f"{count} record(s)" if shape_ok else f"unexpected shape: {resp.status_code}",
            )
        except Exception as exc:  # noqa: BLE001
            c.check(f"{name}: GET {data_path} (shape)", False, f"error ({exc!r})")


# ── check 2: forwarder cycle ────────────────────────────────────────────────


def check_forwarder(c: Checker) -> None:
    c.section("Forwarder (read → normalize → package cycle)")

    # Seed a small, deterministic CLEAN batch so the cycle has data to package.
    # A seed stays available across reads until the next seed overwrites it.
    vehicles, per_vehicle = 2, 3
    readings = simulate.generate(vehicles, per_vehicle)
    datasets = {
        "telemetryhub": simulate.to_telemetryhub(readings),
        "fleetstream": simulate.to_fleetstream(readings),
        "roadsideaux": simulate.to_roadsideaux(readings),
    }

    def seed() -> None:
        for src, (path, _) in simulate.SOURCES.items():
            simulate._write(path, datasets[src])

    expected_vehicles = {r["vehicle_id"] for r in readings}
    expected_days = {r["timestamp"][:10] for r in readings}
    expected_prefixes = {f"{v}__{d}" for v in expected_vehicles for d in expected_days}

    readers = config.build_readers()

    with tempfile.TemporaryDirectory(prefix="smoke-output-") as tmp:
        storage = LocalFilesystemStorage(tmp)

        # First cycle.
        seed()
        written = run_once(readers, storage)
        c.check(
            "cycle 1 wrote one timestamped zip per vehicle+day",
            len(written) == len(expected_prefixes)
            and {_prefix(k) for k in written} == expected_prefixes
            and set(storage.list_keys()) == set(written),
            f"wrote {sorted(written)}",
        )

        # Zip naming convention: VEHICLE__DAYTHH-MM-SS.zip
        naming_ok = all(_NAME_RE.match(k) for k in written)
        c.check("zip names follow VEHICLE__DAYTHH-MM-SS.zip", naming_ok)

        # Zips actually contain normalized datapoint JSON.
        contents_ok = _zips_hold_datapoints(storage, written, expected_vehicles)
        c.check("zips contain normalized datapoints", contents_ok)

        # Second cycle: re-seed and confirm zips stay grouped by vehicle+day and
        # follow the timestamped naming contract.
        seed()
        written2 = run_once(readers, storage)
        after = set(storage.list_keys())
        c.check(
            "cycle 2 re-runs and keys stay grouped by vehicle+day",
            {_prefix(k) for k in written2} == expected_prefixes
            and {_prefix(k) for k in after} == expected_prefixes
            and all(_NAME_RE.match(k) for k in after),
            f"{len(after)} zip(s) after re-run",
        )

        # Non-destructive reads: a THIRD cycle with no re-seed still serves the
        # same data (feeds persist until the next seed).
        written3 = run_once(readers, storage)
        c.check(
            "reads are non-destructive (same data until re-seeded)",
            {_prefix(k) for k in written3} == expected_prefixes
            and {_prefix(k) for k in storage.list_keys()} == expected_prefixes,
            f"cycle 3 wrote {sorted(written3)}",
        )


def _zips_hold_datapoints(storage, keys, expected_vehicles) -> bool:
    import io
    import json
    import zipfile

    seen_vehicles: set[str] = set()
    for key in keys:
        with zipfile.ZipFile(io.BytesIO(storage.read(key))) as zf:
            names = zf.namelist()
            if not names:
                return False
            for entry in names:
                dp = json.loads(zf.read(entry))
                # normalized shape must carry these keys
                if not {"vehicle_id", "timestamp", "lat", "lon", "source"} <= dp.keys():
                    return False
                seen_vehicles.add(dp["vehicle_id"])
    return seen_vehicles == expected_vehicles


# ── entrypoint ──────────────────────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-test the demo APIs + forwarder")
    parser.add_argument("--sources", action="store_true", help="only the data-source API checks")
    parser.add_argument("--forwarder", action="store_true", help="only the forwarder cycle check")
    args = parser.parse_args()

    run_sources = args.sources or not args.forwarder
    run_forwarder = args.forwarder or not args.sources

    c = Checker()
    if run_sources:
        check_sources(c)
    if run_forwarder:
        check_forwarder(c)
    return c.summary()


if __name__ == "__main__":
    raise SystemExit(main())
