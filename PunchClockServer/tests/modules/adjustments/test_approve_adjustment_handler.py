from uuid import UUID, uuid4

import pytest

from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotApplicableError,
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    CannotDecideOwnAdjustmentError,
)
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.exceptions import ForbiddenError
from tests.fakes import (
    FakeUnitOfWork,
    InMemoryAdjustmentRepository,
    InMemoryUserRepository,
    admin_actor,
)
from tests.modules.adjustments.decision_helpers import (
    ADMIN,
    ANA,
    DecisionScenario,
    add_exit,
    change_of,
    partial_day,
    removal_of,
)
from tests.modules.adjustments.helpers import DAY, NOW, at
from tests.modules.timesheets.helpers import local_punch


def approve(request_id, note: str | None = "Conferido") -> ApproveAdjustmentCommand:
    return ApproveAdjustmentCommand(
        adjustment_id=request_id, actor=admin_actor(ADMIN.id), note=note
    )


async def test_add_creates_punch_marked_as_adjustment() -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day(), [request])

    result = await scenario.approve_handler().handle(approve(request.id, "  Conferido  "))

    day = await scenario.punches.list_by_user_and_date(ANA.id, DAY)
    exit_punch = next(punch for punch in day if punch.type == PunchType.EXIT)
    assert exit_punch.punched_at == at(17)
    assert exit_punch.origin == PunchOrigin.ADJUSTMENT
    assert all(punch.origin == PunchOrigin.CLOCK for punch in day if punch is not exit_punch)

    stored = scenario.adjustments.requests[request.id]
    assert stored.status == AdjustmentStatus.APPROVED
    assert stored.decided_by == ADMIN.id
    assert stored.decided_at == NOW
    assert stored.decision_note == "Conferido"
    assert scenario.unit_of_work.commits == 1
    assert scenario.unit_of_work.rollbacks == 0

    assert result.status == AdjustmentStatus.APPROVED
    assert result.decided_by_name == ADMIN.full_name
    assert result.decided_at == NOW
    assert result.decision_note == "Conferido"
    assert result.employee.id == ANA.id
    assert result.employee.email == ANA.email


async def test_change_updates_time_and_marks_adjustment() -> None:
    day = partial_day()
    lunch_end = day[2]
    request = change_of(lunch_end, 13, 30)
    scenario = DecisionScenario(day, [request])

    result = await scenario.approve_handler().handle(approve(request.id))

    changed = scenario.punches.punches[lunch_end.id]
    assert changed.punched_at == at(13, 30)
    assert changed.origin == PunchOrigin.ADJUSTMENT
    assert result.current_punched_at == at(13, 30)
    assert scenario.unit_of_work.commits == 1


async def test_remove_deletes_target_punch() -> None:
    day = partial_day()
    lunch_end = day[2]
    lunch_start = day[1]
    scenario = DecisionScenario(day, [removal_of(lunch_end)])
    request = next(iter(scenario.adjustments.requests.values()))

    await scenario.approve_handler().handle(approve(request.id))

    remaining = await scenario.punches.list_by_user_and_date(ANA.id, DAY)
    assert lunch_end.id not in {punch.id for punch in remaining}
    assert lunch_start.id in {punch.id for punch in remaining}
    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.APPROVED


async def test_day_changed_since_request_keeps_pending_and_rolls_back() -> None:
    request = add_exit()
    day = [*partial_day(), local_punch(ANA.id, DAY, PunchType.EXIT, 18)]
    scenario = DecisionScenario(day, [request])
    before = scenario.punches.snapshot()

    with pytest.raises(AdjustmentNotApplicableError, match="only be registered once"):
        await scenario.approve_handler().handle(approve(request.id))

    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.PENDING
    assert scenario.adjustments.requests[request.id].decided_by is None
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 0
    assert scenario.unit_of_work.rollbacks == 1


@pytest.mark.parametrize(
    "status",
    [AdjustmentStatus.APPROVED, AdjustmentStatus.REJECTED, AdjustmentStatus.CANCELLED],
)
async def test_not_pending_is_rejected_without_changes(status: AdjustmentStatus) -> None:
    request = add_exit(status=status)
    scenario = DecisionScenario(partial_day(), [request])
    before = scenario.punches.snapshot()

    with pytest.raises(AdjustmentNotPendingError):
        await scenario.approve_handler().handle(approve(request.id))

    assert scenario.adjustments.requests[request.id] == request
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 0


async def test_admin_cannot_approve_own_request() -> None:
    request = add_exit(user_id=ADMIN.id)
    scenario = DecisionScenario(partial_day(ADMIN.id), [request])
    before = scenario.punches.snapshot()

    with pytest.raises(CannotDecideOwnAdjustmentError) as error:
        await scenario.approve_handler().handle(approve(request.id))

    assert isinstance(error.value, ForbiddenError)
    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.PENDING
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 0


async def test_unknown_request_is_not_found() -> None:
    scenario = DecisionScenario()

    with pytest.raises(AdjustmentNotFoundError):
        await scenario.approve_handler().handle(approve(uuid4()))


class StaleReadAdjustmentRepository(InMemoryAdjustmentRepository):
    def __init__(self, stale: AdjustmentRequest, users: InMemoryUserRepository) -> None:
        super().__init__([stale], users)
        self.stale = stale

    async def get_by_id(self, adjustment_id: UUID) -> AdjustmentRequest | None:
        return self.stale


async def test_lost_claim_on_stale_read_changes_nothing() -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day())
    scenario.adjustments = StaleReadAdjustmentRepository(request, scenario.users)
    scenario.adjustments.requests[request.id] = request.reject(uuid4(), NOW, "Outro admin")
    scenario.unit_of_work = FakeUnitOfWork(scenario.adjustments, scenario.punches)
    before = scenario.punches.snapshot()

    with pytest.raises(AdjustmentNotPendingError):
        await scenario.approve_handler().handle(approve(request.id))

    assert scenario.adjustments.requests[request.id].status == AdjustmentStatus.REJECTED
    assert scenario.punches.punches == before
    assert scenario.unit_of_work.commits == 0


async def test_two_approvals_in_sequence_second_fails() -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day(), [request])
    handler = scenario.approve_handler()

    await handler.handle(approve(request.id))
    with pytest.raises(AdjustmentNotPendingError):
        await handler.handle(approve(request.id))

    exits = [
        punch
        for punch in await scenario.punches.list_by_user_and_date(ANA.id, DAY)
        if punch.type == PunchType.EXIT
    ]
    assert len(exits) == 1
    assert scenario.unit_of_work.commits == 1
