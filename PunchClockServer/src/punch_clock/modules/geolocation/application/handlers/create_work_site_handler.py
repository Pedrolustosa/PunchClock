from uuid import uuid4

from punch_clock.modules.geolocation.application.commands.create_work_site_command import (
    CreateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.dtos.work_site_dto import WorkSiteDto
from punch_clock.modules.geolocation.application.mappers import (
    site_audit_details,
    to_work_site_dto,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.domain.exceptions import (
    TooManyWorkSitesError,
    WorkSiteNameConflictError,
)
from punch_clock.modules.geolocation.domain.work_site import MAX_WORK_SITES, WorkSite
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class CreateWorkSiteHandler:
    def __init__(
        self, sites: WorkSiteRepository, unit_of_work: UnitOfWork, audit: AuditLogger
    ) -> None:
        self._sites = sites
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: CreateWorkSiteCommand) -> WorkSiteDto:
        site = WorkSite(
            id=uuid4(),
            name=command.name,
            latitude=command.latitude,
            longitude=command.longitude,
            radius_meters=command.radius_meters,
            is_active=command.is_active,
        )
        if await self._sites.count() >= MAX_WORK_SITES:
            raise TooManyWorkSitesError()
        if await self._sites.exists_name(site.name_normalized):
            raise WorkSiteNameConflictError()
        await self._sites.add(site)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.WORK_SITE_CREATED,
                site.id,
                command.actor_id,
                None,
                site_audit_details(site),
            )
        )
        await self._unit_of_work.commit()
        return to_work_site_dto(site)
