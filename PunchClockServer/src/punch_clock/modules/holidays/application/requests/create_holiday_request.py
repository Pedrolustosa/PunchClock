import datetime
from typing import Annotated

from pydantic import StringConstraints

from punch_clock.modules.holidays.domain.holiday import MAX_NAME_LENGTH, MIN_NAME_LENGTH
from punch_clock.modules.holidays.domain.holiday_kind import HolidayKind
from punch_clock.shared.schemas import CamelModel

HolidayName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=MIN_NAME_LENGTH, max_length=MAX_NAME_LENGTH
    ),
]


class CreateHolidayRequest(CamelModel):
    date: datetime.date
    name: HolidayName
    kind: HolidayKind
