from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from punch_clock.core.config import Settings
from punch_clock.core.dependencies import (
    GetRegistrationStatusHandlerDep,
    LoginHandlerDep,
    LogoutHandlerDep,
    RefreshTokenHandlerDep,
    RegisterHandlerDep,
    SettingsDep,
)
from punch_clock.modules.auth.application.commands.login_command import LoginCommand
from punch_clock.modules.auth.application.commands.logout_command import LogoutCommand
from punch_clock.modules.auth.application.commands.refresh_token_command import (
    RefreshTokenCommand,
)
from punch_clock.modules.auth.application.commands.register_command import RegisterCommand
from punch_clock.modules.auth.application.queries.get_registration_status_query import (
    GetRegistrationStatusQuery,
)
from punch_clock.modules.auth.application.refresh_cookie import REFRESH_COOKIE
from punch_clock.modules.auth.application.requests.login_request import LoginRequest
from punch_clock.modules.auth.application.requests.register_request import RegisterRequest
from punch_clock.modules.auth.application.responses.auth_response import AuthResponse
from punch_clock.modules.auth.application.responses.registration_response import (
    RegistrationResponse,
)
from punch_clock.modules.auth.application.responses.registration_status_response import (
    RegistrationStatusResponse,
)
from punch_clock.modules.auth.application.responses.session_response import SessionResponse
from punch_clock.modules.auth.domain.exceptions import InvalidRefreshTokenError

REFRESH_COOKIE_PATH = "/api/auth"
SECONDS_PER_DAY = 86_400

router = APIRouter(prefix="/api/auth", tags=["Auth"])

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def client_address(request: Request) -> str | None:
    return request.client.host if request.client else None


def start_session(response: Response, auth: AuthResponse, settings: Settings) -> SessionResponse:
    response.set_cookie(
        REFRESH_COOKIE,
        auth.refresh_token,
        max_age=settings.refresh_token_expire_days * SECONDS_PER_DAY,
        path=REFRESH_COOKIE_PATH,
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return SessionResponse(access_token=auth.access_token, user=auth.user)


def end_session(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="strict",
    )


@router.get("/registration-status")
async def registration_status(
    handler: GetRegistrationStatusHandlerDep,
) -> RegistrationStatusResponse:
    return await handler.handle(GetRegistrationStatusQuery())


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest, http_request: Request, handler: RegisterHandlerDep
) -> RegistrationResponse:
    return await handler.handle(
        RegisterCommand(
            full_name=request.full_name,
            email=request.email,
            phone_number=request.phone_number,
            password=request.password,
            client_address=client_address(http_request),
        )
    )


@router.post("/login")
async def login(
    request: LoginRequest,
    http_request: Request,
    response: Response,
    handler: LoginHandlerDep,
    settings: SettingsDep,
) -> SessionResponse:
    auth = await handler.handle(
        LoginCommand(
            email=request.email,
            password=request.password,
            client_address=client_address(http_request),
        )
    )
    return start_session(response, auth, settings)


@router.post("/refresh-token")
async def refresh_token(
    response: Response,
    handler: RefreshTokenHandlerDep,
    settings: SettingsDep,
    refresh_cookie: RefreshCookie = None,
) -> SessionResponse:
    if not refresh_cookie:
        raise InvalidRefreshTokenError()
    auth = await handler.handle(RefreshTokenCommand(refresh_token=refresh_cookie))
    return start_session(response, auth, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    handler: LogoutHandlerDep,
    settings: SettingsDep,
    refresh_cookie: RefreshCookie = None,
) -> None:
    if refresh_cookie:
        await handler.handle(LogoutCommand(refresh_token=refresh_cookie))
    end_session(response, settings)
