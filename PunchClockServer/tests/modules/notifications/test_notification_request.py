from uuid import uuid4

import pytest

from punch_clock.shared.notifications import NotificationKind, NotificationRequest


def build(**changes: object) -> NotificationRequest:
    values: dict[str, object] = {
        "kind": NotificationKind.ABSENCE_REGISTERED,
        "params": {},
        "link": "/absences",
        "actor_id": None,
    }
    values.update(changes)
    return NotificationRequest(**values)


def test_accepts_recipients_only() -> None:
    recipient = uuid4()

    request = build(recipient_ids=(recipient,))

    assert request.recipient_ids == (recipient,)
    assert request.approvers_of is None


def test_accepts_approvers_only() -> None:
    requester = uuid4()

    assert build(approvers_of=requester).approvers_of == requester


def test_requires_one_target() -> None:
    with pytest.raises(ValueError):
        build()


def test_rejects_both_targets() -> None:
    with pytest.raises(ValueError):
        build(recipient_ids=(uuid4(),), approvers_of=uuid4())


def test_is_immutable() -> None:
    request = build(recipient_ids=(uuid4(),))

    with pytest.raises(AttributeError):
        request.link = "/other"
