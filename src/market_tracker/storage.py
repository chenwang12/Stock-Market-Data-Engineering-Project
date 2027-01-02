"""File storage for batches. An S3 version with the same methods replaces this on day 6."""

from pathlib import Path


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root

    def exists(self, key: str) -> bool:
        return (self.root / key).is_file()

    def read(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    def write_once(self, key: str, content: bytes) -> None:
        """Save a new file. Refuses to overwrite, and never leaves a half-written file."""
        target = self.root / key
        if target.exists():
            raise FileExistsError(f"{key} is already stored and cannot be replaced")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        temporary.write_bytes(content)
        temporary.replace(target)

    def folders(self, prefix: str) -> list[str]:
        parent = self.root / prefix
        if not parent.is_dir():
            return []
        return sorted(path.name for path in parent.iterdir() if path.is_dir())
