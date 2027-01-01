from datetime import date

import pytest
from pydantic import ValidationError

from punch_clock.modules.inconsistencies.application.commands.dismiss_finding_command import (
    DismissFindingCommand,
)
from punch_clock.modules.inconsistencies.application.commands.restore_finding_command import (
    RestoreFindingCommand,
)
from punch_clock.modules.inconsistencies.application.handlers.dismiss_finding_handler import (
    DismissFindingHandler,
)
from punch_clock.modules.inconsistencies.application.handlers.restore_finding_handler import (
    RestoreFindingHandler,
)
from punch_clock.modules.inconsistencies.application.requests.dismiss_finding_request import (
    DismissFindingRequest,
)
from punch_clock.modules.inconsistencies.domain.exceptions import (
    DismissalNotFoundError,
    FindingAlreadyDismissedError,
    FindingNotFoundError,
)
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import actor_of
from tests.modules.inconsistencies.helpers import (
    NOW,
    TODAY,
    YESTERDAY,
    make_dismissal,
    make_world,
    night,
)

UNUSUAL = InconsistencyCode.UNUSUAL_HOUR


def dismiss_handler(world) -> DismissFindingHandler:
    return DismissFindingHandler(
        world.service, world.dismissals, world.users, world.clock, world.unit_of_work, world.audit
    )


def restore_handler(world) -> RestoreFindingHandler:
    return RestoreFindingHandler(world.team, world.dismissals, world.unit_of_work, world.audit)


class TestDismiss:
    async def test_stores_dismisser_and_audits_in_one_commit(self) -> None:
        world = make_world([])
        world.reader.days = [night(world.ana.id, YESTERDAY)]

        await dismiss_handler(world).handle(
            DismissFindingCommand(
                actor=actor_of(world.manager),
                user_id=world.ana.id,
                work_date=YESTERDAY,
                code=UNUSUAL,
                note="Plantão",
            )
        )

        dismissal = await world.dismissals.get(world.ana.id, YESTERDAY, UNUSUAL)
        assert dismissal is not None
        assert dismissal.dismissed_by_id == world.manager.id
        assert dismissal.dismissed_by_name == "Gestora A"
        assert dismissal.dismissed_at == NOW
        assert dismissal.note == "Plantão"
        assert world.unit_of_work.commits == 1
        [event] = world.audit.events
        assert event.action == AuditAction.INCONSISTENCY_DISMISSED
        assert event.entity_type == "Inconsistency"
        assert event.entity_id == f"{world.ana.id}:{YESTERDAY}:UnusualHour"
        assert event.actor_id == world.manager.id
        assert event.subject_user_id == world.ana.id
        assert (event.details["hasNote"], event.details["noteLength"]) == (True, 7)
        assert "note" not in event.details
        assert event.details["severity"] == "Medium"

    async def test_already_dismissed_is_conflict(self) -> None:
        world = make_world([])
        world.reader.days = [night(world.ana.id, YESTERDAY)]
        await world.dismissals.add(make_dismissal(world.ana.id, YESTERDAY, UNUSUAL))

        with pytest.raises(FindingAlreadyDismissedError):
            await dismiss_handler(world).handle(
                DismissFindingCommand(
                    actor=actor_of(world.admin),
                    user_id=world.ana.id,
                    work_date=YESTERDAY,
                    code=UNUSUAL,
                )
            )

        assert world.audit.events == []
        assert world.unit_of_work.commits == 0

    @pytest.mark.parametrize(
        ("work_date", "code"),
        [
            (YESTERDAY, InconsistencyCode.LONG_DAY),
            (date(2026, 12, 23), UNUSUAL),
            (date(2026, 12, 26), UNUSUAL),
        ],
    )
    async def test_missing_finding_is_not_found(self, work_date, code) -> None:
        world = make_world([])
        world.reader.days = [night(world.ana.id, YESTERDAY)]

        with pytest.raises(FindingNotFoundError):
            await dismiss_handler(world).handle(
                DismissFindingCommand(
                    actor=actor_of(world.admin),
                    user_id=world.ana.id,
                    work_date=work_date,
                    code=code,
                )
            )

        assert world.audit.events == []

    async def test_manager_cannot_dismiss_outside_the_team(self) -> None:
        world = make_world([])
        world.reader.days = [night(world.beto.id, YESTERDAY)]

        with pytest.raises(NotInTeamError):
            await dismiss_handler(world).handle(
                DismissFindingCommand(
                    actor=actor_of(world.manager),
                    user_id=world.beto.id,
                    work_date=YESTERDAY,
                    code=UNUSUAL,
                )
            )

        assert world.reader.reads == []
        assert world.dismissals.dismissals == {}

    async def test_closed_month_does_not_block(self) -> None:
        world = make_world([])
        old_day = date(2026, 11, 10)
        world.reader.days = [night(world.ana.id, old_day)]

        await dismiss_handler(world).handle(
            DismissFindingCommand(
                actor=actor_of(world.admin),
                user_id=world.ana.id,
                work_date=old_day,
                code=UNUSUAL,
            )
        )

        assert await world.dismissals.get(world.ana.id, old_day, UNUSUAL) is not None

    async def test_today_can_be_dismissed(self) -> None:
        world = make_world([])
        world.reader.days = [night(world.ana.id, TODAY, "02:00")]

        await dismiss_handler(world).handle(
            DismissFindingCommand(
                actor=actor_of(world.admin), user_id=world.ana.id, work_date=TODAY, code=UNUSUAL
            )
        )

        assert world.unit_of_work.commits == 1

    def test_note_is_limited_to_200_characters(self) -> None:
        base = {"userId": "2f5b6c3e-8f0a-4c51-9a4c-8d2f7a1b3c4d", "workDate": "2026-12-24"}
        accepted = DismissFindingRequest.model_validate(
            {**base, "code": "UnusualHour", "note": "  " + "a" * 200 + " "}
        )

        assert accepted.note == "a" * 200
        assert DismissFindingRequest.model_validate({**base, "code": "LongDay"}).note is None
        with pytest.raises(ValidationError):
            DismissFindingRequest.model_validate({**base, "code": "LongDay", "note": "a" * 201})
        with pytest.raises(ValidationError):
            DismissFindingRequest.model_validate({**base, "code": "Unknown"})


