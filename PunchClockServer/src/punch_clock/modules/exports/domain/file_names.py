from datetime import date

from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.formatters import MAX_NAME_LENGTH, safe_file_part

FALLBACK_NAME = "employee"


def timesheet_file_name(lang: ExportLang, full_name: str, month: str, extension: str) -> str:
    name = safe_file_part(full_name, MAX_NAME_LENGTH) or FALLBACK_NAME
    prefix = "espelho-de-ponto" if lang == ExportLang.PT else "timesheet"
    return f"{prefix}_{name}_{month}.{extension}"


def monthly_summary_file_name(lang: ExportLang, month: str, extension: str) -> str:
    prefix = "resumo-mensal" if lang == ExportLang.PT else "monthly-summary"
    return f"{prefix}_{month}.{extension}"


def occurrences_file_name(lang: ExportLang, date_from: date, date_to: date, extension: str) -> str:
    if lang == ExportLang.PT:
        return f"ocorrencias_{date_from.isoformat()}_a_{date_to.isoformat()}.{extension}"
    return f"occurrences_{date_from.isoformat()}_to_{date_to.isoformat()}.{extension}"


def balances_file_name(lang: ExportLang, today: date, extension: str) -> str:
    prefix = "saldos-banco-de-horas" if lang == ExportLang.PT else "hour-bank-balances"
    return f"{prefix}_{today.isoformat()}.{extension}"
