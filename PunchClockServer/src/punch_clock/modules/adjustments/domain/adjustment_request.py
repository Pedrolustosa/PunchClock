from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Self
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentNotPendingError,
    InvalidAdjustmentError,
)
from punch_clock.modules.punches.application.day_validation import PunchType

MIN_REASON_LENGTH = 5
MAX_REASON_LENGTH = 300
MIN_REJECTION_NOTE_LENGTH = 3
MAX_DECISION_NOTE_LENGTH = 300


@dataclass(frozen=True, slots=True)
class AdjustmentRequest:
    id: UUID
    user_id: UUID
    work_date: date
    kind: AdjustmentKind
    punch_type: PunchType | None
    punch_id: UUID | None
    requested_at: datetime | None
    reason: str
    status: AdjustmentStatus
    created_at: datetime
    updated_at: datetime
    decided_by: UUID | None = None
    decided_at: datetime | None = None
    decision_note: str | None = None

    def __post_init__(self) -> None:
        if self.kind == AdjustmentKind.ADD:
            if self.punch_type is None:
                raise InvalidAdjustmentError("The punch type is required to add a punch.")
            if self.punch_id is not None:
                raise InvalidAdjustmentError("A punch id cannot be informed to add a punch.")
        elif self.status == AdjustmentStatus.PENDING and self.punch_id is None:
            raise InvalidAdjustmentError("The punch to adjust is required.")

        if self.kind == AdjustmentKind.REMOVE:
            if self.requested_at is not None:
                raise InvalidAdjustmentError("A time cannot be informed to remove a punch.")
        elif self.requested_at is None:
            raise InvalidAdjustmentError("The requested time is required.")

        if self.reason != self.reason.strip() or not (
            MIN_REASON_LENGTH <= len(self.reason) <= MAX_REASON_LENGTH
        ):
            raise InvalidAdjustmentError(
                f"The reason must have between {MIN_REASON_LENGTH} and "
                f"{MAX_REASON_LENGTH} characters."
            )

    def cancel(self, now: datetime) -> Self:
        if self.status != AdjustmentStatus.PENDING:
            raise AdjustmentNotPendingError()
        return replace(self, status=AdjustmentStatus.CANCELLED, updated_at=now)

    def approve(self, by: UUID, now: datetime, note: str | None) -> Self:
        cleaned = (note or "").strip() or None
        if cleaned is not None and len(cleaned) > MAX_DECISION_NOTE_LENGTH:
            raise InvalidAdjustmentError(
                f"The note must have at most {MAX_DECISION_NOTE_LENGTH} characters.",
                field="note",
            )
        return self._decide(AdjustmentStatus.APPROVED, by, now, cleaned)

    def reject(self, by: UUID, now: datetime, note: str | None) -> Self:
        cleaned = (note or "").strip()
        if not MIN_REJECTION_NOTE_LENGTH <= len(cleaned) <= MAX_DECISION_NOTE_LENGTH:
            raise InvalidAdjustmentError(
                f"The note must have between {MIN_REJECTION_NOTE_LENGTH} and "
                f"{MAX_DECISION_NOTE_LENGTH} characters.",
                field="note",
            )
        return self._decide(AdjustmentStatus.REJECTED, by, now, cleaned)

    def _decide(self, status: AdjustmentStatus, by: UUID, now: datetime, note: str | None) -> Self:
        if self.status != AdjustmentStatus.PENDING:
            raise AdjustmentNotPendingError("decided")
        return replace(
            self,
            status=status,
            decided_by=by,
            decided_at=now,
            decision_note=note,
            updated_at=now,
        )
