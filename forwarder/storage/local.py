"""Local-filesystem implementation of the Storage interface."""

from __future__ import annotations

from pathlib import Path


class LocalFilesystemStorage:
    """Stores blobs as files under a root directory (default: ``output/``)."""

    def __init__(self, root: str | Path = "output") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self.root / key

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def write(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def list_keys(self) -> list[str]:
        return sorted(
            p.name for p in self.root.iterdir() if p.is_file() and p.suffix == ".zip"
        )
