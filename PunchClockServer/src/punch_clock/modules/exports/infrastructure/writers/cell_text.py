from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import ExportColumn

HOURS_UNIT = " (h)"


def unit_label(text: str, kind: ColumnKind) -> str:
    return f"{text}{HOURS_UNIT}" if kind == ColumnKind.DURATION else text


def header_label(column: ExportColumn) -> str:
    return unit_label(column.label, column.kind)
