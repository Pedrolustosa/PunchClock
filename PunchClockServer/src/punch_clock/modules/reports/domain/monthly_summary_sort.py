from enum import StrEnum


class MonthlySummarySort(StrEnum):
    NAME = "name"
    EXPECTED = "expected"
    WORKED = "worked"
    BALANCE = "balance"
    OVERTIME = "overtime"
    DEFICIT = "deficit"
    LATE = "late"
    ABSENCES = "absences"
    INCOMPLETE = "incomplete"
