from punch_clock.modules.schedules.application.commands.upsert_schedule_command import (
    UpsertScheduleCommand,
)
from punch_clock.modules.schedules.application.dtos.schedule_dto import ScheduleDto
from punch_clock.modules.schedules.application.mappers import to_schedule_dto
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class UpsertScheduleHandler:
    def __init__(
        self,
        users: UserRepository,
        schedules: ScheduleRepository,
        clock: Clock,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._users = users
        self._schedules = schedules
        self._clock = clock
        self._unit_of_work = unit_of_work

    async def handle(self, command: UpsertScheduleCommand) -> ScheduleDto:
        if await self._users.get_by_id(command.user_id) is None:
            raise UserNotFoundError()

        schedule = WorkSchedule(
            user_id=command.user_id,
            start_time=command.start_time,
            end_time=command.end_time,
            lunch_minutes=command.lunch_minutes,
            tolerance_minutes=command.tolerance_minutes,
            work_days=frozenset(command.work_days),
            updated_at=self._clock.now(),
        )
        await self._schedules.save(schedule)
        await self._unit_of_work.commit()
        return to_schedule_dto(schedule, is_default=False)
