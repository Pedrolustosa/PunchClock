from datetime import date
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
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotFoundError,
    AdjustmentNotPendingError,
    AdjustmentOutOfWindowError,
)
from punch_clock.modules.closures.application.commands.close_month_command import (
    CloseMonthCommand,
)
from punch_clock.modules.closures.application.commands.reopen_month_command import (
    ReopenMonthCommand,
)
from punch_clock.modules.closures.domain.exceptions import (
    ClosureNotFoundError,
    MonthAlreadyClosedError,
    MonthNotEndedError,
)
from punch_clock.modules.holidays.application.commands.create_holiday_command import (
    CreateHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.delete_holiday_command import (
    DeleteHolidayCommand,
)
from punch_clock.modules.holidays.application.commands.import_national_holidays_command import (
    ImportNationalHolidaysCommand,
)
from punch_clock.modules.holidays.application.handlers.create_holiday_handler import (
    CreateHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.delete_holiday_handler import (
    DeleteHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.import_national_holidays_handler import (
    ImportNationalHolidaysHandler,
)
from punch_clock.modules.holidays.domain.exceptions import (
    HolidayNotFoundError,
    InvalidHolidayError,
)
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.modules.hour_bank.application.commands.create_hour_bank_entry_command import (
    CreateHourBankEntryCommand,
)
from punch_clock.modules.hour_bank.application.handlers.create_hour_bank_entry_handler import (
    CreateHourBankEntryHandler,
)
from punch_clock.modules.hour_bank.domain.entry_kind import EntryKind
from punch_clock.modules.hour_bank.domain.exceptions import FutureEntryDateError
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.users.domain.exceptions import UserNotFoundError
from punch_clock.shared.audit import AuditAction
from punch_clock.shared.month_lock import MonthClosedError
from tests.fakes import (
    FakeAuditLogger,
    FakeMonthLock,
    FakeNotificationPublisher,
    FakeUnitOfWork,
    FixedClock,
    InMemoryHolidayRepository,
    InMemoryHourBankEntryRepository,
    InMemoryUserRepository,
    admin_actor,
)
from tests.modules.absences import test_absence_handlers as absences
from tests.modules.adjustments import decision_helpers as decisions
from tests.modules.adjustments import test_adjustment_handlers as adjustments
from tests.modules.adjustments.helpers import DAY, at
from tests.modules.audit.helpers import only_event
from tests.modules.closures.helpers import ADMIN, ANA, ClosureScenario, ana_november
from tests.modules.holidays.helpers import ADMIN_ID, NOW, make_holiday
from tests.modules.hour_bank.helpers import TODAY
from tests.modules.timesheets.helpers import RECIFE


async def test_adjustment_created_records_request_details() -> None:
    scenario = adjustments.Scenario(adjustments.incomplete_day())

    result = await scenario.create_handler().handle(adjustments.add_command())

    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_CREATED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(result.id),
        adjustments.ANA,
        adjustments.ANA,
    )
    assert event.details == {
        "kind": AdjustmentKind.ADD,
        "workDate": DAY,
        "punchType": PunchType.EXIT,
        "requestedAt": at(17),
        "hasNote": True,
        "noteLength": len("Esqueci de bater a saída"),
    }


async def test_adjustment_cancelled_records_kind_and_date() -> None:
    scenario = adjustments.Scenario(adjustments.incomplete_day())
    created = await scenario.create_handler().handle(adjustments.add_command())
    scenario.audit.events.clear()

    await scenario.cancel_handler().handle(
        CancelAdjustmentCommand(user_id=adjustments.ANA, adjustment_id=created.id)
    )

    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_CANCELLED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(created.id),
        adjustments.ANA,
        adjustments.ANA,
    )
    assert event.details == {"kind": AdjustmentKind.ADD, "workDate": DAY}


async def test_adjustment_failures_record_nothing() -> None:
    scenario = adjustments.Scenario(adjustments.incomplete_day())
    scenario.month_lock.closed_months.add("2026-12")

    with pytest.raises(MonthClosedError):
        await scenario.create_handler().handle(adjustments.add_command())
    with pytest.raises(AdjustmentOutOfWindowError):
        await scenario.create_handler().handle(adjustments.add_command(work_date=date(2026, 1, 5)))
    with pytest.raises(AdjustmentNotFoundError):
        await scenario.cancel_handler().handle(
            CancelAdjustmentCommand(user_id=adjustments.ANA, adjustment_id=uuid4())
        )

    assert scenario.audit.events == []


async def test_adjustment_approved_records_day_before_and_after() -> None:
    request = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [request])

    await scenario.approve_handler().handle(
        ApproveAdjustmentCommand(request.id, admin_actor(decisions.ADMIN.id), "  Ok  ")
    )

    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_APPROVED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(request.id),
        decisions.ADMIN.id,
        decisions.ANA.id,
    )
    assert set(event.details) == {
        "kind",
        "workDate",
        "hasNote",
        "noteLength",
        "dayBefore",
        "dayAfter",
    }
    assert (
        event.details["kind"],
        event.details["workDate"],
        event.details["hasNote"],
        event.details["noteLength"],
    ) == (AdjustmentKind.ADD, DAY, True, 2)
    before = [(PunchType.ENTRY, 8), (PunchType.LUNCH_START, 12), (PunchType.LUNCH_END, 13)]
    assert event.details["dayBefore"] == [
        {"type": kind, "punchedAt": at(hour)} for kind, hour in before
    ]
    assert event.details["dayAfter"] == [
        {"type": kind, "punchedAt": at(hour)} for kind, hour in [*before, (PunchType.EXIT, 17)]
    ]


