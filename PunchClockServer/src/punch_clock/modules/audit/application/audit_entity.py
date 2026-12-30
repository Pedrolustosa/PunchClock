from enum import StrEnum


class AuditEntity(StrEnum):
    AUTH = "Auth"
    EMPLOYEE = "Employee"
    ROLE = "Role"
    SCHEDULE = "Schedule"
    ADJUSTMENT = "Adjustment"
    ABSENCE = "Absence"
    HOLIDAY = "Holiday"
    HOUR_BANK_ENTRY = "HourBankEntry"
    MONTH_CLOSURE = "MonthClosure"
    EXPORT = "Export"
    INCONSISTENCY = "Inconsistency"
    WORK_SITE = "WorkSite"
    GEOLOCATION = "Geolocation"
