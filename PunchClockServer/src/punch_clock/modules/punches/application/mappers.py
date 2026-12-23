from punch_clock.modules.punches.application.dtos.punch_dto import PunchDto
from punch_clock.modules.punches.domain.punch import Punch


def to_punch_dto(punch: Punch) -> PunchDto:
    return PunchDto(
        id=punch.id,
        type=punch.type,
        punched_at=punch.punched_at,
        work_date=punch.work_date,
    )
