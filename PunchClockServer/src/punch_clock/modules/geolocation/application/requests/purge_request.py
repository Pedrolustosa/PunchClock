from pydantic import Field

from punch_clock.shared.schemas import CamelModel

MIN_PURGE_DAYS = 30
MAX_PURGE_DAYS = 3650


class PurgeRequest(CamelModel):
    older_than_days: int = Field(ge=MIN_PURGE_DAYS, le=MAX_PURGE_DAYS, strict=True)
