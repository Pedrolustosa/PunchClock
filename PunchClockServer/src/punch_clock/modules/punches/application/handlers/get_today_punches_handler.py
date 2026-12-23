from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.mappers import to_punch_dto
from punch_clock.modules.punches.application.ports.clock import Clock
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.punches.application.queries.get_today_punches_query import (
    GetTodayPunchesQuery,
)
from punch_clock.modules.punches.application.responses.today_punches_response import (
    TodayPunchesResponse,
)
from punch_clock.modules.punches.domain.punch_sequence import allowed_punch_types


class GetTodayPunchesHandler:
    def __init__(self, punches: PunchRepository, clock: Clock, time_zone: ZoneInfo) -> None:
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone

    async def handle(self, query: GetTodayPunchesQuery) -> TodayPunchesResponse:
        work_date = self._clock.now().astimezone(self._time_zone).date()
        punches = await self._punches.list_by_user_and_date(query.user_id, work_date)
        last = punches[-1].type if punches else None
        return TodayPunchesResponse(
            work_date=work_date,
            punches=[to_punch_dto(punch) for punch in punches],
            allowed_types=list(allowed_punch_types(last)),
        )
