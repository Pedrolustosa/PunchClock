from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class NotificationKind(StrEnum):
    ADJUSTMENT_REQUESTED = "AdjustmentRequested"
    ADJUSTMENT_APPROVED = "AdjustmentApproved"
    ADJUSTMENT_REJECTED = "AdjustmentRejected"
    ABSENCE_REGISTERED = "AbsenceRegistered"
    ABSENCE_REMOVED = "AbsenceRemoved"
    HOUR_BANK_ENTRY_REGISTERED = "HourBankEntryRegistered"
    SCHEDULE_CHANGED = "ScheduleChanged"
    MONTH_CLOSED = "MonthClosed"
    INCOMPLETE_DAY = "IncompleteDay"


NotificationParams = dict[str, str | int | None]


@dataclass(frozen=True, slots=True)
class NotificationRequest:
    kind: NotificationKind
    params: NotificationParams
    link: str
    actor_id: UUID | None
    recipient_ids: tuple[UUID, ...] = ()
    approvers_of: UUID | None = None
    dedupe_key: str | None = None

    def __post_init__(self) -> None:
        if bool(self.recipient_ids) == (self.approvers_of is not None):
            raise ValueError("Inform either recipient_ids or approvers_of.")


class NotificationPublisher(Protocol):
    async def publish(self, request: NotificationRequest) -> None: ...
