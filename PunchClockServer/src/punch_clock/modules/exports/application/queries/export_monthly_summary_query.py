from dataclasses import dataclass

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.queries.monthly_summary_query import (
    MonthlySummaryQuery,
)
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ExportMonthlySummaryQuery:
    actor: Actor
    report: MonthlySummaryQuery
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
