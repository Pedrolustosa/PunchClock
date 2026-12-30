from punch_clock.modules.punches.application.dtos.day_summary_dto import DaySummaryDto
from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.domain.day_summary import DaySummary
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.shared.geolocation import NOT_COLLECTED_SUMMARY, LocationSummary


def to_punch_dto(punch: Punch, location: LocationSummary | None = None) -> PunchDto:
    summary = location or NOT_COLLECTED_SUMMARY
    return PunchDto(
        id=punch.id,
        type=punch.type,
        punched_at=punch.punched_at,
        work_date=punch.work_date,
        origin=punch.origin,
        location_status=summary.status,
        location_site_name=summary.site_name,
    )


def to_day_summary_dto(summary: DaySummary) -> DaySummaryDto:
    return DaySummaryDto(
        status=summary.status,
        worked_seconds=int(summary.worked.total_seconds()),
        lunch_seconds=int(summary.lunch.total_seconds()),
        first_entry_at=summary.first_entry_at,
        last_punch_at=summary.last_punch_at,
    )
