from collections.abc import Mapping, Sequence
from operator import attrgetter
from uuid import UUID

from punch_clock.modules.hour_bank.application.dtos.hour_bank_entry_dto import HourBankEntryDto
from punch_clock.modules.hour_bank.application.dtos.month_balance_dto import MonthBalanceDto
from punch_clock.modules.hour_bank.application.responses.hour_bank_response import (
    HourBankResponse,
)
from punch_clock.modules.hour_bank.domain.hour_bank import HourBank
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
from punch_clock.modules.hour_bank.domain.month_balance import MonthBalance


def to_hour_bank_entry_dto(entry: HourBankEntry, created_by_name: str | None) -> HourBankEntryDto:
    return HourBankEntryDto(
        id=entry.id,
        work_date=entry.work_date,
        kind=entry.kind,
        minutes=entry.minutes,
        signed_seconds=entry.signed_seconds,
        reason=entry.reason,
        created_by=entry.created_by,
        created_by_name=created_by_name,
        created_at=entry.created_at,
    )


def to_month_balance_dto(balance: MonthBalance) -> MonthBalanceDto:
    return MonthBalanceDto(
        month=str(balance.month),
        calculated_seconds=balance.calculated_seconds,
        adjustments_seconds=balance.adjustments_seconds,
        balance_seconds=balance.balance_seconds,
        cumulative_seconds=balance.cumulative_seconds,
        is_closed=balance.is_closed,
    )


def to_hour_bank_response(
    user_id: UUID,
    full_name: str,
    time_zone: str,
    bank: HourBank,
    entries: Sequence[HourBankEntry],
    names: Mapping[UUID, str],
) -> HourBankResponse:
    newest_first = sorted(entries, key=attrgetter("work_date", "created_at"), reverse=True)
    return HourBankResponse(
        user_id=user_id,
        full_name=full_name,
        time_zone=time_zone,
        since=str(bank.since) if bank.since else None,
        balance_seconds=bank.balance_seconds,
        calculated_seconds=bank.calculated_seconds,
        adjustments_seconds=bank.adjustments_seconds,
        months=[to_month_balance_dto(month) for month in bank.months],
        entries=[
            to_hour_bank_entry_dto(entry, names.get(entry.created_by)) for entry in newest_first
        ],
    )
