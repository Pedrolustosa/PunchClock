from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from punch_clock.modules.geolocation.application.commands.purge_command import PurgeCommand
from punch_clock.modules.geolocation.application.dtos.purge_result_dto import PurgeResultDto
from punch_clock.modules.geolocation.application.ports.punch_location_repository import (
    PunchLocationRepository,
)
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.clock import Clock
from punch_clock.shared.unit_of_work import UnitOfWork


class PurgeHandler:
    def __init__(
        self,
        locations: PunchLocationRepository,
        clock: Clock,
        time_zone: ZoneInfo,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._locations = locations
        self._clock = clock
        self._time_zone = time_zone
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: PurgeCommand) -> PurgeResultDto:
        today = self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()
        count = await self._locations.purge_coordinates(
            today - timedelta(days=command.older_than_days)
        )
        await self._audit.record(
            AuditEvent.of(
                AuditAction.GEOLOCATION_PURGED,
                None,
                command.actor_id,
                None,
                {"olderThanDays": command.older_than_days, "count": count},
            )
        )
        await self._unit_of_work.commit()
        return PurgeResultDto(count=count)
