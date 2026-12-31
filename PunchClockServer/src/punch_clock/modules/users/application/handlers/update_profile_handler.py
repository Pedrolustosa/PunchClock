from dataclasses import replace

from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.users.application.commands.update_profile_command import (
    UpdateProfileCommand,
)
from punch_clock.modules.users.application.dtos.user_dto import UserDto
from punch_clock.modules.users.application.mappers import to_user_dto
from punch_clock.modules.users.application.ports.session_revoker import SessionRevoker
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.exceptions import (
    CurrentPasswordRequiredError,
    InvalidCurrentPasswordError,
    UserNotFoundError,
)
from punch_clock.shared.text import normalize_optional
from punch_clock.shared.unit_of_work import UnitOfWork


class UpdateProfileHandler:
    def __init__(
        self,
        users: UserRepository,
        hasher: PasswordHasher,
        sessions: SessionRevoker,
        unit_of_work: UnitOfWork,
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._sessions = sessions
        self._unit_of_work = unit_of_work

    async def handle(self, command: UpdateProfileCommand) -> UserDto:
        user = await self._users.get_by_id(command.user_id)
        if user is None:
            raise UserNotFoundError()

        password_hash = user.password_hash
        if command.new_password:
            if not command.current_password:
                raise CurrentPasswordRequiredError()
            if not await self._hasher.verify(command.current_password, user.password_hash):
                raise InvalidCurrentPasswordError()
            password_hash = await self._hasher.hash(command.new_password)

        updated = replace(
            user,
            full_name=command.full_name.strip(),
            phone_number=normalize_optional(command.phone_number),
            password_hash=password_hash,
        )
        await self._users.update(updated)
        if command.new_password:
            await self._sessions.revoke_others(user.id, command.refresh_token)
        await self._unit_of_work.commit()
        return to_user_dto(updated)
