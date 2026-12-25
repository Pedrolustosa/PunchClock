import io
import re
from collections.abc import Sequence
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    CellValue,
    ExportDocument,
    ExportTable,
)
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.formatters import exact_hours, protect_formula
from punch_clock.modules.exports.infrastructure.writers.cell_text import (
    header_label,
    unit_label,
)

DURATION_FORMAT = "0.00;[Red]-0.00"
TEXT_FORMAT = "@"
DATE_FORMATS: dict[ExportLang, str] = {ExportLang.PT: "dd/mm/yyyy", ExportLang.EN: "yyyy-mm-dd"}
INVALID_SHEET_CHARACTERS = re.compile(r"[\[\]:*?/\\]")
MAX_SHEET_NAME = 31
FALLBACK_SHEET_NAME = "Sheet"
HEADER_FILL = PatternFill(fill_type="solid", start_color="E2E8F0", end_color="E2E8F0")
BOLD = Font(bold=True)
TITLE_FONT = Font(bold=True, size=14)
MIN_WIDTH = 8
MAX_WIDTH = 45
DATE_WIDTH = 12


def sheet_name(name: str, used: set[str]) -> str:
    base = INVALID_SHEET_CHARACTERS.sub("", name).strip().strip("'")[:MAX_SHEET_NAME]
    base = base or FALLBACK_SHEET_NAME
    candidate = base
    counter = 2
    while candidate.casefold() in used:
        suffix = f" ({counter})"
        candidate = f"{base[: MAX_SHEET_NAME - len(suffix)]}{suffix}"
        counter += 1
    used.add(candidate.casefold())
    return candidate


def set_text(cell: Cell, text: str) -> None:
    cell.value = protect_formula(text)
    cell.data_type = "s"
    cell.number_format = TEXT_FORMAT


def set_value(cell: Cell, kind: ColumnKind, value: CellValue, lang: ExportLang) -> None:
    if value is None:
        return
    if kind == ColumnKind.DURATION and isinstance(value, int):
        cell.value = exact_hours(value)
        cell.number_format = DURATION_FORMAT
    elif kind == ColumnKind.DATE and isinstance(value, date):
        cell.value = value
        cell.number_format = DATE_FORMATS[lang]
    elif kind == ColumnKind.INTEGER and isinstance(value, int):
        cell.value = value
    else:
        set_text(cell, str(value))


def display_width(kind: ColumnKind, value: CellValue) -> int:
    if value is None:
        return 0
    if kind == ColumnKind.DATE:
        return DATE_WIDTH
    if kind == ColumnKind.DURATION:
        return 8
    return len(str(value))


class XlsxWriter:
    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    extension = "xlsx"

    def write(self, document: ExportDocument, lang: ExportLang) -> bytes:
        workbook = Workbook()
        default_sheet = workbook.active
        if default_sheet is not None:
            workbook.remove(default_sheet)
        used: set[str] = set()
        for index, table in enumerate(document.tables):
            sheet = workbook.create_sheet(sheet_name(table.sheet_name, used))
            is_last = index == len(document.tables) - 1
            self._write_sheet(sheet, document, table, lang, is_last)
        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def _write_sheet(
        self,
        sheet: Worksheet,
        document: ExportDocument,
        table: ExportTable,
        lang: ExportLang,
        with_notes: bool,
    ) -> None:
        title = sheet.cell(row=1, column=1)
        set_text(title, document.title)
        title.font = TITLE_FONT
        row = 2
        for name, value in document.metadata:
            set_text(sheet.cell(row=row, column=1), name)
            sheet.cell(row=row, column=1).font = BOLD
            set_text(sheet.cell(row=row, column=2), value)
            row += 1

        header_row = row + 1
        for position, column in enumerate(table.columns, start=1):
            cell = sheet.cell(row=header_row, column=position)
            set_text(cell, header_label(column))
            cell.font = BOLD
            cell.fill = HEADER_FILL

        row = header_row
        for values in table.rows:
            row += 1
            self._write_row(sheet, row, table, values, lang)
        sheet.freeze_panes = sheet.cell(row=header_row + 1, column=1).coordinate
        last_column = get_column_letter(len(table.columns))
        sheet.auto_filter.ref = f"A{header_row}:{last_column}{row}"

        if table.totals is not None:
            row += 1
            self._write_row(sheet, row, table, table.totals, lang)
            for position in range(1, len(table.columns) + 1):
                sheet.cell(row=row, column=position).font = BOLD

        if table.summary:
            row += 1
            for item in table.summary:
                row += 1
                label_cell = sheet.cell(row=row, column=1)
                set_text(label_cell, unit_label(item.label, item.kind))
                label_cell.font = BOLD
                set_value(sheet.cell(row=row, column=2), item.kind, item.value, lang)

        if with_notes and document.notes:
            row += 1
            for note in document.notes:
                row += 1
                set_text(sheet.cell(row=row, column=1), note)

        self._fit_columns(sheet, table)

    def _write_row(
        self,
        sheet: Worksheet,
        row: int,
        table: ExportTable,
        values: Sequence[CellValue],
        lang: ExportLang,
    ) -> None:
        for position, (column, value) in enumerate(
            zip(table.columns, values, strict=True), start=1
        ):
            set_value(sheet.cell(row=row, column=position), column.kind, value, lang)

    def _fit_columns(self, sheet: Worksheet, table: ExportTable) -> None:
        rows = [*table.rows, *([table.totals] if table.totals is not None else [])]
        for position, column in enumerate(table.columns, start=1):
            widest = max(
                [len(header_label(column))]
                + [display_width(column.kind, values[position - 1]) for values in rows]
            )
            width = min(max(widest + 2, MIN_WIDTH), MAX_WIDTH)
            sheet.column_dimensions[get_column_letter(position)].width = width
