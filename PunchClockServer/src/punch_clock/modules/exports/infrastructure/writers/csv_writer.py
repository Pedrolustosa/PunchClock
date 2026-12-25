import csv
import io
from collections.abc import Sequence
from datetime import date

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    CellValue,
    ExportColumn,
    ExportDocument,
)
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.formatters import (
    decimal_hours,
    format_date,
    format_decimal,
    protect_formula,
)
from punch_clock.modules.exports.infrastructure.writers.cell_text import (
    header_label,
    unit_label,
)

BOM = "\ufeff"
DELIMITERS: dict[ExportLang, str] = {ExportLang.PT: ";", ExportLang.EN: ","}


def csv_cell(kind: ColumnKind, value: CellValue, lang: ExportLang) -> str:
    if value is None:
        return ""
    if kind == ColumnKind.DURATION and isinstance(value, int):
        return format_decimal(decimal_hours(value), lang)
    if kind == ColumnKind.DATE and isinstance(value, date):
        return format_date(value, lang)
    if kind == ColumnKind.INTEGER:
        return str(value)
    return protect_formula(str(value))


def csv_row(
    columns: Sequence[ExportColumn], values: Sequence[CellValue], lang: ExportLang
) -> list[str]:
    return [
        csv_cell(column.kind, value, lang) for column, value in zip(columns, values, strict=True)
    ]


class CsvWriter:
    content_type = "text/csv; charset=utf-8"
    extension = "csv"

    def write(self, document: ExportDocument, lang: ExportLang) -> bytes:
        buffer = io.StringIO()
        writer = csv.writer(
            buffer,
            delimiter=DELIMITERS[lang],
            quotechar='"',
            doublequote=True,
            lineterminator="\r\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writerow([protect_formula(document.title)])
        for name, value in document.metadata:
            writer.writerow([protect_formula(name), protect_formula(value)])
        for table in document.tables:
            writer.writerow([])
            writer.writerow([protect_formula(header_label(column)) for column in table.columns])
            for row in table.rows:
                writer.writerow(csv_row(table.columns, row, lang))
            if table.totals is not None:
                writer.writerow(csv_row(table.columns, table.totals, lang))
            if table.summary:
                writer.writerow([])
                for item in table.summary:
                    writer.writerow(
                        [
                            protect_formula(unit_label(item.label, item.kind)),
                            csv_cell(item.kind, item.value, lang),
                        ]
                    )
        if document.notes:
            writer.writerow([])
            for note in document.notes:
                writer.writerow([protect_formula(note)])
        return f"{BOM}{buffer.getvalue()}".encode()
