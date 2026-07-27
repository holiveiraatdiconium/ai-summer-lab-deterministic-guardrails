"""Storage abstraction.

Today there is one implementation (local filesystem). An object-storage backend
(Azure Blob / S3) can slot in later behind the same interface.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class Storage(Protocol):
    """A minimal key/blob store. Keys are zip file names."""

    def exists(self, key: str) -> bool: ...

    def write(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...

    def list_keys(self) -> list[str]: ...
