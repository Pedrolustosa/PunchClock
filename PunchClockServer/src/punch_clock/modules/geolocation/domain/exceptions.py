from punch_clock.modules.geolocation.domain.work_site import MAX_WORK_SITES
from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    UnprocessableError,
)

LOCATION_FIELD_REQUIRED = "LocationRequired"
LOCATION_FIELD_NOTICE_REQUIRED = "LocationNoticeRequired"
LOCATION_FIELD_LOW_ACCURACY = "LocationLowAccuracy"
LOCATION_FIELD_OUTSIDE_SITE = "LocationOutsideSite"


class WorkSiteNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Work site not found.")


class WorkSiteNameConflictError(ConflictError):
    def __init__(self) -> None:
        super().__init__("A work site with this name already exists.", field="name")


class TooManyWorkSitesError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(f"No more than {MAX_WORK_SITES} work sites can be registered.")


class NoActiveSiteError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("The 'Enforce' mode requires at least one active work site.")


class LocationRequiredError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "A localização é obrigatória para registrar o ponto.", field=LOCATION_FIELD_REQUIRED
        )


class LocationNoticeRequiredError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "Confirme o aviso de localização para registrar o ponto.",
            field=LOCATION_FIELD_NOTICE_REQUIRED,
        )


class LocationLowAccuracyError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__("A precisão da localização está baixa.", field=LOCATION_FIELD_LOW_ACCURACY)


class LocationOutsideSiteError(BusinessRuleError):
    def __init__(self) -> None:
        super().__init__(
            "Você está fora de um local de trabalho permitido.", field=LOCATION_FIELD_OUTSIDE_SITE
        )


class InvalidLocationPeriodError(UnprocessableError):
    def __init__(self, message: str, field: str = "to") -> None:
        super().__init__(message, field=field)
