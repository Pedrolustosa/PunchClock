from punch_clock.modules.geolocation.application.commands.delete_work_site_command import (
    DeleteWorkSiteCommand,
)
from punch_clock.modules.geolocation.application.handlers.update_work_site_handler import (
    ensure_other_active_site,
)
from punch_clock.modules.geolocation.application.mappers import site_audit_details
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.domain.exceptions import WorkSiteNotFoundError
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class DeleteWorkSiteHandler:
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

    async def handle(self, command: DeleteWorkSiteCommand) -> None:
        site = await self._sites.get(command.site_id)
        if site is None:
            raise WorkSiteNotFoundError()
        if site.is_active:
            await ensure_other_active_site(self._sites, self._settings)
        await self._sites.delete(site)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.WORK_SITE_DELETED,
                site.id,
                command.actor_id,
                None,
                site_audit_details(site),
            )
        )
        await self._unit_of_work.commit()
