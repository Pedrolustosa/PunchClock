from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.domain.registration_status import RegistrationStatus

PENDING_REGISTRATION_MESSAGE = "Cadastro enviado. Aguarde a aprovação do RH para entrar."


class RegistrationResponse(UserDto):
    registration_status: RegistrationStatus
    message: str = PENDING_REGISTRATION_MESSAGE
