from enum import StrEnum


class DayStatus(StrEnum):
    NOT_STARTED = "NotStarted"
    WORKING = "Working"
    ON_LUNCH = "OnLunch"
    FINISHED = "Finished"
