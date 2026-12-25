from enum import StrEnum


class ExportFormat(StrEnum):
    PDF = "pdf"
    XLSX = "xlsx"
    CSV = "csv"


class ExportLang(StrEnum):
    PT = "pt"
    EN = "en"
