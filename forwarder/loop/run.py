"""The forwarder run loop / entrypoint.

One cycle:
  1. read normalized datapoints from every configured source,
  2. package them into one zip per vehicle, per day (the file name also carries
     the run time, so each cycle writes a new, distinctly named zip),
  3. write those zips to storage.

Run one cycle:      python -m forwarder.loop.run --once
Run continuously:   python -m forwarder.loop.run
"""

from __future__ import annotations

import argparse
import time

from forwarder import config
from forwarder.datapoint import Datapoint
from forwarder.packager import package_datapoints
from forwarder.readers.base import Reader
from forwarder.storage import LocalFilesystemStorage, Storage


def run_once(readers: list[Reader], storage: Storage) -> list[str]:
    datapoints: list[Datapoint] = []
    for reader in readers:
        try:
            batch = reader.read()
            datapoints.extend(batch)
            print(f"[read]    {reader.name}: {len(batch)} datapoint(s)")
        except Exception as exc:  # keep the loop resilient during a live demo
            print(f"[read]    {reader.name}: ERROR {exc!r}")

    written = package_datapoints(datapoints, storage)
    for key in written:
        print(f"[written] {key}")
    print(f"[cycle]   {len(datapoints)} datapoint(s) -> {len(written)} zip(s)")
    return written


def run_forever(readers: list[Reader], storage: Storage, interval: float) -> None:
    print(f"[loop]    polling every {interval}s (Ctrl-C to stop)")
    while True:
        run_once(readers, storage)
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Vehicle datapoint forwarder")
    parser.add_argument(
        "--once", action="store_true", help="run a single cycle and exit"
    )
    args = parser.parse_args()

    readers = config.build_readers()
    storage = LocalFilesystemStorage(config.STORAGE_ROOT)

    if args.once:
        run_once(readers, storage)
    else:
        run_forever(readers, storage, config.POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
