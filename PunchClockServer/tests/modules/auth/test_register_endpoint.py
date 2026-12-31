import httpx
from fastapi import FastAPI

from punch_clock.core.dependencies import get_register_handler
from punch_clock.modules.auth.api.router import router
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import (
    FakeAuditLogger,
    FakePasswordHasher,
    FakeUnitOfWork,
    InMemoryRoleRepository,
    InMemoryUserRepository,
    open_limiter,
)


async def test_requested_role_is_ignored_on_public_registration() -> None:
    users = InMemoryUserRepository()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_register_handler] = lambda: RegisterHandler(
        users,
        InMemoryRoleRepository(),
        FakePasswordHasher(),
        FakeUnitOfWork(),
        FakeAuditLogger(),
        open_limiter(),
        enabled=True,
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/auth/register",
            json={
                "fullName": "Jane Roe",
                "email": "jane@punchclock.dev",
                "password": "Secret123",
                "role": "Admin",
                "roles": ["Admin"],
            },
        )

    stored = await users.get_by_email("jane@punchclock.dev")
    assert response.status_code == 201
    assert response.json()["roles"] == ["Employee"]
    assert stored is not None
    assert stored.roles == (UserRole.EMPLOYEE,)
