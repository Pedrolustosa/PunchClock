import inspect
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.audit.api import router as audit_router
from punch_clock.modules.audit.application.handlers.list_audit_actions_handler import (
    ListAuditActionsHandler,
)
from punch_clock.modules.audit.application.handlers.list_audit_logs_handler import (
    ListAuditLogsHandler,
)
from punch_clock.modules.audit.application.ports.audit_log_repository import AuditLogRepository
from punch_clock.modules.audit.application.queries.list_audit_actions_query import (
    ListAuditActionsQuery,
)
from punch_clock.modules.audit.application.queries.list_audit_logs_query import (
    ListAuditLogsQuery,
)
from punch_clock.modules.audit.application.requests.list_audit_logs_params import (
    ListAuditLogsParams,
)
from punch_clock.modules.audit.domain.audit_log import AuditLog
from punch_clock.modules.audit.infrastructure.audit_log_repository import (
    SqlAlchemyAuditLogRepository,
    escape_like,
)
from punch_clock.shared.audit import AuditAction, AuditLogger
from tests.fakes import InMemoryAuditLogRepository
from tests.modules.timesheets.helpers import RECIFE

BASE = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)


def make_log(
    occurred_at: datetime = BASE,
    action: AuditAction = AuditAction.HOLIDAY_CREATED,
    actor_name: str = "Alice Admin",
    actor_email: str | None = "admin@punchclock.dev",
    subject_name: str | None = None,
) -> AuditLog:
    return AuditLog(
        id=uuid4(),
        occurred_at=occurred_at,
        actor_id=uuid4(),
        actor_name=actor_name,
        actor_email=actor_email,
        action=action.value,
        entity_type=action.entity_type,
        entity_id=None,
        subject_user_id=None,
        subject_name=subject_name,
    )


def local(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=RECIFE).astimezone(UTC)


def query(**changes: object) -> ListAuditLogsQuery:
    values: dict[str, object] = {
        "date_from": None,
        "date_to": None,
        "entity_type": None,
        "action": None,
        "search": None,
        "page": 1,
        "page_size": 20,
        **changes,
    }
    return ListAuditLogsQuery(**values)


async def run(logs: list[AuditLog], **changes: object):
    handler = ListAuditLogsHandler(InMemoryAuditLogRepository(logs), RECIFE)
    return await handler.handle(query(**changes))


async def test_period_limits_are_inclusive_in_work_time_zone() -> None:
    first = date(2026, 12, 1)
    last = date(2026, 12, 10)
    before_start = make_log(local(first, 0, 0) - timedelta(minutes=30))
    at_start = make_log(local(first, 0, 0))
    late_on_last = make_log(local(last, 23, 30))
    next_day = make_log(local(last + timedelta(days=1), 0, 30))

    result = await run(
        [before_start, at_start, late_on_last, next_day], date_from=first, date_to=last
    )

    assert [item.id for item in result.items] == [late_on_last.id, at_start.id]
    assert late_on_last.occurred_at.date() == date(2026, 12, 11)


async def test_filters_by_entity_type_and_action() -> None:
    created = make_log(action=AuditAction.HOLIDAY_CREATED)
    removed = make_log(action=AuditAction.HOLIDAY_REMOVED)
    closed = make_log(action=AuditAction.MONTH_CLOSURE_CLOSED)

    by_entity = await run([created, removed, closed], entity_type="Holiday")
    by_action = await run([created, removed, closed], action="Holiday.Removed")

    assert {item.id for item in by_entity.items} == {created.id, removed.id}
    assert [item.id for item in by_action.items] == [removed.id]


@pytest.mark.parametrize(
    ("term", "expected"),
    [("alice", "actor"), ("BRUNO_100%@", "email"), ("souza", "subject"), ("100%", "email")],
)
async def test_search_matches_actor_email_and_subject(term: str, expected: str) -> None:
    logs = {
        "actor": make_log(actor_name="Alice Admin", actor_email="a@punchclock.dev"),
        "email": make_log(actor_name="Bruno", actor_email="bruno_100%@punchclock.dev"),
        "subject": make_log(actor_name="Carla", actor_email=None, subject_name="Ana Souza"),
    }

    result = await run(list(logs.values()), search=term)

    assert [item.id for item in result.items] == [logs[expected].id]


async def test_percent_is_matched_as_text() -> None:
    result = await run(
        [make_log(actor_name="Bruno", actor_email="bruno@punchclock.dev")], search="%"
    )

    assert result.items == []
    assert escape_like("50%_a\\") == "50\\%\\_a\\\\"


async def test_orders_by_most_recent_first() -> None:
    logs = [make_log(BASE + timedelta(minutes=offset)) for offset in (5, 30, 1)]

    result = await run(logs)

    assert [item.occurred_at for item in result.items] == sorted(
        (log.occurred_at for log in logs), reverse=True
    )


async def test_paginates_twenty_five_items_in_three_pages() -> None:
    logs = [make_log(BASE + timedelta(minutes=offset)) for offset in range(25)]

    pages = [await run(logs, page=page, page_size=10) for page in (1, 2, 3)]

    assert [len(page.items) for page in pages] == [10, 10, 5]
    assert {(page.total_items, page.total_pages) for page in pages} == {(25, 3)}
    assert pages[2].page == 3
    assert pages[0].items[0].occurred_at == BASE + timedelta(minutes=24)


async def test_actions_lists_the_whole_enum() -> None:
    result = await ListAuditActionsHandler().handle(ListAuditActionsQuery())

    assert [(item.action, item.entity_type) for item in result.items] == [
        (action.value, action.value.split(".")[0]) for action in AuditAction
    ]
    assert len(result.items) == 39
    assert ("Export.Generated", "Export") in {
        (item.action, item.entity_type) for item in result.items
    }


@pytest.mark.parametrize(
    "values",
    [
        {"dateFrom": "2026-12-10", "dateTo": "2026-12-01"},
        {"entityType": "Payroll"},
        {"action": "Holiday.Updated"},
        {"search": "x" * 101},
        {"page": 0},
        {"pageSize": 0},
        {"pageSize": 101},
    ],
)
def test_invalid_params_are_rejected(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ListAuditLogsParams.model_validate(values)


def test_params_defaults() -> None:
    params = ListAuditLogsParams.model_validate({"search": "  ana  "})

    assert (params.page, params.page_size, params.search) == (1, 20, "ana")


def public_methods(kind: type) -> set[str]:
    return {
        name for name, _ in inspect.getmembers(kind, inspect.isfunction) if not name.startswith("_")
    }


def test_audit_logs_are_immutable() -> None:
    retention = {"count_before", "delete_before"}
    assert public_methods(AuditLogRepository) == {"add", "search", *retention}
    assert public_methods(SqlAlchemyAuditLogRepository) == {"add", "search", *retention}
    assert public_methods(AuditLogger) == {"record"}
    assert {
        (method, route.path) for route in audit_router.router.routes for method in route.methods
    } == {("GET", "/api/audit-logs/actions"), ("GET", "/api/audit-logs")}
