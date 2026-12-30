from dataclasses import replace
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from punch_clock.modules.punches.application.commands.register_punch_command import (
    RegisterPunchCommand,
)
from punch_clock.modules.punches.application.handlers.register_punch_handler import (
    RegisterPunchHandler,
)
from punch_clock.modules.punches.application.mappers import to_punch_dto
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.fakes import (
    FakeUnitOfWork,
    FixedClock,
    InMemoryPunchRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.timesheets.helpers import local_punch

RECIFE = ZoneInfo("America/Recife")
EMPLOYEE = make_user()


def test_regular_punch_defaults_to_clock() -> None:
    punch = local_punch(EMPLOYEE.id, date(2026, 12, 10), PunchType.ENTRY, 8)

    assert punch.origin == PunchOrigin.CLOCK
    assert to_punch_dto(punch).origin == PunchOrigin.CLOCK


def test_punch_dto_exposes_adjustment_origin() -> None:
    punch = replace(
        local_punch(EMPLOYEE.id, date(2026, 12, 10), PunchType.EXIT, 17),
        origin=PunchOrigin.ADJUSTMENT,
    )

    payload = to_punch_dto(punch).model_dump(by_alias=True, mode="json")

    assert payload["origin"] == "Adjustment"
    assert set(payload) == {
        "id",
        "type",
        "punchedAt",
        "workDate",
        "origin",
        "locationStatus",
        "locationSiteName",
    }


async def test_register_punch_stores_clock_origin() -> None:
    punches = InMemoryPunchRepository()
    handler = RegisterPunchHandler(
        InMemoryUserRepository([EMPLOYEE]),
        punches,
        FixedClock(datetime(2026, 12, 17, 11, 0, tzinfo=UTC)),
        RECIFE,
        FakeUnitOfWork(),
    )

    result = await handler.handle(RegisterPunchCommand(user_id=EMPLOYEE.id, type=PunchType.ENTRY))

    stored = next(iter(punches.punches.values()))
    assert stored.origin == PunchOrigin.CLOCK
    assert result.origin == PunchOrigin.CLOCK
