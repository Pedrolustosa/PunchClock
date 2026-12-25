from dataclasses import dataclass
from datetime import date

from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class ExportOccurrencesQuery:
    actor: Actor
    date_from: date
    date_to: date
    format: ExportFormat
    lang: ExportLang = ExportLang.PT
    types: tuple[OccurrenceType, ...] = ()
    filters: EmployeeFilter = EmployeeFilter()
