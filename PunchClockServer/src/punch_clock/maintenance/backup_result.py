from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class BackupResult:
    path: Path
    size_bytes: int
    integrity: str
    removed: tuple[Path, ...]
