from collections.abc import Sequence
from math import ceil

from punch_clock.modules.absences.application.dtos.absence_dto import AbsenceDto
from punch_clock.modules.absences.application.dtos.absence_employee_dto import (
    AbsenceEmployeeDto,
)
from punch_clock.modules.absences.application.responses.paged_absences_response import (
    PagedAbsencesResponse,
)
from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.users.application.ports.user_repository import UserRepository


def to_absence_dto(absence: Absence, employee: AbsenceEmployeeDto) -> AbsenceDto:
    return AbsenceDto(
        id=absence.id,
        user_id=absence.user_id,
        kind=absence.kind,
        start_date=absence.start_date,
        end_date=absence.end_date,
        total_days=absence.total_days,
        note=absence.note,
        created_at=absence.created_at,
        employee=employee,
    )


async def to_absence_dtos(absences: Sequence[Absence], users: UserRepository) -> list[AbsenceDto]:
    user_ids = {absence.user_id for absence in absences}
    people = await users.list_by_ids(user_ids) if user_ids else []
    employees = {
        user.id: AbsenceEmployeeDto(id=user.id, full_name=user.full_name, email=user.email)
        for user in people
    }
    return [to_absence_dto(absence, employees[absence.user_id]) for absence in absences]


async def to_paged_absences(
    absences: Sequence[Absence],
    total: int,
    page: int,
    page_size: int,
    users: UserRepository,
) -> PagedAbsencesResponse:
    return PagedAbsencesResponse(
        items=await to_absence_dtos(absences, users),
        page=page,
        page_size=page_size,
        total_items=total,
        total_pages=ceil(total / page_size),
    )
