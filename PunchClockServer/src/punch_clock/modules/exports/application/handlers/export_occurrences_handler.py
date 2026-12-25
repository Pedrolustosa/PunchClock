from zoneinfo import ZoneInfo

from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.export_finisher import (
    ExportFinisher,
    filter_details,
    local_now,
)
from punch_clock.modules.exports.application.ports.occurrences_source import OccurrencesSource
from punch_clock.modules.exports.application.queries.export_occurrences_query import (
    ExportOccurrencesQuery,
)
from punch_clock.modules.exports.domain.document_builders import build_occurrences_document
from punch_clock.modules.exports.domain.exceptions import ExportTooLargeError
from punch_clock.modules.exports.domain.export_kind import ExportKind
from punch_clock.modules.exports.domain.file_names import occurrences_file_name
from punch_clock.modules.exports.domain.report_filters_summary import ReportFilterSummary
from punch_clock.modules.reports.application.queries.occurrences_query import (
    OccurrencesQuery,
)
from punch_clock.modules.reports.domain.occurrences import OccurrenceType
from punch_clock.shared.clock import Clock

MAX_EXPORT_ROWS = 10_000


class ExportOccurrencesHandler:
    def __init__(
        self,
        occurrences: OccurrencesSource,
        clock: Clock,
        time_zone: ZoneInfo,
        finisher: ExportFinisher,
    ) -> None:
        self._occurrences = occurrences
        self._clock = clock
        self._time_zone = time_zone
        self._finisher = finisher

    async def handle(self, query: ExportOccurrencesQuery) -> ExportedFile:
        collected = await self._occurrences.collect(
            OccurrencesQuery(
                date_from=query.date_from,
                date_to=query.date_to,
                types=query.types,
                filters=query.filters,
                actor=query.actor,
            )
        )
        if collected.total > MAX_EXPORT_ROWS:
            raise ExportTooLargeError(MAX_EXPORT_ROWS)

        filters = query.filters
        types = [str(kind) for kind in query.types]
        document = build_occurrences_document(
            query.lang,
            query.date_from,
            query.date_to,
            collected.items(),
            {str(kind): count for kind, count in collected.summary.items()},
            ReportFilterSummary(
                status=str(filters.status),
                department=filters.department,
                search=filters.search,
                types=types,
                all_types=[str(kind) for kind in OccurrenceType],
            ),
            local_now(self._clock, self._time_zone),
        )
        return await self._finisher.finish(
            document,
            ExportKind.OCCURRENCES,
            query.format,
            query.lang,
            lambda extension: occurrences_file_name(
                query.lang, query.date_from, query.date_to, extension
            ),
            query.actor.user_id,
            {
                "dateFrom": query.date_from,
                "dateTo": query.date_to,
                **filter_details(filters),
                "types": types,
            },
        )
