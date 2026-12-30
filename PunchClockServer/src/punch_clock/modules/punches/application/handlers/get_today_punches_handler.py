from datetime import UTC
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.mappers import to_day_summary_dto, to_punch_dto
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.punches.application.queries.get_today_punches_query import (
    GetTodayPunchesQuery,
)
from punch_clock.modules.punches.application.responses.today_punches_response import (
    TodayPunchesResponse,
)
from punch_clock.modules.punches.domain.day_summary import summarize_day
from punch_clock.modules.punches.domain.punch_sequence import allowed_punch_types
from punch_clock.shared.clock import Clock
from punch_clock.shared.geolocation import PunchLocationReader


class GetTodayPunchesHandler:
    def __init__(
        self,
        punches: PunchRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        locations: PunchLocationReader | None = None,
    ) -> None:
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone
        self._locations = locations

    async def handle(self, query: GetTodayPunchesQuery) -> TodayPunchesResponse:
        now = self._clock.now().astimezone(UTC)
        work_date = now.astimezone(self._time_zone).date()
        punches = await self._punches.list_by_user_and_date(query.user_id, work_date)
        last = punches[-1].type if punches else None
        summaries = (
            await self._locations.get_for_punches([punch.id for punch in punches])
            if self._locations is not None and punches
            else {}
        )
        return TodayPunchesResponse(
            work_date=work_date,
            server_time=now,
            punches=[to_punch_dto(punch, summaries.get(punch.id)) for punch in punches],
            allowed_types=list(allowed_punch_types(last)),
            summary=to_day_summary_dto(summarize_day(punches, now)),
        )
