from collections.abc import Mapping
from datetime import date
from typing import Protocol
from uuid import UUID

from punch_clock.modules.hour_bank.application.hour_bank_calculation import HourBankCalculation


class HourBankProvider(Protocol):
    async def calculate_many(
        self, first_punch_dates: Mapping[UUID, date | None]
    ) -> dict[UUID, HourBankCalculation]: ...
