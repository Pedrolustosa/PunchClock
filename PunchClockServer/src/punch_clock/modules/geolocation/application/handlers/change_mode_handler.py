from punch_clock.modules.geolocation.application.commands.change_mode_command import (
    ChangeModeCommand,
)
from punch_clock.modules.geolocation.application.dtos.geolocation_settings_dto import (
    GeolocationSettingsDto,
)
from punch_clock.modules.geolocation.application.handlers.get_settings_handler import (
    build_settings_dto,
)
from punch_clock.modules.geolocation.application.ports.acknowledgement_repository import (
    AcknowledgementRepository,
)
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.domain.exceptions import NoActiveSiteError
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.shared.audit import AuditAction, AuditEvent, AuditLogger
from punch_clock.shared.unit_of_work import UnitOfWork


class ChangeModeHandler:
    def __init__(
        self,
        settings: GeolocationSettingsRepository,
        sites: WorkSiteRepository,
        acknowledgements: AcknowledgementRepository,
        unit_of_work: UnitOfWork,
        audit: AuditLogger,
    ) -> None:
        self._settings = settings
        self._sites = sites
        self._acknowledgements = acknowledgements
        self._unit_of_work = unit_of_work
        self._audit = audit

    async def handle(self, command: ChangeModeCommand) -> GeolocationSettingsDto:
        previous = await self._settings.get_mode()
        if command.mode == GeolocationMode.ENFORCE and await self._sites.count_active() == 0:
            raise NoActiveSiteError()
        await self._settings.set_mode(command.mode)
        await self._audit.record(
            AuditEvent.of(
                AuditAction.GEOLOCATION_MODE_CHANGED,
                None,
                command.actor_id,
                None,
                {"previousMode": previous, "mode": command.mode},
            )
        )
        await self._unit_of_work.commit()
        return await build_settings_dto(
            self._settings, self._acknowledgements, command.actor_id, command.mode
        )
