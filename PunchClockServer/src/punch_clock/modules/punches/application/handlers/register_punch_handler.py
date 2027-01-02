from datetime import UTC
from uuid import uuid4
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.commands.register_punch_command import (
    RegisterPunchCommand,
)
from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.application.mappers import to_punch_dto
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.punches.domain.exceptions import (
    InactiveUserPunchError,
    InvalidPunchSequenceError,
    WorkdayCompleteError,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_sequence import allowed_punch_types
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.shared.clock import Clock
from punch_clock.shared.geolocation import NOT_COLLECTED, LocationSummary, PunchLocationPolicy
from punch_clock.shared.unit_of_work import UnitOfWork


class RegisterPunchHandler:
    def __init__(
        self,
        users: UserRepository,
        punches: PunchRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        unit_of_work: UnitOfWork,
        locations: PunchLocationPolicy | None = None,
    ) -> None:
        self._users = users
        self._punches = punches
        self._clock = clock
        self._time_zone = time_zone
        self._unit_of_work = unit_of_work
        self._locations = locations

    async def handle(self, command: RegisterPunchCommand) -> PunchDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None or not user.is_active:
            raise InactiveUserPunchError()

        punched_at = self._clock.now().astimezone(UTC)
        work_date = punched_at.astimezone(self._time_zone).date()

        existing = await self._punches.list_by_user_and_date(command.user_id, work_date)
        last = existing[-1].type if existing else None
        allowed = allowed_punch_types(last)
        if command.type not in allowed:
            if not allowed:
                raise WorkdayCompleteError(command.type)
            raise InvalidPunchSequenceError(command.type, allowed)

        outcome = (
            await self._locations.evaluate(command.user_id, command.location)
            if self._locations is not None
            else NOT_COLLECTED
        )
        punch = Punch(
            id=uuid4(),
            user_id=command.user_id,
            type=command.type,
            punched_at=punched_at,
            work_date=work_date,
        )
        await self._punches.add(punch)
        if self._locations is not None:
            await self._locations.attach(punch.id, punch.user_id, punch.work_date, outcome)
        await self._unit_of_work.commit()
        return to_punch_dto(punch, LocationSummary(outcome.status, outcome.site_name))
