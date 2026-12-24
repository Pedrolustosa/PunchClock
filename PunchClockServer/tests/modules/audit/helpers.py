from collections.abc import Iterator
from typing import Any

from punch_clock.shared.audit import AuditAction, AuditEvent
from tests.fakes import FakeAuditLogger


def only_event(audit: FakeAuditLogger, action: AuditAction) -> AuditEvent:
    assert len(audit.events) == 1, audit.events
    event = audit.events[0]
    assert event.action == action
    assert event.entity_type == action.entity_type
    return event


def walk(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from walk(item)
    elif isinstance(value, list | tuple | set | frozenset):
        for item in value:
            yield from walk(item)
    else:
        yield str(value)
