from enum import StrEnum


class PunchType(StrEnum):
    ENTRY = "Entry"
    LUNCH_START = "LunchStart"
    LUNCH_END = "LunchEnd"
    EXIT = "Exit"
