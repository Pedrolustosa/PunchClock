from datetime import UTC
from uuid import UUID, uuid4

from punch_clock.modules.audit.application.ports.audit_log_repository import AuditLogRepository
from punch_clock.modules.audit.domain.audit_log import AuditLog
from punch_clock.modules.audit.domain.json_safe import to_json_safe
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.audit import AuditEvent
from punch_clock.shared.clock import Clock

SYSTEM_ACTOR = "System"


class AuditLoggerService:
    def __init__(self, users: UserRepository, logs: AuditLogRepository, clock: Clock) -> None:
        self._users = users
        self._logs = logs
        self._clock = clock

    async def record(self, event: AuditEvent) -> None:
        people = await self._load({event.actor_id, event.subject_user_id})
        actor = people.get(event.actor_id) if event.actor_id else None
        subject = people.get(event.subject_user_id) if event.subject_user_id else None
        details = to_json_safe(event.details)
        await self._logs.add(
            AuditLog(
                id=uuid4(),
                occurred_at=self._clock.now().astimezone(UTC),
                actor_id=event.actor_id,
                actor_name=actor.full_name if actor else SYSTEM_ACTOR,
                actor_email=actor.email if actor else None,
                action=str(event.action),
                entity_type=event.entity_type,
                entity_id=event.entity_id,
                subject_user_id=event.subject_user_id,
                subject_name=subject.full_name if subject else None,
                details=details if isinstance(details, dict) else {},
            )
        )

    async def _load(self, user_ids: set[UUID | None]) -> dict[UUID, User]:
        people: dict[UUID, User] = {}
        for user_id in user_ids:
            if user_id is None:
                continue
            user = await self._users.get_by_id(user_id)
            if user is not None:
                people[user_id] = user
        return people
