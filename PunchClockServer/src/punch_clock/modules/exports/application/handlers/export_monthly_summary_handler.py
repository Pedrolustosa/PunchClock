from zoneinfo import ZoneInfo

from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.export_finisher import (
    ExportFinisher,
    filter_details,
    local_now,
)
from punch_clock.modules.exports.application.ports.monthly_summary_source import (
    MonthlySummarySource,
)
from punch_clock.modules.exports.application.queries.export_monthly_summary_query import (
    ExportMonthlySummaryQuery,
)
from punch_clock.modules.exports.domain.document_builders import (
    build_monthly_summary_document,
)
from punch_clock.modules.exports.domain.export_kind import ExportKind
from punch_clock.modules.exports.domain.file_names import monthly_summary_file_name
from punch_clock.modules.exports.domain.report_filters_summary import ReportFilterSummary
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosedMonthReader,
)
from punch_clock.shared.clock import Clock


class ExportMonthlySummaryHandler:
    def __init__(
        self,
        reports: MonthlySummarySource,
        closed_months: ClosedMonthReader,
        clock: Clock,
        time_zone: ZoneInfo,
        finisher: ExportFinisher,
    ) -> None:
        self._reports = reports
        self._closed_months = closed_months
        self._clock = clock
        self._time_zone = time_zone
        self._finisher = finisher

    async def handle(self, query: ExportMonthlySummaryQuery) -> ExportedFile:
        report = await self._reports.handle(query.report)
        closure = await self._closed_months.get_closure(report.month) if report.is_closed else None
        filters = query.report.filters
        now = local_now(self._clock, self._time_zone)
        document = build_monthly_summary_document(
            query.lang,
            report,
            ReportFilterSummary(
                status=str(filters.status), department=filters.department, search=filters.search
            ),
            closure.closed_at if closure else None,
            self._time_zone,
            now,
            partial=report.month == f"{now:%Y-%m}",
        )
        return await self._finisher.finish(
            document,
            ExportKind.MONTHLY_SUMMARY,
            query.format,
            query.lang,
            lambda extension: monthly_summary_file_name(query.lang, report.month, extension),
            query.actor.user_id,
            {
                "month": report.month,
                **filter_details(filters),
            },
        )
