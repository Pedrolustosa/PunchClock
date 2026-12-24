from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.hour_bank.application.hour_bank_calculation import HourBankCalculation


class HourBankProvider(Protocol):
    async def calculate(
        self, user_id: UUID, first_punch_date: date | None
    ) -> HourBankCalculation: ...
