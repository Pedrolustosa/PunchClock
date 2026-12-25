from zoneinfo import ZoneInfo

from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.modules.exports.application.export_finisher import ExportFinisher, local_now
from punch_clock.modules.exports.application.ports.timesheet_source import TimesheetSource
from punch_clock.modules.exports.application.queries.export_timesheet_query import (
    ExportTimesheetQuery,
)
from punch_clock.modules.exports.domain.document_builders import build_timesheet_document
from punch_clock.modules.exports.domain.export_kind import ExportKind
from punch_clock.modules.exports.domain.file_names import timesheet_file_name
from punch_clock.modules.reports.application.mappers import to_report_employee_dto
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import TeamAccess


class ExportTimesheetHandler:
    def __init__(
        self,
        timesheets: TimesheetSource,
        users: UserRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        finisher: ExportFinisher,
        team: TeamAccess,
    ) -> None:
        self._team = team
        self._timesheets = timesheets
        self._users = users
        self._clock = clock
        self._time_zone = time_zone
        self._finisher = finisher

    async def handle(self, query: ExportTimesheetQuery) -> ExportedFile:
        if query.user_id != query.actor.user_id:
            await self._team.ensure_can_access(query.actor, query.user_id)
        view = await self._timesheets.build_view(query.user_id, query.month)
        user = await self._users.get_by_id(query.user_id)
        if user is None:
            raise UserNotFoundError()

        now = local_now(self._clock, self._time_zone)
        month = view.timesheet.month
        document = build_timesheet_document(
            query.lang,
            to_report_employee_dto(user),
            view.timesheet,
            view.schedule,
            self._time_zone,
            now,
            partial=month == f"{now:%Y-%m}",
        )
        return await self._finisher.finish(
            document,
            ExportKind.TIMESHEET,
            query.format,
            query.lang,
            lambda extension: timesheet_file_name(query.lang, user.full_name, month, extension),
            query.actor.user_id,
            {"month": month},
            subject_user_id=user.id,
        )
