import csv
import io
from datetime import date, datetime

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    ExportColumn,
    ExportDocument,
    ExportTable,
)
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.infrastructure.writers.csv_writer import CsvWriter
from punch_clock.modules.exports.infrastructure.writers.pdf_writer import PdfWriter
from punch_clock.modules.exports.infrastructure.writers.xlsx_writer import XlsxWriter
from tests.modules.exports.helpers import sample_document

TRICKY_NAME = 'Silva; "Zé"\nJúnior, Jr'


def tricky_document() -> ExportDocument:
    return ExportDocument(
        title="Relatório",
        metadata=[],
        tables=[
            ExportTable(
                sheet_name="Dados",
                columns=[
                    ExportColumn("employee", "Funcionário", ColumnKind.TEXT),
                    ExportColumn("worked", "Trabalhado", ColumnKind.DURATION),
                ],
                rows=[[TRICKY_NAME, 29100], ["=1+1", -900], ["@SUM(A1)", None]],
            )
        ],
    )


def read_csv(content: bytes, delimiter: str) -> list[list[str]]:
    return list(
        csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), delimiter=delimiter)
    )


def test_csv_starts_with_bom_and_uses_crlf() -> None:
    content = CsvWriter().write(sample_document(), ExportLang.PT)

    assert content.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in content
    assert b"\n" not in content.replace(b"\r\n", b"")


def test_csv_in_portuguese_uses_semicolon_and_decimal_comma() -> None:
    rows = read_csv(CsvWriter().write(sample_document(), ExportLang.PT), ";")

    header = rows.index(
        ["Funcionário", "Data", "Entrada", "Trabalhado (h)", "Saldo (h)", "Faltas", "Situação"]
    )
    assert rows[header + 1] == ["Funcionário 000", "02/11/2026", "08:00", "8,08", "-0,25", "0", ""]
    assert ["Extras (h)", "0,58"] in rows
    assert rows[0] == ["Resumo mensal da equipe"]


def test_csv_in_english_uses_comma_and_decimal_point() -> None:
    content = CsvWriter().write(sample_document(), ExportLang.EN)
    rows = read_csv(content, ",")

    assert ["Funcionário 001", "2026-11-02", "08:00", "8.08", "-0.25", "1", ""] in rows
    assert b";" not in content


@pytest.mark.parametrize(("lang", "delimiter"), [(ExportLang.PT, ";"), (ExportLang.EN, ",")])
def test_csv_escapes_delimiters_quotes_and_line_breaks(lang: ExportLang, delimiter: str) -> None:
    content = CsvWriter().write(tricky_document(), lang)
    rows = read_csv(content, delimiter)

    assert [TRICKY_NAME, "8,08" if lang == ExportLang.PT else "8.08"] in rows
    assert '"Silva; ""Zé""\nJúnior, Jr"'.encode() in content


def test_csv_protects_formulas_but_not_numbers() -> None:
    rows = read_csv(CsvWriter().write(tricky_document(), ExportLang.PT), ";")

    assert ["'=1+1", "-0,25"] in rows
    assert ["'@SUM(A1)", ""] in rows


def test_csv_protects_metadata_values() -> None:
    rows = read_csv(CsvWriter().write(sample_document(), ExportLang.PT), ";")

    assert ["Funcionário", '\'=HYPERLINK("x")'] in rows


def load_sheet(content: bytes):
    workbook = load_workbook(io.BytesIO(content))
    return workbook, workbook.worksheets[0]


def header_row(sheet, first: str) -> int:
    return next(row[0].row for row in sheet.iter_rows() if row[0].value == first)


def test_xlsx_sheet_name_is_valid() -> None:
    workbook, sheet = load_sheet(XlsxWriter().write(sample_document(), ExportLang.PT))

    assert len(workbook.sheetnames) == 1
    assert len(sheet.title) <= 31
    assert not set(sheet.title) & set("[]:*?/\\")
    assert sheet.title.startswith("Resumo nov2026")


