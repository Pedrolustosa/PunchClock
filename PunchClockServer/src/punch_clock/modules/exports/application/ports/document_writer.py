from typing import Protocol

from punch_clock.modules.exports.domain.export_document import ExportDocument
from punch_clock.modules.exports.domain.export_format import ExportLang


class DocumentWriter(Protocol):
    @property
    def content_type(self) -> str: ...

    @property
    def extension(self) -> str: ...

    def write(self, document: ExportDocument, lang: ExportLang) -> bytes: ...
