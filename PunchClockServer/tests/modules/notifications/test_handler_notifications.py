from dataclasses import replace
from datetime import date, time, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.domain.exceptions import (
    AbsenceNotFoundError,
    AbsenceOverlapError,
)
from punch_clock.modules.adjustments.application.commands.approve_adjustment_command import (
    ApproveAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.cancel_adjustment_command import (
    CancelAdjustmentCommand,
)
from punch_clock.modules.adjustments.application.commands.reject_adjustment_command import (
    RejectAdjustmentCommand,
)
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    AdjustmentOutOfWindowError,
    CannotDecideOwnAdjustmentError,
)
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.commands.reopen_month_command import (
    ReopenMonthCommand,
)
from punch_clock.modules.closures.domain.exceptions import MonthNotEndedError
from punch_clock.modules.hour_bank.application.handlers.create_hour_bank_entry_handler import (
    CreateHourBankEntryHandler,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.exceptions import FutureEntryDateError
from punch_clock.modules.schedules.application.handlers.upsert_schedule_handler import (
    UpsertScheduleHandler,
)
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.month_lock import MonthClosedError
from punch_clock.shared.notifications import NotificationKind
from punch_clock.shared.team_access import NotInTeamError
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryHourBankEntryRepository,
    InMemoryScheduleRepository,
    InMemoryUserRepository,
    admin_actor,
    make_user,
    manager_actor,
)
from tests.modules.absences import test_absence_handlers as absences
from tests.modules.absences.helpers import make_absence
from tests.modules.adjustments import decision_helpers as decisions
from tests.modules.adjustments import test_adjustment_handlers as adjustments
from tests.modules.closures.helpers import ADMIN as CLOSURE_ADMIN
from tests.modules.closures.helpers import ANA as CLOSURE_ANA
from tests.modules.closures.helpers import ClosureScenario, ana_november
from tests.modules.hour_bank import test_hour_bank_handlers as hour_bank
from tests.modules.hour_bank.helpers import NOW as HOUR_BANK_NOW
from tests.modules.hour_bank.helpers import TODAY as HOUR_BANK_TODAY
from tests.modules.schedules import test_schedule_handlers as schedules
from tests.modules.timesheets.helpers import RECIFE


def adjustment_scenario() -> adjustments.Scenario:
    scenario = adjustments.Scenario(adjustments.incomplete_day())
    requester = replace(make_user(full_name="Ana Souza"), id=adjustments.ANA)
    scenario.users = InMemoryUserRepository([requester])
    return scenario


async def test_create_adjustment_notifies_approvers_of_requester() -> None:
    scenario = adjustment_scenario()

    created = await scenario.create_handler().handle(adjustments.add_command())

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.ADJUSTMENT_REQUESTED
    assert request.approvers_of == adjustments.ANA
    assert request.actor_id == adjustments.ANA
    assert request.recipient_ids == ()
    assert request.link == f"/adjustments/review/{created.id}"
    assert request.params == {
        "employeeName": "Ana Souza",
        "adjustmentKind": "Add",
        "workDate": "2026-12-10",
    }


async def test_refused_adjustment_notifies_nobody() -> None:
    scenario = adjustment_scenario()

    with pytest.raises(AdjustmentOutOfWindowError):
        await scenario.create_handler().handle(
            adjustments.add_command(work_date=adjustments.TODAY + timedelta(days=1))
        )

    assert scenario.notifications.requests == []


async def test_cancel_adjustment_notifies_nobody() -> None:
    scenario = adjustment_scenario()
    created = await scenario.create_handler().handle(adjustments.add_command())
    scenario.notifications.requests.clear()

    await scenario.cancel_handler().handle(
        CancelAdjustmentCommand(user_id=adjustments.ANA, adjustment_id=created.id)
    )

    assert scenario.notifications.requests == []


