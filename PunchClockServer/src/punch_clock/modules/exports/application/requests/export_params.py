from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.shared.schemas import CamelModel


class ExportParams(CamelModel):
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
