from collections.abc import Collection
from datetime import date, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.absences.application.ports.absence_repository import AbsenceRepository
from punch_clock.modules.holidays.application.holiday_marks import HolidayMarkSource
from punch_clock.modules.inconsistencies.application.day_builder import build_days
from punch_clock.modules.inconsistencies.application.ports.finding_input_reader import FindingInput
from punch_clock.modules.inconsistencies.domain.thresholds import REFERENCE_DAYS
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.application.schedule_provider import ScheduleProvider


class SqlFindingInputReader:
    def __init__(
        self,
        punches: PunchRepository,
        schedules: ScheduleRepository,
        absences: AbsenceRepository,
        holidays: HolidayMarkSource,
        time_zone: ZoneInfo,
    ) -> None:
        self._punches = punches
        self._schedules = schedules
        self._absences = absences
        self._holidays = holidays
        self._time_zone = time_zone

    async def read(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> FindingInput:
        if not user_ids:
            return FindingInput()
        start = date_from - timedelta(days=REFERENCE_DAYS)
        punches = await self._punches.list_by_users_and_period(user_ids, start, date_to)
        schedules = await ScheduleProvider(self._schedules).schedules_for_range(
            user_ids, start, date_to
        )
        absences = await self._absences.list_overlapping_for_users(user_ids, start, date_to)
        holidays = {holiday.date for holiday in await self._holidays.list_between(start, date_to)}
        days = build_days(punches, schedules, absences, holidays, self._time_zone)
        return FindingInput(
            days=[day for day in days if day.work_date >= date_from],
            history=[day for day in days if day.work_date < date_from],
        )
