from pydantic import Field

from punch_clock.modules.closures.domain.month_key import MONTH_PATTERN
from punch_clock.shared.schemas import CamelModel


class CloseMonthRequest(CamelModel):
    month: str = Field(pattern=MONTH_PATTERN)
