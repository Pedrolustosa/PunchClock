from dataclasses import dataclass

from punch_clock.modules.hour_bank.domain.hour_bank import HourBank
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry


@dataclass(frozen=True, slots=True)
class HourBankCalculation:
    bank: HourBank
    entries: list[HourBankEntry]
