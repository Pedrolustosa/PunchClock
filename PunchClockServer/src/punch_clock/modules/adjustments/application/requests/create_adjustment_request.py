from datetime import date, time
from typing import Annotated, Self
from uuid import UUID

from pydantic import StringConstraints, model_validator

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import (
    MAX_REASON_LENGTH,
    MIN_REASON_LENGTH,
)
from punch_clock.modules.punches.application.day_validation import PunchType
from punch_clock.shared.schemas import CamelModel

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"

Reason = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=MIN_REASON_LENGTH,
        max_length=MAX_REASON_LENGTH,
    ),
]
RequestedTime = Annotated[str, StringConstraints(pattern=TIME_PATTERN)]

FIELDS_BY_KIND: dict[AdjustmentKind, tuple[tuple[str, ...], tuple[str, ...]]] = {
    AdjustmentKind.ADD: (("punch_type", "requested_time"), ("punch_id",)),
    AdjustmentKind.CHANGE: (("punch_id", "requested_time"), ("punch_type",)),
    AdjustmentKind.REMOVE: (("punch_id",), ("punch_type", "requested_time")),
}

ALIASES = {"punch_type": "punchType", "punch_id": "punchId", "requested_time": "requestedTime"}


class CreateAdjustmentRequest(CamelModel):
    kind: AdjustmentKind
    work_date: date
    punch_type: PunchType | None = None
    punch_id: UUID | None = None
    requested_time: RequestedTime | None = None
    reason: Reason

    @model_validator(mode="after")
    def check_fields_by_kind(self) -> Self:
        required, forbidden = FIELDS_BY_KIND[self.kind]
        for name in required:
            if getattr(self, name) is None:
                raise ValueError(f"'{ALIASES[name]}' is required for '{self.kind}'.")
        for name in forbidden:
            if getattr(self, name) is not None:
                raise ValueError(f"'{ALIASES[name]}' cannot be sent for '{self.kind}'.")
        return self

    @property
    def requested_wall_time(self) -> time | None:
        return time.fromisoformat(self.requested_time) if self.requested_time else None
