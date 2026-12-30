from dataclasses import replace
from datetime import timedelta

import pytest

from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.queries.get_adjustment_detail_query import (
    GetAdjustmentDetailQuery,
)
from punch_clock.modules.adjustments.application.queries.get_pending_count_query import (
    GetPendingCountQuery,
)
from punch_clock.modules.adjustments.application.queries.list_all_adjustments_query import (
    ListAllAdjustmentsQuery,
)
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import CannotDecideOwnAdjustmentError
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.team_access import Actor, NotInTeamError
from tests.fakes import actor_of, make_user
from tests.modules.adjustments.decision_helpers import (
    ADMIN,
    ANA,
    BRUNO,
    DecisionScenario,
    add_exit,
    partial_day,
)
from tests.modules.adjustments.helpers import NOW
from tests.modules.audit.helpers import only_event

MANAGER_A = make_user(
    email="gestora.a@punchclock.dev",
    full_name="Gestora A",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
MANAGER_B = make_user(
    email="gestor.b@punchclock.dev",
    full_name="Gestor B",
    roles=(UserRole.MANAGER, UserRole.EMPLOYEE),
)
CARLA = replace(make_user(email="carla@punchclock.dev", full_name="Carla"), manager_id=MANAGER_B.id)
DAVI = make_user(email="davi@punchclock.dev", full_name="Davi")


class TeamScenario(DecisionScenario):
    def __init__(self, manager_a_reports_to_b: bool = False) -> None:
        self.ana_request = add_exit(ANA.id, created_at=NOW - timedelta(hours=3))
        self.bruno_request = add_exit(BRUNO.id, created_at=NOW - timedelta(hours=2))
        self.carla_request = add_exit(CARLA.id, created_at=NOW - timedelta(hours=1))
        self.manager_request = add_exit(MANAGER_A.id, created_at=NOW)
        self.decided = add_exit(ANA.id, status=AdjustmentStatus.REJECTED)
        super().__init__(
            [
                *partial_day(ANA.id),
                *partial_day(BRUNO.id),
                *partial_day(CARLA.id),
                *partial_day(MANAGER_A.id),
            ],
            [
                self.ana_request,
                self.bruno_request,
                self.carla_request,
                self.manager_request,
                self.decided,
            ],
        )
        manager_a = replace(MANAGER_A, manager_id=MANAGER_B.id if manager_a_reports_to_b else None)
        for user in [
            replace(ANA, manager_id=MANAGER_A.id),
            replace(BRUNO, manager_id=MANAGER_A.id, is_active=False),
            manager_a,
            MANAGER_B,
            CARLA,
            DAVI,
        ]:
            self.users.users[user.id] = user

    async def queue(self, actor: Actor, status: AdjustmentStatus | None = None) -> list[str]:
        result = await self.list_handler().handle(
            ListAllAdjustmentsQuery(status=status, search=None, page=1, page_size=20, actor=actor)
        )
        return [item.employee.full_name for item in result.items]

    async def count(self, actor: Actor) -> int:
        return (await self.count_handler().handle(GetPendingCountQuery(actor=actor))).count


async def test_manager_queue_shows_only_direct_reports() -> None:
    scenario = TeamScenario()

    assert await scenario.queue(actor_of(MANAGER_A)) == ["Ana Souza", "Bruno Lima", "Ana Souza"]
    assert await scenario.queue(actor_of(MANAGER_A), AdjustmentStatus.PENDING) == [
        "Ana Souza",
        "Bruno Lima",
    ]
    assert await scenario.queue(actor_of(MANAGER_B), AdjustmentStatus.PENDING) == ["Carla"]
    assert await scenario.queue(actor_of(DAVI)) == []


async def test_admin_queue_shows_everyone() -> None:
    scenario = TeamScenario()

    assert await scenario.queue(actor_of(ADMIN), AdjustmentStatus.PENDING) == [
        "Ana Souza",
        "Bruno Lima",
        "Carla",
        "Gestora A",
    ]


async def test_pending_count_is_scoped() -> None:
    scenario = TeamScenario()

    assert await scenario.count(actor_of(ADMIN)) == 4
    assert await scenario.count(actor_of(MANAGER_A)) == 2
    assert await scenario.count(actor_of(MANAGER_B)) == 1
    assert await scenario.count(actor_of(DAVI)) == 0


async def test_search_is_scoped() -> None:
    scenario = TeamScenario()

    result = await scenario.list_handler().handle(
        ListAllAdjustmentsQuery(
            status=None, search="carla", page=1, page_size=20, actor=actor_of(MANAGER_A)
        )
    )

    assert (result.items, result.total_items) == ([], 0)


async def test_manager_detail_only_for_team() -> None:
    scenario = TeamScenario()

    detail = await scenario.detail_handler().handle(
        GetAdjustmentDetailQuery(scenario.ana_request.id, actor=actor_of(MANAGER_A))
    )
    with pytest.raises(NotInTeamError):
        await scenario.detail_handler().handle(
            GetAdjustmentDetailQuery(scenario.carla_request.id, actor=actor_of(MANAGER_A))
        )

    assert detail.is_applicable is True


async def test_manager_approves_report_and_is_audit_actor() -> None:
    scenario = TeamScenario()

    result = await scenario.approve_handler().handle(
        ApproveAdjustmentCommand(scenario.ana_request.id, actor_of(MANAGER_A), "Ok")
    )

    assert result.status == AdjustmentStatus.APPROVED
    assert scenario.adjustments.requests[scenario.ana_request.id].decided_by == MANAGER_A.id
    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_APPROVED)
    assert (event.actor_id, event.subject_user_id) == (MANAGER_A.id, ANA.id)


