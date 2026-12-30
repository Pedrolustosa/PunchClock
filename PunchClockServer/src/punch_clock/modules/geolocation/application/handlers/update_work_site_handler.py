from punch_clock.modules.geolocation.application.commands.update_work_site_command import (
    UpdateWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.dtos.work_site_dto import WorkSiteDto
from punch_clock.modules.geolocation.application.mappers import (
    site_audit_details,
    to_work_site_dto,
)
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.domain.exceptions import (
    NoActiveSiteError,
    WorkSiteNameConflictError,
    WorkSiteNotFoundError,
)
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.work_site import WorkSite
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class UpdateWorkSiteHandler:
    def __init__(
        self,
        sites: WorkSiteRepository,
        settings: GeolocationSettingsRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._sites = sites
        self._settings = settings
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: UpdateWorkSiteCommand) -> WorkSiteDto:
        current = await self._sites.get(command.site_id)
        if current is None:
            raise WorkSiteNotFoundError()
        site = WorkSite(
            id=current.id,
            name=command.name,
            latitude=command.latitude,
            longitude=command.longitude,
            radius_meters=command.radius_meters,
            is_active=command.is_active,
        )
        if await self._sites.exists_name(site.name_normalized, except_id=site.id):
            raise WorkSiteNameConflictError()
        if current.is_active and not site.is_active:
            await ensure_other_active_site(self._sites, self._settings)
        await self._sites.update(site)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.WORK_SITE_UPDATED,
                site.id,
                command.actor_id,
                None,
                site_audit_details(site),
            )
        )
        await self._unit_of_work.commit()
        return to_work_site_dto(site)


async def ensure_other_active_site(
    sites: WorkSiteRepository, settings: GeolocationSettingsRepository
) -> None:
    if await settings.get_mode() == GeolocationMode.ENFORCE and await sites.count_active() <= 1:
        raise NoActiveSiteError()