async def test_adjustment_rejected_records_note() -> None:
    request = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [request])

    await scenario.reject_handler().handle(
        RejectAdjustmentCommand(request.id, admin_actor(decisions.ADMIN.id), "Sem comprovante")
    )

    event = only_event(scenario.audit, AuditAction.ADJUSTMENT_REJECTED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(request.id),
        decisions.ADMIN.id,
        decisions.ANA.id,
    )
    assert event.details == {
        "kind": AdjustmentKind.ADD,
        "workDate": DAY,
        "hasNote": True,
        "noteLength": len("Sem comprovante"),
    }


async def test_decision_failures_record_nothing() -> None:
    decided = decisions.add_exit(status=AdjustmentStatus.REJECTED)
    locked = decisions.add_exit()
    scenario = decisions.DecisionScenario(decisions.partial_day(), [decided, locked])

    with pytest.raises(AdjustmentNotPendingError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(decided.id, admin_actor(decisions.ADMIN.id), None)
        )
    with pytest.raises(AdjustmentNotFoundError):
        await scenario.reject_handler().handle(
            RejectAdjustmentCommand(uuid4(), admin_actor(decisions.ADMIN.id), "Não")
        )
    scenario.month_lock.closed_months.add("2026-12")
    with pytest.raises(MonthClosedError):
        await scenario.approve_handler().handle(
            ApproveAdjustmentCommand(locked.id, admin_actor(decisions.ADMIN.id), None)
        )
    with pytest.raises(MonthClosedError):
        await scenario.reject_handler().handle(
            RejectAdjustmentCommand(locked.id, admin_actor(decisions.ADMIN.id), "Não")
        )

    assert scenario.audit.events == []


async def test_absence_created_and_removed_record_period() -> None:
    scenario = absences.Scenario()

    created = await scenario.create_handler().handle(
        absences.create(date(2026, 12, 7), date(2026, 12, 9))
    )
    event = only_event(scenario.audit, AuditAction.ABSENCE_CREATED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(created.id),
        absences.ADMIN.id,
        absences.ANA.id,
    )
    assert set(event.details) == {"kind", "startDate", "endDate", "hasNote", "noteLength"}
    assert (event.details["startDate"], event.details["endDate"]) == (
        date(2026, 12, 7),
        date(2026, 12, 9),
    )

    scenario.audit.events.clear()
    await scenario.delete_handler().handle(
        DeleteAbsenceCommand(absence_id=created.id, actor_id=absences.ADMIN.id)
    )
    event = only_event(scenario.audit, AuditAction.ABSENCE_REMOVED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(created.id),
        absences.ADMIN.id,
        absences.ANA.id,
    )
    assert set(event.details) == {"kind", "startDate", "endDate"}


