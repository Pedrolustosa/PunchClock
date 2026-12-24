from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ListHolidaysQuery:
    year: int | None
