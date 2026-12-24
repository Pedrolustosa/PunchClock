from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PreviewClosureQuery:
    month: str