async def test_absence_failures_record_nothing() -> None:
    scenario = absences.Scenario()
    await scenario.create_handler().handle(absences.create(date(2026, 12, 7)))
    scenario.audit.events.clear()

    with pytest.raises(AbsenceOverlapError):
        await scenario.create_handler().handle(absences.create(date(2026, 12, 7)))
    with pytest.raises(UserNotFoundError):
        await scenario.create_handler().handle(absences.create(date(2026, 12, 8), user_id=uuid4()))
    with pytest.raises(AbsenceNotFoundError):
        await scenario.delete_handler().handle(
            DeleteAbsenceCommand(absence_id=uuid4(), actor_id=absences.ADMIN.id)
        )
    scenario.month_lock.closed_months.add("2026-11")
    with pytest.raises(MonthClosedError):
        await scenario.create_handler().handle(absences.create(date(2026, 11, 9)))

    assert scenario.audit.events == []


async def test_holiday_created_removed_and_imported() -> None:
    holidays = InMemoryHolidayRepository()
    audit = FakeAuditLogger()
    unit_of_work = FakeUnitOfWork()

    created = await CreateHolidayHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), audit
    ).handle(
        CreateHolidayCommand(
            day=date(2026, 12, 8), name="Aniversário", kind=HolidayKind.COMPANY, actor_id=ADMIN_ID
        )
    )
    event = only_event(audit, AuditAction.HOLIDAY_CREATED)
    expected = {"date": date(2026, 12, 8), "name": "Aniversário", "kind": HolidayKind.COMPANY}
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        str(created.id),
        ADMIN_ID,
        None,
        expected,
    )

    audit.events.clear()
    await DeleteHolidayHandler(holidays, unit_of_work, FakeMonthLock(), audit).handle(
        DeleteHolidayCommand(holiday_id=created.id, actor_id=ADMIN_ID)
    )
    event = only_event(audit, AuditAction.HOLIDAY_REMOVED)
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        str(created.id),
        ADMIN_ID,
        None,
        expected,
    )

    audit.events.clear()
    holidays.holidays[uuid4()] = make_holiday(date(2026, 12, 25), "Natal")
    await ImportNationalHolidaysHandler(
        holidays, FixedClock(NOW), unit_of_work, FakeMonthLock(), audit
    ).handle(ImportNationalHolidaysCommand(year=2026, actor_id=ADMIN_ID))
    event = only_event(audit, AuditAction.HOLIDAY_IMPORTED_NATIONAL)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (None, ADMIN_ID, None)
    assert event.details["year"] == 2026
    assert event.details["skipped"] == 1
    assert event.details["created"] + event.details["skipped"] > 1


async def test_holiday_failures_record_nothing() -> None:
    existing = make_holiday(date(2026, 11, 20))
    holidays = InMemoryHolidayRepository([existing])
    audit = FakeAuditLogger()
    create = CreateHolidayHandler(
        holidays, FixedClock(NOW), FakeUnitOfWork(), FakeMonthLock("2026-11"), audit
    )
    delete = DeleteHolidayHandler(holidays, FakeUnitOfWork(), FakeMonthLock("2026-11"), audit)

    with pytest.raises(MonthClosedError):
        await create.handle(
            CreateHolidayCommand(
                day=date(2026, 11, 2), name="Recesso", kind=HolidayKind.COMPANY, actor_id=ADMIN_ID
            )
        )
    with pytest.raises(InvalidHolidayError):
        await create.handle(
            CreateHolidayCommand(
                day=date(2026, 12, 2), name="X", kind=HolidayKind.COMPANY, actor_id=ADMIN_ID
            )
        )
    with pytest.raises(MonthClosedError):
        await delete.handle(DeleteHolidayCommand(holiday_id=existing.id, actor_id=ADMIN_ID))
    with pytest.raises(HolidayNotFoundError):
        await delete.handle(DeleteHolidayCommand(holiday_id=uuid4(), actor_id=ADMIN_ID))

    assert audit.events == []


def hour_bank_handler(
    audit: FakeAuditLogger, month_lock: FakeMonthLock
) -> CreateHourBankEntryHandler:
    return CreateHourBankEntryHandler(
        users=InMemoryUserRepository([ANA, ADMIN]),
        entries=InMemoryHourBankEntryRepository(),
        clock=FixedClock(NOW),
        time_zone=RECIFE,
        unit_of_work=FakeUnitOfWork(),
        month_lock=month_lock,
        audit=audit,
        notifications=FakeNotificationPublisher(),
    )


