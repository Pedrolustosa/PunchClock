from punch_clock.shared.schemas import CamelModel


class SetEmployeeActiveRequest(CamelModel):
    is_active: bool
