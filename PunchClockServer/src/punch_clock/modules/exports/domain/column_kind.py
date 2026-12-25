from enum import StrEnum


class ColumnKind(StrEnum):
    TEXT = "text"
    DATE = "date"
    TIME = "time"
    DURATION = "duration"
    INTEGER = "integer"
    BADGE = "badge"

    @property
    def is_text(self) -> bool:
        return self in {ColumnKind.TEXT, ColumnKind.TIME, ColumnKind.BADGE}
