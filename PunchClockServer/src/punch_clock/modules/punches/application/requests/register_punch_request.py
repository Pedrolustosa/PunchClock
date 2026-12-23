from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.shared.schemas import CamelModel


class RegisterPunchRequest(CamelModel):
    type: PunchType
