from uuid import UUID, uuid4

import pytest

from punch_clock.modules.notifications.application.services.notification_publisher_service import (
    NotificationPublisherService,
)
from punch_clock.modules.notifications.domain.exceptions import UnsafeNotificationLinkError
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.notifications import NotificationKind, NotificationRequest
from tests.fakes import (
    FixedClock,
    InMemoryNotificationRepository,
    InMemoryUserRepository,
    make_user,
)
from tests.modules.notifications.helpers import NOW

ADMIN = make_user(email="admin@punchclock.dev", roles=(UserRole.ADMIN,))
OTHER_ADMIN = make_user(email="admin2@punchclock.dev", roles=(UserRole.ADMIN, UserRole.EMPLOYEE))
OLD_ADMIN = make_user(email="old@punchclock.dev", roles=(UserRole.ADMIN,), is_active=False)
MANAGER = make_user(email="manager@punchclock.dev", roles=(UserRole.MANAGER,))
OFF_MANAGER = make_user(email="off@punchclock.dev", roles=(UserRole.MANAGER,), is_active=False)
ANA = make_user(email="ana@punchclock.dev", manager_id=MANAGER.id)
BIA = make_user(email="bia@punchclock.dev", manager_id=OFF_MANAGER.id)
CAIO = make_user(email="caio@punchclock.dev")


class Scenario:
    def __init__(self, users: list[User] | None = None) -> None:
        self.users = InMemoryUserRepository(
            users
            if users is not None
            else [ADMIN, OTHER_ADMIN, OLD_ADMIN, MANAGER, OFF_MANAGER, ANA, BIA, CAIO]
        )
        self.notifications = InMemoryNotificationRepository()
        self.publisher = NotificationPublisherService(
            self.users, self.notifications, FixedClock(NOW)
        )

    def recipients(self) -> list[UUID]:
        return [item.user_id for item in self.notifications.notifications]


def direct(*recipients: UUID, actor: UUID | None = None, **changes: object) -> NotificationRequest:
    values: dict[str, object] = {
        "kind": NotificationKind.ABSENCE_REGISTERED,
        "params": {"absenceKind": "Vacation"},
        "link": "/absences",
        "actor_id": actor,
        "recipient_ids": recipients,
    }
    values.update(changes)
    return NotificationRequest(**values)


def requested(requester: UUID, actor: UUID | None = None) -> NotificationRequest:
    return NotificationRequest(
        kind=NotificationKind.ADJUSTMENT_REQUESTED,
        params={"employeeName": "Ana"},
        link="/adjustments/review/abc",
        actor_id=requester if actor is None else actor,
        approvers_of=requester,
    )


async def test_creates_one_notification_per_recipient_with_clock_time() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(direct(ANA.id, CAIO.id))

    assert scenario.recipients() == [ANA.id, CAIO.id]
    stored = scenario.notifications.notifications[0]
    assert stored.created_at == NOW
    assert stored.read_at is None
    assert stored.kind == NotificationKind.ABSENCE_REGISTERED
    assert stored.params == {"absenceKind": "Vacation"}
    assert stored.link == "/absences"


async def test_removes_actor_and_duplicates() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(direct(ANA.id, ADMIN.id, ANA.id, actor=ADMIN.id))

    assert scenario.recipients() == [ANA.id]


async def test_only_actor_creates_nothing() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(direct(ADMIN.id, actor=ADMIN.id))

    assert scenario.notifications.notifications == []


async def test_active_manager_is_the_approver() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(ANA.id))

    assert scenario.recipients() == [MANAGER.id]


async def test_inactive_manager_falls_back_to_active_admins() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(BIA.id))

    assert sorted(scenario.recipients()) == sorted([ADMIN.id, OTHER_ADMIN.id])


async def test_without_manager_active_admins_approve() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(CAIO.id))

    assert sorted(scenario.recipients()) == sorted([ADMIN.id, OTHER_ADMIN.id])


async def test_without_manager_hr_and_admins_approve() -> None:
    hr = make_user(email="rh@punchclock.dev", roles=(UserRole.HR,))
    scenario = Scenario([ADMIN, OLD_ADMIN, MANAGER, CAIO, hr])

    await scenario.publisher.publish(requested(CAIO.id))

    assert sorted(scenario.recipients()) == sorted([ADMIN.id, hr.id])


async def test_requester_is_never_its_own_approver() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(OTHER_ADMIN.id))

    assert scenario.recipients() == [ADMIN.id]


async def test_actor_is_removed_from_approvers() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(CAIO.id, actor=ADMIN.id))

    assert scenario.recipients() == [OTHER_ADMIN.id]


async def test_no_approvers_creates_nothing_without_error() -> None:
    scenario = Scenario([ANA, OLD_ADMIN])

    await scenario.publisher.publish(requested(ANA.id))

    assert scenario.notifications.notifications == []


async def test_note_is_truncated_to_200_characters() -> None:
    scenario = Scenario()
    params = {"adjustmentKind": "Add", "workDate": "2026-12-10", "note": "x" * 250}

    await scenario.publisher.publish(direct(ANA.id, params=params, link="/adjustments"))

    assert scenario.notifications.notifications[0].params["note"] == "x" * 200
    assert params["note"] == "x" * 250


async def test_missing_note_is_kept() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(direct(ANA.id, params={"note": None}))

    assert scenario.notifications.notifications[0].params == {"note": None}


@pytest.mark.parametrize("link", ["https://evil.example.com", "//evil.example.com", "absences"])
async def test_unsafe_link_is_rejected(link: str) -> None:
    scenario = Scenario()

    with pytest.raises(UnsafeNotificationLinkError):
        await scenario.publisher.publish(direct(ANA.id, link=link))

    assert scenario.notifications.notifications == []


async def test_dedupe_key_is_respected_per_user() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(direct(ANA.id, dedupe_key="Key:1"))
    await scenario.publisher.publish(direct(ANA.id, CAIO.id, dedupe_key="Key:1"))

    assert scenario.recipients() == [ANA.id, CAIO.id]
    assert all(item.dedupe_key == "Key:1" for item in scenario.notifications.notifications)


async def test_unknown_requester_falls_back_to_admins() -> None:
    scenario = Scenario()

    await scenario.publisher.publish(requested(uuid4()))

    assert sorted(scenario.recipients()) == sorted([ADMIN.id, OTHER_ADMIN.id])
