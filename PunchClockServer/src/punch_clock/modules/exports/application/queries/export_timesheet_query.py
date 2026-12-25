from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ExportTimesheetQuery:
    actor: Actor
    user_id: UUID
    month: str | None
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
