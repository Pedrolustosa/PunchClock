from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExportedFile:
    content: bytes
    content_type: str
    file_name: str
