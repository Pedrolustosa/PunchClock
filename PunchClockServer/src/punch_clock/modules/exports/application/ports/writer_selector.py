from typing import Protocol

from punch_clock.modules.exports.application.ports.document_writer import DocumentWriter
from punch_clock.modules.exports.domain.export_format import ExportFormat


class WriterSelector(Protocol):
    def for_format(self, export_format: ExportFormat) -> DocumentWriter: ...
