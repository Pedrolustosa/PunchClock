from punch_clock.modules.users.application.dtos.manager_dto import ManagerDto
from punch_clock.shared.schemas import CamelModel


class ManagersResponse(CamelModel):
    items: list[ManagerDto]
