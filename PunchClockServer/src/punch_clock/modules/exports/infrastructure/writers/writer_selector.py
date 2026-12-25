from punch_clock.modules.exports.application.ports.document_writer import DocumentWriter
from punch_clock.modules.exports.domain.export_format import ExportFormat
from punch_clock.modules.exports.infrastructure.writers.csv_writer import CsvWriter
from punch_clock.modules.exports.infrastructure.writers.pdf_writer import PdfWriter
from punch_clock.modules.exports.infrastructure.writers.xlsx_writer import XlsxWriter


class DocumentWriterSelector:
    def __init__(self) -> None:
        self._writers: dict[ExportFormat, DocumentWriter] = {
            ExportFormat.PDF: PdfWriter(),
            ExportFormat.XLSX: XlsxWriter(),
            ExportFormat.CSV: CsvWriter(),
        }

    def for_format(self, export_format: ExportFormat) -> DocumentWriter:
        return self._writers[export_format]
