from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GetClosureQuery:
    month: str
