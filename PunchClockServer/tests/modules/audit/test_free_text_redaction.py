import json
import sqlite3
from collections.abc import Awaitable, Callable
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from punch_clock.core import config
from punch_clock.core.demo_seed import seed_demo
from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.inconsistencies.application.commands.dismiss_finding_command import (
    DismissFindingCommand,
)
from punch_clock.modules.inconsistencies.application.commands.restore_finding_command import (
    RestoreFindingCommand,
)
from punch_clock.modules.users.application.commands.reject_registration_command import (
    RejectRegistrationCommand,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, free_text_summary
from tests.core.test_demo_seed import demo_database
from tests.fakes import FakeAuditLogger, FakeMonthLock, actor_of, admin_actor
from tests.modules.absences import test_absence_handlers as absences
from tests.modules.adjustments import decision_helpers as decisions
from tests.modules.adjustments import test_adjustment_handlers as adjustments
from tests.modules.audit.test_operation_events import entry_command, hour_bank_handler
from tests.modules.inconsistencies.helpers import YESTERDAY, make_dismissal, make_world, night
from tests.modules.inconsistencies.test_dismiss_restore import (
    UNUSUAL,
    dismiss_handler,
    restore_handler,
)
from tests.modules.users.test_registration_approval import PENDING, reject_handler

__all__ = ["demo_database"]

MARKER = "CID F32 marcador-lgpd"

FORBIDDEN_KEYS = {"note", "reason", "decisionNote", "comment", "text", "observation"}

STRUCTURED_REASON_ACTIONS = {AuditAction.AUTH_LOGIN_FAILED}


async def absence_created() -> list[AuditEvent]:
    scenario = absences.Scenario()
    command = replace(absences.create(date(2026, 12, 7)), note=MARKER)
    created = await scenario.create_handler().handle(command)
    stored = await scenario.absences.get_by_id(created.id)
    assert stored is not None and stored.note == MARKER
    return scenario.audit.events


async def adjustment_created() -> list[AuditEvent]:
    scenario = adjustments.Scenario(adjustments.incomplete_day())
    await scenario.create_handler().handle(replace(adjustments.add_command(), reason=MARKER))
    return scenario.audit.events


async def adjustment_approved() -> list[AuditEvent]:
    request = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [request])
    await scenario.approve_handler().handle(
        ApproveAdjustmentCommand(request.id, admin_actor(decisions.ADMIN.id), MARKER)
    )
    return scenario.audit.events


async def adjustment_rejected() -> list[AuditEvent]:
    request = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [request])
    await scenario.reject_handler().handle(
        RejectAdjustmentCommand(request.id, admin_actor(decisions.ADMIN.id), MARKER)
    )
    return scenario.audit.events


async def hour_bank_entry_created() -> list[AuditEvent]:
    audit = FakeAuditLogger()
    await hour_bank_handler(audit, FakeMonthLock()).handle(entry_command(reason=MARKER))
    return audit.events


async def inconsistency_dismissed() -> list[AuditEvent]:
    world = make_world([])
    world.reader.days = [night(world.ana.id, YESTERDAY)]
    await dismiss_handler(world).handle(
        DismissFindingCommand(
            actor=actor_of(world.manager),
            user_id=world.ana.id,
            work_date=YESTERDAY,
            code=UNUSUAL,
            note=MARKER,
        )
    )
    return world.audit.events


async def inconsistency_restored() -> list[AuditEvent]:
    world = make_world([])
    await world.dismissals.add(make_dismissal(world.ana.id, YESTERDAY, UNUSUAL, MARKER))
    await restore_handler(world).handle(
        RestoreFindingCommand(
            actor=actor_of(world.manager), user_id=world.ana.id, work_date=YESTERDAY, code=UNUSUAL
        )
    )
    return world.audit.events


async def registration_rejected() -> list[AuditEvent]:
    handler, _, _, audit = reject_handler(PENDING)
    await handler.handle(
        RejectRegistrationCommand(employee_id=PENDING.id, reason=MARKER, actor=admin_actor())
    )
    return audit.events


HANDLERS: list[tuple[AuditAction, Callable[[], Awaitable[list[AuditEvent]]]]] = [
    (AuditAction.ABSENCE_CREATED, absence_created),
    (AuditAction.ADJUSTMENT_CREATED, adjustment_created),
    (AuditAction.ADJUSTMENT_APPROVED, adjustment_approved),
    (AuditAction.ADJUSTMENT_REJECTED, adjustment_rejected),
    (AuditAction.HOUR_BANK_ENTRY_CREATED, hour_bank_entry_created),
    (AuditAction.INCONSISTENCY_DISMISSED, inconsistency_dismissed),
    (AuditAction.INCONSISTENCY_RESTORED, inconsistency_restored),
    (AuditAction.EMPLOYEE_REGISTRATION_REJECTED, registration_rejected),
]


def leaked_keys(action: str, details: dict) -> set[str]:
    allowed = {"reason"} if action in STRUCTURED_REASON_ACTIONS else set()
    return (FORBIDDEN_KEYS - allowed) & set(details)


@pytest.mark.parametrize(("action", "run"), HANDLERS, ids=[str(action) for action, _ in HANDLERS])
async def test_handler_records_indicators_instead_of_the_text(
    action: AuditAction, run: Callable[[], Awaitable[list[AuditEvent]]]
) -> None:
    events = await run()

    [event] = [event for event in events if event.action == action]
    assert event.details["hasNote"] is True
    assert event.details["noteLength"] == len(MARKER)
    assert leaked_keys(action, event.details) == set()
    assert "marcador-lgpd" not in repr([event.details for event in events])


def test_summary_of_missing_text_is_false_and_zero() -> None:
    assert free_text_summary(None) == {"hasNote": False, "noteLength": 0}
    assert free_text_summary("") == {"hasNote": False, "noteLength": 0}
    assert free_text_summary("abc") == {"hasNote": True, "noteLength": 3}


async def test_no_stored_action_carries_free_text(demo_database: Path) -> None:
    await seed_demo(config.get_settings())

    with closing(sqlite3.connect(demo_database)) as connection, connection:
        stored = connection.execute("select action, details from audit_logs").fetchall()

    actions = {action for action, _ in stored}
    assert {
        "Absence.Created",
        "Adjustment.Created",
        "Adjustment.Approved",
        "Adjustment.Rejected",
        "HourBankEntry.Created",
        "Inconsistency.Dismissed",
    } <= actions
    leaks = {
        action: leaked_keys(action, json.loads(details))
        for action, details in stored
        if leaked_keys(action, json.loads(details))
    }
    assert leaks == {}
