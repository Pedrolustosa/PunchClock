from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Self
from uuid import UUID

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import (
    AdjustmentAlreadyDecidedError,
    AdjustmentNoteTooLongError,
    AdjustmentNotPendingError,
    AdjustmentPunchIdNotAllowedError,
    AdjustmentPunchTypeRequiredError,
    AdjustmentReasonLengthError,
    AdjustmentRejectionNoteLengthError,
    AdjustmentTargetRequiredError,
    AdjustmentTimeNotAllowedError,
    AdjustmentTimeRequiredError,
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
                raise AdjustmentPunchTypeRequiredError()
            if self.punch_id is not None:
                raise AdjustmentPunchIdNotAllowedError()
        elif self.status == AdjustmentStatus.PENDING and self.punch_id is None:
            raise AdjustmentTargetRequiredError()

        if self.kind == AdjustmentKind.REMOVE:
            if self.requested_at is not None:
                raise AdjustmentTimeNotAllowedError()
        elif self.requested_at is None:
            raise AdjustmentTimeRequiredError()

        if self.reason != self.reason.strip() or not (
            MIN_REASON_LENGTH <= len(self.reason) <= MAX_REASON_LENGTH
        ):
            raise AdjustmentReasonLengthError(MIN_REASON_LENGTH, MAX_REASON_LENGTH)

    def cancel(self, now: datetime) -> Self:
        if self.status != AdjustmentStatus.PENDING:
            raise AdjustmentNotPendingError()
        return replace(self, status=AdjustmentStatus.CANCELLED, updated_at=now)

    def approve(self, by: UUID, now: datetime, note: str | None) -> Self:
        cleaned = (note or "").strip() or None
        if cleaned is not None and len(cleaned) > MAX_DECISION_NOTE_LENGTH:
            raise AdjustmentNoteTooLongError(MAX_DECISION_NOTE_LENGTH)
        return self._decide(AdjustmentStatus.APPROVED, by, now, cleaned)

    def reject(self, by: UUID, now: datetime, note: str | None) -> Self:
        cleaned = (note or "").strip()
        if not MIN_REJECTION_NOTE_LENGTH <= len(cleaned) <= MAX_DECISION_NOTE_LENGTH:
            raise AdjustmentRejectionNoteLengthError(
                MIN_REJECTION_NOTE_LENGTH, MAX_DECISION_NOTE_LENGTH
            )
        return self._decide(AdjustmentStatus.REJECTED, by, now, cleaned)

    def _decide(self, status: AdjustmentStatus, by: UUID, now: datetime, note: str | None) -> Self:
        if self.status != AdjustmentStatus.PENDING:
            raise AdjustmentAlreadyDecidedError()
        return replace(
            self,
            status=status,
            decided_by=by,
            decided_at=now,
            decision_note=note,
            updated_at=now,
        )