def test_xlsx_headers_formats_and_panes() -> None:
    _, sheet = load_sheet(XlsxWriter().write(sample_document(rows=4), ExportLang.PT))
    header = header_row(sheet, "Funcionário 000") - 1

    assert [cell.value for cell in sheet[header]] == [
        "Funcionário",
        "Data",
        "Entrada",
        "Trabalhado (h)",
        "Saldo (h)",
        "Faltas",
        "Situação",
    ]
    assert all(cell.font.bold for cell in sheet[header])
    assert sheet.freeze_panes == f"A{header + 1}"
    assert sheet.auto_filter.ref == f"A{header}:G{header + 4}"

    first = sheet[header + 1]
    assert first[3].value == pytest.approx(8.0833, abs=1e-4)
    assert first[3].data_type == "n"
    assert first[3].number_format == "0.00;[Red]-0.00"
    assert first[4].value == pytest.approx(-0.25)
    assert isinstance(first[1].value, datetime)
    assert first[1].value.date() == date(2026, 11, 2)
    assert first[1].number_format == "dd/mm/yyyy"
    assert first[2].value == "08:00"
    assert first[2].data_type == "s"
    assert first[5].value == 0
    assert first[5].data_type == "n"


def test_xlsx_uses_english_date_format() -> None:
    _, sheet = load_sheet(XlsxWriter().write(sample_document(), ExportLang.EN))
    first = sheet[header_row(sheet, "Funcionário 000")]

    assert first[1].number_format == "yyyy-mm-dd"


def test_xlsx_totals_are_bold_and_summable() -> None:
    _, sheet = load_sheet(XlsxWriter().write(sample_document(rows=4), ExportLang.PT))
    first = header_row(sheet, "Funcionário 000")
    totals = sheet[first + 4]

    assert totals[0].value == "Total"
    assert all(cell.font.bold for cell in totals)
    worked = sum(sheet.cell(row=row, column=4).value for row in range(first, first + 4))
    assert worked == pytest.approx(totals[3].value)


def test_xlsx_writes_formulas_as_text() -> None:
    _, sheet = load_sheet(XlsxWriter().write(tricky_document(), ExportLang.PT))
    cells = {cell.value: cell for row in sheet.iter_rows() for cell in row if cell.value}

    formula = cells["'=1+1"]
    assert formula.data_type == "s"
    assert cells["'@SUM(A1)"].data_type == "s"
    assert not any(
        isinstance(cell.value, str) and cell.value.startswith("=")
        for row in sheet.iter_rows()
        for cell in row
    )
    assert cells[TRICKY_NAME].data_type == "s"


def test_xlsx_protects_metadata() -> None:
    _, sheet = load_sheet(XlsxWriter().write(sample_document(), ExportLang.PT))

    assert sheet["B3"].value == '\'=HYPERLINK("x")'
    assert sheet["B3"].data_type == "s"


def pdf_pages(content: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]


def test_pdf_has_title_metadata_columns_and_page_numbers() -> None:
    content = PdfWriter().write(sample_document(), ExportLang.PT)
    pages = pdf_pages(content)

    assert content.startswith(b"%PDF")
    text = "\n".join(pages)
    assert "Resumo mensal da equipe" in text
    assert "Funcionário 000" in text
    assert "Trabalhado" in text
    assert "8h 05min" in text
    assert "-0h 15min" in text
    assert "Página 1 de 1" in text
    assert "Situação" in text


def test_pdf_page_is_a4_landscape() -> None:
    page = PdfReader(io.BytesIO(PdfWriter().write(sample_document(), ExportLang.EN))).pages[0]

    assert float(page.mediabox.width) == pytest.approx(841.89, abs=1)
    assert float(page.mediabox.height) == pytest.approx(595.28, abs=1)


def test_pdf_repeats_table_header_on_every_page() -> None:
    pages = pdf_pages(PdfWriter().write(sample_document(rows=200), ExportLang.EN))

    assert len(pages) > 1
    for number, text in enumerate(pages, start=1):
        assert "Trabalhado" in text
        assert f"Page {number} of {len(pages)}" in text
    assert "Funcionário 199" in "\n".join(pages)
    assert "Funcionário 000" in pages[0]


def test_pdf_signature_lines_only_when_requested() -> None:
    with_signatures = "\n".join(
        pdf_pages(PdfWriter().write(sample_document(signature_lines=True), ExportLang.PT))
    )
    without = "\n".join(pdf_pages(PdfWriter().write(sample_document(), ExportLang.PT)))

    for word in ("Responsável", "Data"):
        assert word in with_signatures
    assert "Responsável" not in without


def test_pdf_wraps_long_text_and_keeps_accents() -> None:
    document = tricky_document()
    long_name = "Conceição Araújo " * 6
    document.tables[0].rows.append([long_name.strip(), 60])
    text = "\n".join(pdf_pages(PdfWriter().write(document, ExportLang.PT)))

    assert "Conceição Araújo" in text
    assert "Júnior" in text
    assert "=1+1" in text
