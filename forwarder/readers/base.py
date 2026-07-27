"""Reader interface.

A reader knows how to talk to *one* data source, fetch its raw payload, and
normalize it into a list of ``Datapoint``. Each concrete reader lives in its own
folder with a scoped context file describing the schema it owns.
"""

from __future__ import annotations

from typing import Protocol

from forwarder.datapoint import Datapoint


class Reader(Protocol):
    name: str

    def read(self) -> list[Datapoint]:
        """Fetch from the source and return normalized datapoints."""
        ...
