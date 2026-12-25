import io
from collections.abc import Sequence
from datetime import date
from functools import partial
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from punch_clock.modules.exports.domain.column_kind import ColumnKind
from punch_clock.modules.exports.domain.export_document import (
    CellValue,
    ExportColumn,
    ExportDocument,
    ExportTable,
)
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.formatters import (
    format_date,
    format_duration,
    to_latin1,
)
from punch_clock.modules.exports.domain.labels import label
from punch_clock.modules.exports.infrastructure.writers.numbered_canvas import NumberedCanvas

PAGE_SIZE = landscape(A4)
MARGIN = 12 * mm
CONTENT_WIDTH = PAGE_SIZE[0] - 2 * MARGIN
FONT = "Helvetica"
BOLD_FONT = "Helvetica-Bold"
HEADER_BACKGROUND = colors.HexColor("#E2E8F0")
ZEBRA_BACKGROUND = colors.HexColor("#F8FAFC")
TOTALS_BACKGROUND = colors.HexColor("#CBD5E1")
GRID_COLOR = colors.HexColor("#94A3B8")
MIN_WEIGHT = 5
MAX_WEIGHT = 30
NUMERIC_KINDS = {ColumnKind.DURATION, ColumnKind.INTEGER}

TITLE_STYLE = ParagraphStyle("title", fontName=BOLD_FONT, fontSize=14, leading=18, spaceAfter=6)
META_STYLE = ParagraphStyle("meta", fontName=FONT, fontSize=9, leading=12)
NOTE_STYLE = ParagraphStyle("note", fontName=FONT, fontSize=8, leading=11)
CELL_STYLE = ParagraphStyle("cell", fontName=FONT, fontSize=8, leading=10)
NUMBER_STYLE = ParagraphStyle("number", parent=CELL_STYLE, alignment=TA_RIGHT)
HEADER_STYLE = ParagraphStyle("header", parent=CELL_STYLE, fontName=BOLD_FONT)
BOLD_CELL_STYLE = ParagraphStyle("boldCell", parent=CELL_STYLE, fontName=BOLD_FONT)
BOLD_NUMBER_STYLE = ParagraphStyle("boldNumber", parent=NUMBER_STYLE, fontName=BOLD_FONT)
SIGNATURE_STYLE = ParagraphStyle("signature", parent=META_STYLE, alignment=1)


def markup(text: str) -> str:
    return escape(to_latin1(text))


def pdf_text(kind: ColumnKind, value: CellValue, lang: ExportLang, signed: bool) -> str:
    if value is None:
        return ""
    if kind == ColumnKind.DURATION and isinstance(value, int):
        return format_duration(value, signed=signed)
    if kind == ColumnKind.DATE and isinstance(value, date):
        return format_date(value, lang)
    return str(value)


def column_widths(columns: Sequence[ExportColumn], rows: Sequence[Sequence[str]]) -> list[float]:
    weights = [
        min(
            max(max([len(column.label), *(len(row[index]) for row in rows)]), MIN_WEIGHT),
            MAX_WEIGHT,
        )
        for index, column in enumerate(columns)
    ]
    total = sum(weights)
    return [CONTENT_WIDTH * weight / total for weight in weights]


