from punch_clock.shared.schemas import CamelModel


class RegistrationStatusResponse(CamelModel):
    enabled: bool