async def test_manager_rejects_inactive_report() -> None:
    scenario = TeamScenario()

    result = await scenario.reject_handler().handle(
        RejectAdjustmentCommand(scenario.bruno_request.id, actor_of(MANAGER_A), "Sem prova")
    )

    assert result.status == AdjustmentStatus.REJECTED
    assert only_event(scenario.audit, AuditAction.ADJUSTMENT_REJECTED).actor_id == MANAGER_A.id


async def test_manager_cannot_decide_outside_team() -> None:
    scenario = TeamScenario()

    with pytest.raises(NotInTeamError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(scenario.carla_request.id, actor_of(MANAGER_A), None)
        )
    with pytest.raises(NotInTeamError):
        await scenario.reject_handler().handle(
            RejectAdjustmentCommand(scenario.carla_request.id, actor_of(MANAGER_A), "Não")
        )

    assert scenario.adjustments.requests[scenario.carla_request.id].status == (
        AdjustmentStatus.PENDING
    )
    assert scenario.audit.events == []
    assert scenario.unit_of_work.commits == 0


async def test_manager_cannot_see_or_decide_own_request() -> None:
    scenario = TeamScenario()

    assert "Gestora A" not in await scenario.queue(actor_of(MANAGER_A))
    with pytest.raises(NotInTeamError):
        await scenario.detail_handler().handle(
            GetAdjustmentDetailQuery(scenario.manager_request.id, actor=actor_of(MANAGER_A))
        )
    with pytest.raises(CannotDecideOwnAdjustmentError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(scenario.manager_request.id, actor_of(MANAGER_A), None)
        )
    with pytest.raises(NotInTeamError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(scenario.manager_request.id, actor_of(MANAGER_B), None)
        )


async def test_managers_manager_decides_managers_request() -> None:
    scenario = TeamScenario(manager_a_reports_to_b=True)

    assert "Gestora A" in await scenario.queue(actor_of(MANAGER_B), AdjustmentStatus.PENDING)
    result = await scenario.approve_handler().handle(
        ApproveAdjustmentCommand(scenario.manager_request.id, actor_of(MANAGER_B), None)
    )

    assert result.status == AdjustmentStatus.APPROVED
    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_APPROVED)
    assert (event.actor_id, event.subject_user_id) == (MANAGER_B.id, MANAGER_A.id)


async def test_admin_decides_any_request_but_not_own() -> None:
    scenario = TeamScenario()
    own = add_exit(ADMIN.id)
    scenario.adjustments.requests[own.id] = own

    result = await scenario.reject_handler().handle(
        RejectAdjustmentCommand(scenario.manager_request.id, actor_of(ADMIN), "Não")
    )
    with pytest.raises(CannotDecideOwnAdjustmentError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(own.id, actor_of(ADMIN), None)
        )

    assert result.status == AdjustmentStatus.REJECTED


async def test_admin_with_manager_role_still_sees_everyone() -> None:
    scenario = TeamScenario()
    both = replace(ADMIN, roles=(UserRole.ADMIN, UserRole.MANAGER))

    assert await scenario.count(actor_of(both)) == 4