def entry_command(**overrides: object) -> CreateHourBankEntryCommand:
    values: dict[str, object] = {
        "user_id": ANA.id,
        "actor_id": ADMIN.id,
        "kind": EntryKind.DEBIT,
        "minutes": 90,
        "work_date": TODAY,
        "reason": "Folga",
        **overrides,
    }
    return CreateHourBankEntryCommand(**values)


async def test_hour_bank_entry_records_minutes_and_reason() -> None:
    audit = FakeAuditLogger()

    result = await hour_bank_handler(audit, FakeMonthLock()).handle(entry_command())

    event = only_event(audit, AuditAction.HOUR_BANK_ENTRY_CREATED)
    assert (event.entity_id, event.actor_id, event.subject_user_id) == (
        str(result.id),
        ADMIN.id,
        ANA.id,
    )
    assert event.details == {
        "kind": EntryKind.DEBIT,
        "minutes": 90,
        "workDate": TODAY,
        "hasNote": True,
        "noteLength": 5,
    }


async def test_hour_bank_failures_record_nothing() -> None:
    audit = FakeAuditLogger()
    handler = hour_bank_handler(audit, FakeMonthLock("2026-11"))

    with pytest.raises(FutureEntryDateError):
        await handler.handle(entry_command(work_date=date(2027, 1, 4)))
    with pytest.raises(UserNotFoundError):
        await handler.handle(entry_command(user_id=uuid4()))
    with pytest.raises(MonthClosedError):
        await handler.handle(entry_command(work_date=date(2026, 11, 10)))

    assert audit.events == []


async def test_month_closed_and_reopened() -> None:
    scenario = ClosureScenario(punches=ana_november())

    await scenario.close_handler().handle(CloseMonthCommand(month="2026-11", actor_id=ADMIN.id))
    event = only_event(scenario.audit, AuditAction.MONTH_CLOSURE_CLOSED)
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        "2026-11",
        ADMIN.id,
        None,
        {"month": "2026-11", "employeeCount": 1},
    )

    scenario.audit.events.clear()
    await scenario.reopen_handler().handle(ReopenMonthCommand(month="2026-11", actor_id=ADMIN.id))
    event = only_event(scenario.audit, AuditAction.MONTH_CLOSURE_REOPENED)
    assert (event.entity_id, event.actor_id, event.subject_user_id, event.details) == (
        "2026-11",
        ADMIN.id,
        None,
        {"month": "2026-11"},
    )


async def test_closure_failures_record_nothing() -> None:
    scenario = ClosureScenario(punches=ana_november())
    await scenario.close_handler().handle(CloseMonthCommand(month="2026-11", actor_id=ADMIN.id))
    scenario.audit.events.clear()

    with pytest.raises(MonthAlreadyClosedError):
        await scenario.close_handler().handle(CloseMonthCommand(month="2026-11", actor_id=ADMIN.id))
    with pytest.raises(MonthNotEndedError):
        await scenario.close_handler().handle(CloseMonthCommand(month="2026-12", actor_id=ADMIN.id))
    with pytest.raises(ClosureNotFoundError):
        await scenario.reopen_handler().handle(
            ReopenMonthCommand(month="2026-10", actor_id=ADMIN.id)
        )

    assert scenario.audit.events == []


class CommitAwareLogger(FakeAuditLogger):
    def __init__(self, unit_of_work: FakeUnitOfWork) -> None:
        super().__init__()
        self.unit_of_work = unit_of_work
        self.commits_at_record: list[int] = []

    async def record(self, event) -> None:
        self.commits_at_record.append(self.unit_of_work.commits)
        await super().record(event)


async def test_event_is_recorded_once_before_the_single_commit() -> None:
    scenario = absences.Scenario()
    logger = CommitAwareLogger(scenario.unit_of_work)
    scenario.audit = logger

    await scenario.create_handler().handle(absences.create(date(2026, 12, 7)))

    assert logger.commits_at_record == [0]
    assert scenario.unit_of_work.commits == 1
