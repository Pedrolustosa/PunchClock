from punch_clock.modules.punches.application.dtos.day_summary_dto import DaySummaryDto
from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.domain.day_summary import DaySummary
from punch_clock.modules.punches.domain.punch import Punch


def to_punch_dto(punch: Punch) -> PunchDto:
    return PunchDto(
        id=punch.id,
        type=punch.type,
        punched_at=punch.punched_at,
        work_date=punch.work_date,
        origin=punch.origin,
    )


def to_day_summary_dto(summary: DaySummary) -> DaySummaryDto:
    return DaySummaryDto(
        status=summary.status,
        worked_seconds=int(summary.worked.total_seconds()),
        lunch_seconds=int(summary.lunch.total_seconds()),
        first_entry_at=summary.first_entry_at,
        last_punch_at=summary.last_punch_at,
    )
