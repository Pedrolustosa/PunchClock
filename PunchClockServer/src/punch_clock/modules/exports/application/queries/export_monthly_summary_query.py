from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)


@dataclass(frozen=True, slots=True)
class ExportMonthlySummaryQuery:
    actor_id: UUID
    report: MonthlySummaryQuery
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
