from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.ports.writer_selector import WriterSelector
from punch_clock.modules.exports.domain.export_document import ExportDocument
from punch_clock.modules.exports.domain.export_format import ExportFormat, ExportLang
from punch_clock.modules.exports.domain.export_kind import ExportKind
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


def local_now(clock: Clock, time_zone: ZoneInfo) -> datetime:
    return clock.now().astimezone(UTC).astimezone(time_zone)


def filter_details(filters: EmployeeFilter) -> dict[str, Any]:
    return {
        "department": filters.department,
        "status": str(filters.status),
        "search": filters.search,
    }


class ExportFinisher:
    def __init__(
        self, writers: WriterSelector, audit: AuditLogger, unit_of_work: UnitOfWork
    ) -> None:
        self._writers = writers
        self._audit = audit
        self._unit_of_work = unit_of_work

    async def finish(
        self,
        document: ExportDocument,
        kind: ExportKind,
        export_format: ExportFormat,
        lang: ExportLang,
        file_name: Callable[[str], str],
        actor_id: UUID,
        parameters: dict[str, Any],
        subject_user_id: UUID | None = None,
    ) -> ExportedFile:
        writer = self._writers.for_format(export_format)
        content = writer.write(document, lang)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.EXPORT_GENERATED,
                kind.value,
                actor_id,
                subject_user_id,
                {
                    "kind": kind.value,
                    "format": export_format.value,
                    "lang": lang.value,
                    **parameters,
                    "rowCount": document.row_count,
                },
            )
        )
        await self._unit_of_work.commit()
        return ExportedFile(
            content=content,
            content_type=writer.content_type,
            file_name=file_name(writer.extension),
        )