async def test_approve_notifies_requester_with_note() -> None:
    pending = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [pending])

    await scenario.approve_handler().handle(
        ApproveAdjustmentCommand(
            adjustment_id=pending.id, actor=admin_actor(decisions.ADMIN.id), note="  Ok  "
        )
    )

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.ADJUSTMENT_APPROVED
    assert request.recipient_ids == (decisions.ANA.id,)
    assert request.actor_id == decisions.ADMIN.id
    assert request.link == "/adjustments"
    assert request.params == {
        "adjustmentKind": "Add",
        "workDate": pending.work_date.isoformat(),
        "note": "Ok",
    }


async def test_approving_own_request_notifies_nobody() -> None:
    pending = decisions.add_exit(user_id=decisions.ADMIN.id)
    scenario = decisions.DecisionScenario(decisions.partial_day(decisions.ADMIN.id), [pending])

    with pytest.raises(CannotDecideOwnAdjustmentError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(
                adjustment_id=pending.id, actor=admin_actor(decisions.ADMIN.id), note=None
            )
        )

    assert scenario.notifications.requests == []


async def test_reject_notifies_requester_with_note() -> None:
    pending = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [pending])

    await scenario.reject_handler().handle(
        RejectAdjustmentCommand(
            adjustment_id=pending.id, actor=admin_actor(decisions.ADMIN.id), note="Sem prova"
        )
    )

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.ADJUSTMENT_REJECTED
    assert request.recipient_ids == (decisions.ANA.id,)
    assert request.params["note"] == "Sem prova"
    assert request.link == "/adjustments"


async def test_reject_of_missing_request_notifies_nobody() -> None:
    scenario = decisions.DecisionScenario()

    with pytest.raises(AdjustmentNotFoundError):
        await scenario.reject_handler().handle(
            RejectAdjustmentCommand(
                adjustment_id=uuid4(), actor=admin_actor(decisions.ADMIN.id), note="x"
            )
        )

    assert scenario.notifications.requests == []


async def test_create_absence_notifies_employee() -> None:
    scenario = absences.Scenario()

    await scenario.create_handler().handle(absences.create(date(2026, 12, 7), date(2026, 12, 9)))

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.ABSENCE_REGISTERED
    assert request.recipient_ids == (absences.ANA.id,)
    assert request.actor_id == absences.ADMIN.id
    assert request.link == "/absences"
    assert request.params == {
        "absenceKind": "MedicalCertificate",
        "startDate": "2026-12-07",
        "endDate": "2026-12-09",
    }


async def test_overlapping_absence_notifies_nobody() -> None:
    scenario = absences.Scenario([make_absence(absences.ANA.id, date(2026, 12, 7))])

    with pytest.raises(AbsenceOverlapError):
        await scenario.create_handler().handle(absences.create(date(2026, 12, 7)))

    assert scenario.notifications.requests == []


async def test_delete_absence_notifies_employee() -> None:
    absence = make_absence(absences.ANA.id, date(2026, 12, 7))
    scenario = absences.Scenario([absence])

    await scenario.delete_handler().handle(
        DeleteAbsenceCommand(absence_id=absence.id, actor_id=absences.ADMIN.id)
    )

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.ABSENCE_REMOVED
    assert request.recipient_ids == (absences.ANA.id,)
    assert request.params["startDate"] == "2026-12-07"
    assert request.link == "/absences"


async def test_deleting_missing_absence_notifies_nobody() -> None:
    scenario = absences.Scenario()

    with pytest.raises(AbsenceNotFoundError):
        await scenario.delete_handler().handle(DeleteAbsenceCommand(absence_id=uuid4()))

    assert scenario.notifications.requests == []


def hour_bank_handler(publisher: FakeNotificationPublisher) -> CreateHourBankEntryHandler:
    return CreateHourBankEntryHandler(
        InMemoryUserRepository([hour_bank.ANA, hour_bank.ADMIN]),
        InMemoryHourBankEntryRepository(),
        FixedClock(HOUR_BANK_NOW),
        RECIFE,
        FakeUnitOfWork(),
        FakeMonthLock(),
        FakeAuditLogger(),
        publisher,
    )