class PdfWriter:
    content_type = "application/pdf"
    extension = "pdf"

    def write(self, document: ExportDocument, lang: ExportLang) -> bytes:
        buffer = io.BytesIO()
        template = SimpleDocTemplate(
            buffer,
            pagesize=PAGE_SIZE,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=MARGIN,
            bottomMargin=MARGIN + 4 * mm,
            title=to_latin1(document.title),
        )
        story: list[Flowable] = [Paragraph(markup(document.title), TITLE_STYLE)]
        story += [
            Paragraph(f"<b>{markup(name)}:</b> {markup(value)}", META_STYLE)
            for name, value in document.metadata
        ]
        for table in document.tables:
            story.append(Spacer(1, 5 * mm))
            story.append(self._table(table, lang))
            if table.summary:
                story.append(Spacer(1, 4 * mm))
                story.append(self._summary(table, lang))
        if document.notes:
            story.append(Spacer(1, 4 * mm))
            story += [Paragraph(markup(note), NOTE_STYLE) for note in document.notes]
        if document.signature_lines:
            story.append(self._signatures(lang))
        template.build(
            story,
            canvasmaker=partial(
                NumberedCanvas,
                page_label=lambda page, total: to_latin1(
                    label(lang, "page", page=page, total=total)
                ),
                footer_x=PAGE_SIZE[0] - MARGIN,
                footer_y=MARGIN / 2,
            ),
        )
        return buffer.getvalue()

    def _table(self, table: ExportTable, lang: ExportLang) -> Table:
        texts = [self._texts(table, values, lang) for values in table.rows]
        totals = self._texts(table, table.totals, lang) if table.totals is not None else None
        widths = column_widths(table.columns, [*texts, *([totals] if totals else [])])
        data = [[Paragraph(markup(column.label), HEADER_STYLE) for column in table.columns]]
        data += [self._cells(table, row, bold=False) for row in texts]
        if totals is not None:
            data.append(self._cells(table, totals, bold=True))
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BACKGROUND),
            ("LINEBELOW", (0, 0), (-1, 0), 0.75, GRID_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("BOX", (0, 0), (-1, -1), 0.5, GRID_COLOR),
        ]
        if texts:
            style.append(
                ("ROWBACKGROUNDS", (0, 1), (-1, len(texts)), [colors.white, ZEBRA_BACKGROUND])
            )
        if totals is not None:
            style += [
                ("BACKGROUND", (0, -1), (-1, -1), TOTALS_BACKGROUND),
                ("LINEABOVE", (0, -1), (-1, -1), 0.75, GRID_COLOR),
            ]
        return Table(data, colWidths=widths, repeatRows=1, style=TableStyle(style))

    def _texts(
        self, table: ExportTable, values: Sequence[CellValue], lang: ExportLang
    ) -> list[str]:
        return [
            pdf_text(column.kind, value, lang, column.signed)
            for column, value in zip(table.columns, values, strict=True)
        ]

    def _cells(self, table: ExportTable, texts: Sequence[str], bold: bool) -> list[Paragraph]:
        cells: list[Paragraph] = []
        for column, text in zip(table.columns, texts, strict=True):
            numeric = column.kind in NUMERIC_KINDS
            if bold:
                style = BOLD_NUMBER_STYLE if numeric else BOLD_CELL_STYLE
            else:
                style = NUMBER_STYLE if numeric else CELL_STYLE
            cells.append(Paragraph(markup(text), style))
        return cells

    def _summary(self, table: ExportTable, lang: ExportLang) -> Table:
        data = [
            [
                Paragraph(markup(item.label), BOLD_CELL_STYLE),
                Paragraph(markup(pdf_text(item.kind, item.value, lang, item.signed)), NUMBER_STYLE),
            ]
            for item in table.summary
        ]
        return Table(
            data,
            colWidths=[60 * mm, 30 * mm],
            hAlign="LEFT",
            style=TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 0.5, GRID_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.25, GRID_COLOR),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ZEBRA_BACKGROUND]),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            ),
        )

    def _signatures(self, lang: ExportLang) -> KeepTogether:
        names = ["signature.employee", "signature.manager", "signature.date"]
        widths = [95 * mm, 15 * mm, 95 * mm, 15 * mm, 50 * mm]
        cells: list[Paragraph | str] = []
        for index, key in enumerate(names):
            if index:
                cells.append("")
            cells.append(Paragraph(markup(label(lang, key)), SIGNATURE_STYLE))
        lines = Table(
            [cells],
            colWidths=widths,
            hAlign="LEFT",
            style=TableStyle(
                [
                    ("LINEABOVE", (0, 0), (0, 0), 0.75, colors.black),
                    ("LINEABOVE", (2, 0), (2, 0), 0.75, colors.black),
                    ("LINEABOVE", (4, 0), (4, 0), 0.75, colors.black),
                ]
            ),
        )
        return KeepTogether([Spacer(1, 20 * mm), lines])
