from zoneinfo import ZoneInfo

from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.export_finisher import (
    ExportFinisher,
    filter_details,
    local_now,
)
from punch_clock.modules.exports.application.ports.balances_source import BalancesSource
from punch_clock.modules.exports.application.queries.export_balances_query import (
    ExportBalancesQuery,
)
from punch_clock.modules.exports.domain.document_builders import build_balances_document
from punch_clock.modules.exports.domain.export_kind import ExportKind
from punch_clock.modules.exports.domain.file_names import balances_file_name
from punch_clock.modules.exports.domain.report_filters_summary import ReportFilterSummary
from punch_clock.shared.clock import Clock


class ExportBalancesHandler:
    def __init__(
        self,
        reports: BalancesSource,
        clock: Clock,
        time_zone: ZoneInfo,
        finisher: ExportFinisher,
    ) -> None:
        self._reports = reports
        self._clock = clock
        self._time_zone = time_zone
        self._finisher = finisher

    async def handle(self, query: ExportBalancesQuery) -> ExportedFile:
        report = await self._reports.handle(query.report)
        filters = query.report.filters
        now = local_now(self._clock, self._time_zone)
        document = build_balances_document(
            query.lang,
            report,
            ReportFilterSummary(
                status=str(filters.status), department=filters.department, search=filters.search
            ),
            now,
        )
        return await self._finisher.finish(
            document,
            ExportKind.HOUR_BANK_BALANCES,
            query.format,
            query.lang,
            lambda extension: balances_file_name(query.lang, now.date(), extension),
            query.actor.user_id,
            {
                **filter_details(filters),
            },
        )
