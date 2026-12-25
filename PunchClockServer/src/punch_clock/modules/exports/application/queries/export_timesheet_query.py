from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang


@dataclass(frozen=True, slots=True)
class ExportTimesheetQuery:
    actor_id: UUID
    user_id: UUID
    month: str | None
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
