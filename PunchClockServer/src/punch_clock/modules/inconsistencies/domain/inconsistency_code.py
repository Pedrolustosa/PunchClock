from enum import StrEnum


class InconsistencyCode(StrEnum):
    IDENTICAL_TIMES = "IdenticalTimes"
    ENTRY_TIME_OUTLIER = "EntryTimeOutlier"
    LUNCH_OUT_OF_RANGE = "LunchOutOfRange"
    LONG_DAY = "LongDay"
    QUICK_SUCCESSION = "QuickSuccession"
    PUNCH_DURING_ABSENCE = "PunchDuringAbsence"
    UNUSUAL_HOUR = "UnusualHour"
