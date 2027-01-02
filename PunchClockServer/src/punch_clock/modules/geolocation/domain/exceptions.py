from typing import ClassVar

from punch_clock.modules.geolocation.domain.work_site import MAX_WORK_SITES
from punch_clock.shared.exceptions import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ProblemParams,
    UnprocessableError,
)

LOCATION_FIELD_REQUIRED = "LocationRequired"
LOCATION_FIELD_NOTICE_REQUIRED = "LocationNoticeRequired"
LOCATION_FIELD_LOW_ACCURACY = "LocationLowAccuracy"
LOCATION_FIELD_OUTSIDE_SITE = "LocationOutsideSite"


class WorkSiteNotFoundError(NotFoundError):
    code: ClassVar[str] = "geolocation.site_not_found"

    def __init__(self) -> None:
        super().__init__("Work site not found.")


class WorkSiteNameConflictError(ConflictError):
    code: ClassVar[str] = "geolocation.site_name_taken"

    def __init__(self) -> None:
        super().__init__("A work site with this name already exists.", field="name")


class TooManyWorkSitesError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.too_many_sites"

    def __init__(self) -> None:
        super().__init__(f"No more than {MAX_WORK_SITES} work sites can be registered.")

    @property
    def params(self) -> ProblemParams:
        return {"maxSites": MAX_WORK_SITES}


class NoActiveSiteError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.no_active_site"

    def __init__(self) -> None:
        super().__init__("The 'Enforce' mode requires at least one active work site.")


class LocationRequiredError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.location_required"

    def __init__(self) -> None:
        super().__init__(
            "The location is required to register the punch.", field=LOCATION_FIELD_REQUIRED
        )


class LocationNoticeRequiredError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.notice_required"

    def __init__(self) -> None:
        super().__init__(
            "Confirm the location notice to register the punch.",
            field=LOCATION_FIELD_NOTICE_REQUIRED,
        )


class LocationLowAccuracyError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.low_accuracy"

    def __init__(self) -> None:
        super().__init__("The location accuracy is too low.", field=LOCATION_FIELD_LOW_ACCURACY)


class LocationOutsideSiteError(BusinessRuleError):
    code: ClassVar[str] = "geolocation.outside_site"

    def __init__(self) -> None:
        super().__init__("You are outside an allowed work site.", field=LOCATION_FIELD_OUTSIDE_SITE)


class InvalidLocationPeriodError(UnprocessableError):
    code: ClassVar[str] = "geolocation.invalid_period"

    def __init__(self, message: str, field: str = "to") -> None:
        super().__init__(message, field=field)