class TestRestore:
    async def test_removes_and_audits_in_one_commit(self) -> None:
        world = make_world([])
        await world.dismissals.add(make_dismissal(world.ana.id, YESTERDAY, UNUSUAL, "Plantão"))

        await restore_handler(world).handle(
            RestoreFindingCommand(
                actor=actor_of(world.manager),
                user_id=world.ana.id,
                work_date=YESTERDAY,
                code=UNUSUAL,
            )
        )

        assert await world.dismissals.get(world.ana.id, YESTERDAY, UNUSUAL) is None
        assert world.unit_of_work.commits == 1
        [event] = world.audit.events
        assert event.action == AuditAction.INCONSISTENCY_RESTORED
        assert event.subject_user_id == world.ana.id
        assert (event.details["hasNote"], event.details["noteLength"]) == (True, 7)
        assert "note" not in event.details

    async def test_not_dismissed_is_not_found(self) -> None:
        world = make_world([])

        with pytest.raises(DismissalNotFoundError):
            await restore_handler(world).handle(
                RestoreFindingCommand(
                    actor=actor_of(world.admin),
                    user_id=world.ana.id,
                    work_date=YESTERDAY,
                    code=UNUSUAL,
                )
            )

        assert world.audit.events == []

    async def test_manager_cannot_restore_outside_the_team(self) -> None:
        world = make_world([])
        await world.dismissals.add(make_dismissal(world.beto.id, YESTERDAY, UNUSUAL))

        with pytest.raises(NotInTeamError):
            await restore_handler(world).handle(
                RestoreFindingCommand(
                    actor=actor_of(world.manager),
                    user_id=world.beto.id,
                    work_date=YESTERDAY,
                    code=UNUSUAL,
                )
            )

        assert len(world.dismissals.dismissals) == 1
