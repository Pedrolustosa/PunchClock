from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.schemas import CamelModel


class AssignRoleRequest(CamelModel):
    role: UserRole
