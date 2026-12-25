from dataclasses import dataclass

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.queries.balances_query import BalancesQuery
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ExportBalancesQuery:
    actor: Actor
    report: BalancesQuery
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
