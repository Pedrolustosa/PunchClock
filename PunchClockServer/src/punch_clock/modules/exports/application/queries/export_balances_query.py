from dataclasses import dataclass
from uuid import UUID

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery


@dataclass(frozen=True, slots=True)
class ExportBalancesQuery:
    actor_id: UUID
    report: BalancesQuery
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
