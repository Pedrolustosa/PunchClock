from enum import StrEnum


class ExportKind(StrEnum):
    TIMESHEET = "Timesheet"
    MONTHLY_SUMMARY = "MonthlySummary"
    OCCURRENCES = "Occurrences"
    HOUR_BANK_BALANCES = "HourBankBalances"
