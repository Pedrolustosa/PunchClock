from punch_clock.modules.absences.application.commands.delete_absence_command import (
    DeleteAbsenceCommand,
)
from punch_clock.modules.absences.application.ports.absence_repository import (
    AbsenceRepository,
)
from punch_clock.modules.absences.domain.exceptions import AbsenceNotFoundError
from punch_clock.shared.unit_of_work import UnitOfWork


class DeleteAbsenceHandler:
    def __init__(self, absences: AbsenceRepository, unit_of_work: UnitOfWork) -> None:
        self._absences = absences
        self._unit_of_work = unit_of_work

    async def handle(self, command: DeleteAbsenceCommand) -> None:
        absence = await self._absences.get_by_id(command.absence_id)
        if absence is None:
            raise AbsenceNotFoundError()
        await self._absences.delete(absence)
        await self._unit_of_work.commit()
