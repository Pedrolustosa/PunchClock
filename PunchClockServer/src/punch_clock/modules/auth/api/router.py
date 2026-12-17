from fastapi import APIRouter, status

from punch_clock.core.dependencies import (
    LoginHandlerDep,
    LogoutHandlerDep,
    RefreshTokenHandlerDep,
    RegisterHandlerDep,
)
from punch_clock.core.security import CurrentUserDep
from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.commands.logout_command import LogoutCommand
from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.requests.login_request import LoginRequest
from punch_clock.modules.auth.application.requests.logout_request import LogoutRequest
from punch_clock.modules.auth.application.requests.refresh_token_request import (
    RefreshTokenRequest,
)
from punch_clock.modules.auth.application.requests.register_request import RegisterRequest
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.users.application.dtos.user_dto import UserDto

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, handler: RegisterHandlerDep) -> UserDto:
    return await handler.handle(
        RegisterCommand(
            full_name=request.full_name,
            email=request.email,
            phone_number=request.phone_number,
            password=request.password,
            role=request.role,
        )
    )


@router.post("/login")
async def login(request: LoginRequest, handler: LoginHandlerDep) -> AuthResponse:
    return await handler.handle(LoginCommand(email=request.email, password=request.password))


@router.post("/refresh-token")
async def refresh_token(
    request: RefreshTokenRequest,
    handler: RefreshTokenHandlerDep,
) -> AuthResponse:
    return await handler.handle(RefreshTokenCommand(refresh_token=request.refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: LogoutRequest,
    current_user: CurrentUserDep,
    handler: LogoutHandlerDep,
) -> None:
    await handler.handle(
        LogoutCommand(user_id=current_user.user_id, refresh_token=request.refresh_token)
    )
