from datetime import UTC
from zoneinfo import ZoneInfo

from punch_clock.modules.geolocation.application.dtos.punch_location_dto import PunchLocationDto
from punch_clock.modules.geolocation.application.dtos.work_site_dto import WorkSiteDto
from punch_clock.modules.geolocation.domain.punch_location import PunchLocationRecord
from punch_clock.modules.geolocation.domain.work_site import WorkSite


def to_work_site_dto(site: WorkSite) -> WorkSiteDto:
    return WorkSiteDto(
        id=site.id,
        name=site.name,
        latitude=site.latitude,
        longitude=site.longitude,
        radius_meters=site.radius_meters,
        is_active=site.is_active,
    )


def site_audit_details(site: WorkSite) -> dict[str, object]:
    return {"name": site.name, "radiusMeters": site.radius_meters, "isActive": site.is_active}


def to_punch_location_dto(
    record: PunchLocationRecord, employee_name: str, time_zone: ZoneInfo
) -> PunchLocationDto:
    location = record.location
    return PunchLocationDto(
        punch_id=location.punch_id,
        user_id=location.user_id,
        employee_name=employee_name,
        work_date=location.work_date,
        punched_at=record.punched_at,
        local_time=record.punched_at.astimezone(UTC).astimezone(time_zone).strftime("%H:%M"),
        punch_type=record.punch_type,
        status=location.status,
        site_name=location.site_name,
        distance_meters=location.distance_meters,
        accuracy_meters=location.accuracy_meters,
        latitude=location.latitude,
        longitude=location.longitude,
    )
