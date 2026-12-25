from enum import StrEnum


class TodayStatus(StrEnum):
    WORKING = "Working"
    ON_LUNCH = "OnLunch"
    FINISHED = "Finished"
    LATE = "Late"
    NO_SHOW = "NoShow"
    NOT_STARTED = "NotStarted"
    ABSENT = "Absent"
    HOLIDAY = "Holiday"
    DAY_OFF = "DayOff"


STATUS_PRIORITY: dict[TodayStatus, int] = {
    status: index
    for index, status in enumerate(
        (
            TodayStatus.LATE,
            TodayStatus.NO_SHOW,
            TodayStatus.WORKING,
            TodayStatus.ON_LUNCH,
            TodayStatus.NOT_STARTED,
            TodayStatus.FINISHED,
            TodayStatus.ABSENT,
            TodayStatus.HOLIDAY,
            TodayStatus.DAY_OFF,
        )
    )
}

EXPECTED_STATUSES = frozenset(
    {
        TodayStatus.WORKING,
        TodayStatus.ON_LUNCH,
        TodayStatus.FINISHED,
        TodayStatus.LATE,
        TodayStatus.NO_SHOW,
        TodayStatus.NOT_STARTED,
    }
)

WITHOUT_EXPECTED_START = frozenset({TodayStatus.DAY_OFF, TodayStatus.HOLIDAY, TodayStatus.ABSENT})
