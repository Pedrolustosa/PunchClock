from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest

from punch_clock.modules.punches.application.commands.register_punch_command import (
    RegisterPunchCommand,
)
from punch_clock.modules.punches.application.handlers.register_punch_handler import (
    RegisterPunchHandler,
)
from punch_clock.modules.punches.domain.exceptions import (
    InactiveUserPunchError,
    InvalidPunchSequenceError,
    PunchAlreadyRegisteredError,
)
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.exceptions import ForbiddenError
from tests.fakes import (
    FakePunchLocationPolicy,
    FakeUnitOfWork,
    FixedClock,
    InMemoryPunchRepository,
    InMemoryUserRepository,
    make_user,
)

RECIFE = ZoneInfo("America/Recife")
START = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)
EMPLOYEE = make_user()


class StaleReadPunchRepository(InMemoryPunchRepository):
    async def list_by_user_and_date(self, user_id: UUID, work_date: date) -> list[Punch]:
        return []


def build_handler(
    punches: InMemoryPunchRepository,
    clock: FixedClock,
    unit_of_work: FakeUnitOfWork,
    employee: User = EMPLOYEE,
) -> RegisterPunchHandler:
    users = InMemoryUserRepository([employee])
    return RegisterPunchHandler(
        users, punches, clock, RECIFE, unit_of_work, FakePunchLocationPolicy()
    )


async def register_sequence(
    handler: RegisterPunchHandler,
    clock: FixedClock,
    user_id: UUID,
    types: list[PunchType],
) -> None:
    for punch_type in types:
        await handler.handle(RegisterPunchCommand(user_id=user_id, type=punch_type))
        clock.current += timedelta(hours=1)


async def test_full_sequence_is_accepted() -> None:
    punches = InMemoryPunchRepository()
    clock = FixedClock(START)
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(punches, clock, unit_of_work)
    user_id = EMPLOYEE.id
    sequence = [PunchType.ENTRY, PunchType.LUNCH_START, PunchType.LUNCH_END, PunchType.EXIT]

    await register_sequence(handler, clock, user_id, sequence)

    stored = await punches.list_by_user_and_date(user_id, date(2026, 12, 17))
    assert [punch.type for punch in stored] == sequence
    assert unit_of_work.commits == 4


async def test_exit_right_after_entry_is_accepted() -> None:
    punches = InMemoryPunchRepository()
    clock = FixedClock(START)
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(punches, clock, unit_of_work)
    user_id = EMPLOYEE.id

    await register_sequence(handler, clock, user_id, [PunchType.ENTRY, PunchType.EXIT])

    stored = await punches.list_by_user_and_date(user_id, date(2026, 12, 17))
    assert [punch.type for punch in stored] == [PunchType.ENTRY, PunchType.EXIT]
    assert unit_of_work.commits == 2


async def test_registered_punch_uses_server_time() -> None:
    punches = InMemoryPunchRepository()
    clock = FixedClock(START)
    handler = build_handler(punches, clock, FakeUnitOfWork())

    result = await handler.handle(RegisterPunchCommand(user_id=EMPLOYEE.id, type=PunchType.ENTRY))

    assert result.type == PunchType.ENTRY
    assert result.punched_at == START
    assert result.work_date == date(2026, 12, 17)


@pytest.mark.parametrize(
    ("previous", "attempted"),
    [
        ([PunchType.ENTRY], PunchType.ENTRY),
        ([], PunchType.EXIT),
        ([PunchType.ENTRY], PunchType.LUNCH_END),
        ([PunchType.ENTRY, PunchType.EXIT], PunchType.ENTRY),
        ([PunchType.ENTRY, PunchType.EXIT], PunchType.LUNCH_START),
        ([PunchType.ENTRY, PunchType.EXIT], PunchType.LUNCH_END),
        ([PunchType.ENTRY, PunchType.EXIT], PunchType.EXIT),
    ],
)
async def test_out_of_sequence_punch_is_rejected(
    previous: list[PunchType],
    attempted: PunchType,
) -> None:
    punches = InMemoryPunchRepository()
    clock = FixedClock(START)
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(punches, clock, unit_of_work)
    user_id = EMPLOYEE.id
    await register_sequence(handler, clock, user_id, previous)
    stored_before = dict(punches.punches)
    commits_before = unit_of_work.commits

    with pytest.raises(InvalidPunchSequenceError):
        await handler.handle(RegisterPunchCommand(user_id=user_id, type=attempted))

    assert punches.punches == stored_before
    assert unit_of_work.commits == commits_before


async def test_punch_before_midnight_local_time_belongs_to_previous_day() -> None:
    punches = InMemoryPunchRepository()
    clock = FixedClock(datetime(2026, 12, 18, 2, 0, tzinfo=UTC))
    handler = build_handler(punches, clock, FakeUnitOfWork())

    result = await handler.handle(RegisterPunchCommand(user_id=EMPLOYEE.id, type=PunchType.ENTRY))

    assert result.work_date == date(2026, 12, 17)


async def test_already_registered_error_is_propagated_without_commit() -> None:
    user_id = EMPLOYEE.id
    existing = Punch(
        id=uuid4(),
        user_id=user_id,
        type=PunchType.ENTRY,
        punched_at=START,
        work_date=date(2026, 12, 17),
    )
    punches = StaleReadPunchRepository([existing])
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(punches, FixedClock(START + timedelta(seconds=1)), unit_of_work)

    with pytest.raises(PunchAlreadyRegisteredError):
        await handler.handle(RegisterPunchCommand(user_id=user_id, type=PunchType.ENTRY))

    assert list(punches.punches) == [existing.id]
    assert unit_of_work.commits == 0


async def test_inactive_user_cannot_punch() -> None:
    inactive = make_user(is_active=False)
    punches = InMemoryPunchRepository()
    unit_of_work = FakeUnitOfWork()
    handler = build_handler(punches, FixedClock(START), unit_of_work, employee=inactive)

    with pytest.raises(InactiveUserPunchError) as error:
        await handler.handle(RegisterPunchCommand(user_id=inactive.id, type=PunchType.ENTRY))

    assert isinstance(error.value, ForbiddenError)
    assert punches.punches == {}
    assert unit_of_work.commits == 0


async def test_unknown_user_cannot_punch() -> None:
    punches = InMemoryPunchRepository()
    handler = build_handler(punches, FixedClock(START), FakeUnitOfWork())

    with pytest.raises(ForbiddenError):
        await handler.handle(RegisterPunchCommand(user_id=uuid4(), type=PunchType.ENTRY))

    assert punches.punches == {}
