from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from punch_clock.core.dependencies import AuthenticateHandlerDep
from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.modules.auth.application.queries.authenticate_query import AuthenticateQuery
from punch_clock.modules.auth.domain.exceptions import AuthenticationRequiredError
from punch_clock.modules.users.domain.user_role import UserRole
from punch_clock.shared.exceptions import ForbiddenError
from punch_clock.shared.team_access import Actor

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    handler: AuthenticateHandlerDep,
) -> AuthenticatedUser:
    if credentials is None:
        raise AuthenticationRequiredError()
    return await handler.handle(AuthenticateQuery(access_token=credentials.credentials))


CurrentUserDep = Annotated[AuthenticatedUser, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[AuthenticatedUser], Awaitable[AuthenticatedUser]]:
    required = {role.value for role in roles}

    async def dependency(user: CurrentUserDep) -> AuthenticatedUser:
        if required.isdisjoint(user.roles):
            raise ForbiddenError("You do not have permission to perform this action.")
        return user

    return dependency


async def get_actor(user: CurrentUserDep) -> Actor:
    return Actor(user_id=user.user_id, roles=frozenset(user.roles))


ActorDep = Annotated[Actor, Depends(get_actor)]
