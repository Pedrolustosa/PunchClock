from punch_clock.modules.holidays.application.commands.delete_holiday_command import (
    DeleteHolidayCommand,
)
from punch_clock.modules.holidays.application.ports.holiday_repository import (
    HolidayRepository,
)
from punch_clock.modules.holidays.domain.exceptions import HolidayNotFoundError
from punch_clock.shared.unit_of_work import UnitOfWork


class DeleteHolidayHandler:
    def __init__(self, holidays: HolidayRepository, unit_of_work: UnitOfWork) -> None:
        self._holidays = holidays
        self._unit_of_work = unit_of_work

    async def handle(self, command: DeleteHolidayCommand) -> None:
        holiday = await self._holidays.get_by_id(command.holiday_id)
        if holiday is None:
            raise HolidayNotFoundError()
        await self._holidays.delete(holiday)
        await self._unit_of_work.commit()
