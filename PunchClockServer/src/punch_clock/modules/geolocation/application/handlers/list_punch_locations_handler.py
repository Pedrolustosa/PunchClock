from datetime import UTC, date, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from punch_clock.modules.geolocation.application.mappers import to_punch_location_dto
from punch_clock.modules.geolocation.application.ports.punch_location_repository import (
    PunchLocationRepository,
)
from punch_clock.modules.geolocation.application.queries.list_punch_locations_query import (
    ListPunchLocationsQuery,
)
from punch_clock.modules.geolocation.application.requests.list_punch_locations_params import (
    MAX_PERIOD_DAYS,
)
from punch_clock.modules.geolocation.application.responses.paged_punch_locations_response import (
    PagedPunchLocationsResponse,
)
from punch_clock.modules.geolocation.domain.exceptions import InvalidLocationPeriodError
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import Actor, TeamAccess

DEFAULT_PERIOD_DAYS = 7


class ListPunchLocationsHandler:
    def __init__(
        self,
        locations: PunchLocationRepository,
        users: UserRepository,
        team: TeamAccess,
        clock: Clock,
        time_zone: ZoneInfo,
    ) -> None:
        self._locations = locations
        self._users = users
        self._team = team
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: ListPunchLocationsQuery) -> PagedPunchLocationsResponse:
        date_from, date_to = self._resolve_period(query.date_from, query.date_to)
        employees = await self._employees(query.actor, query)
        by_id = {user.id: user for user in employees}
        records, total = (
            await self._locations.search(
                list(by_id), date_from, date_to, query.status, query.page, query.page_size
            )
            if by_id
            else ([], 0)
        )
        return PagedPunchLocationsResponse(
            date_from=date_from,
            date_to=date_to,
            items=[
                to_punch_location_dto(
                    record, by_id[record.location.user_id].full_name, self._time_zone
                )
                for record in records
            ],
            page=query.page,
            page_size=query.page_size,
            total_items=total,
            total_pages=ceil(total / query.page_size),
        )

    def _resolve_period(self, date_from: date | None, date_to: date | None) -> tuple[date, date]:
        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        span = timedelta(days=DEFAULT_PERIOD_DAYS - 1)
        end = date_to or (min(date_from + span, today) if date_from else today)
        start = date_from or end - span
        if start > end:
            raise InvalidLocationPeriodError("'from' cannot be after 'to'.", field="from")
        if (end - start).days + 1 > MAX_PERIOD_DAYS:
            raise InvalidLocationPeriodError(f"The period cannot exceed {MAX_PERIOD_DAYS} days.")
        return start, end

    async def _employees(self, actor: Actor, query: ListPunchLocationsQuery) -> list[User]:
        if query.user_id is None:
            return await load_report_employees(
                self._users, EmployeeFilter(), await self._team.scope(actor)
            )
        await self._team.ensure_can_access(actor, query.user_id)
        employee = await self._users.get_by_id(query.user_id)
        return [employee] if employee else []