async def test_hour_bank_entry_notifies_employee() -> None:
    publisher = FakeNotificationPublisher()

    await hour_bank_handler(publisher).handle(hour_bank.command(kind=EntryKind.DEBIT, minutes=95))

    [request] = publisher.requests
    assert request.kind == NotificationKind.HOUR_BANK_ENTRY_REGISTERED
    assert request.recipient_ids == (hour_bank.ANA.id,)
    assert request.actor_id == hour_bank.ADMIN.id
    assert request.link == "/hour-bank"
    assert request.params == {
        "entryKind": "Debit",
        "minutes": 95,
        "workDate": HOUR_BANK_TODAY.isoformat(),
    }


async def test_future_hour_bank_entry_notifies_nobody() -> None:
    publisher = FakeNotificationPublisher()

    with pytest.raises(FutureEntryDateError):
        await hour_bank_handler(publisher).handle(
            hour_bank.command(work_date=HOUR_BANK_TODAY + timedelta(days=1))
        )

    assert publisher.requests == []


def schedule_handler(publisher: FakeNotificationPublisher, *users) -> UpsertScheduleHandler:
    return UpsertScheduleHandler(
        InMemoryUserRepository(list(users)),
        InMemoryScheduleRepository(),
        FixedClock(HOUR_BANK_NOW),
        FakeUnitOfWork(),
        FakeAuditLogger(),
        publisher,
    )


async def test_schedule_change_notifies_employee() -> None:
    employee = make_user()
    actor_id = uuid4()
    publisher = FakeNotificationPublisher()

    await schedule_handler(publisher, employee).handle(
        replace(schedules.upsert_command(employee.id, time(7, 5)), actor_id=actor_id)
    )

    [request] = publisher.requests
    assert request.kind == NotificationKind.SCHEDULE_CHANGED
    assert request.recipient_ids == (employee.id,)
    assert request.actor_id == actor_id
    assert request.link == "/profile"
    assert request.params == {"startTime": "07:05", "endTime": "16:00"}


async def test_schedule_of_unknown_user_notifies_nobody() -> None:
    publisher = FakeNotificationPublisher()

    with pytest.raises(UserNotFoundError):
        await schedule_handler(publisher).handle(schedules.upsert_command(uuid4()))

    assert publisher.requests == []


async def test_close_month_notifies_snapshot_employees() -> None:
    scenario = ClosureScenario(punches=ana_november())

    await scenario.close_handler().handle(
        CloseMonthCommand(month="2026-11", actor_id=CLOSURE_ADMIN.id)
    )

    [request] = scenario.notifications.requests
    assert request.kind == NotificationKind.MONTH_CLOSED
    assert request.recipient_ids == (CLOSURE_ANA.id,)
    assert request.actor_id == CLOSURE_ADMIN.id
    assert request.link == "/timesheet?month=2026-11"
    assert request.params == {"month": "2026-11"}


async def test_refused_closing_and_reopen_notify_nobody() -> None:
    scenario = ClosureScenario(punches=ana_november())

    with pytest.raises(MonthNotEndedError):
        await scenario.close_handler().handle(
            CloseMonthCommand(month="2026-12", actor_id=CLOSURE_ADMIN.id)
        )
    await scenario.close_handler().handle(
        CloseMonthCommand(month="2026-11", actor_id=CLOSURE_ADMIN.id)
    )
    scenario.notifications.requests.clear()
    await scenario.reopen_handler().handle(ReopenMonthCommand(month="2026-11"))

    assert scenario.notifications.requests == []


async def test_absence_in_closed_month_notifies_nobody() -> None:
    scenario = absences.Scenario()
    scenario.month_lock = FakeMonthLock("2026-12")

    with pytest.raises(MonthClosedError):
        await scenario.create_handler().handle(absences.create(date(2026, 12, 7)))

    assert scenario.notifications.requests == []


async def test_manager_outside_team_notifies_nobody() -> None:
    pending = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [pending])

    with pytest.raises(NotInTeamError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(
                adjustment_id=pending.id, actor=manager_actor(uuid4()), note=None
            )
        )

    assert scenario.notifications.requests == []
