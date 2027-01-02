from uuid import uuid4

import pytest
from fastapi import APIRouter
from fastapi.routing import APIRoute

import punch_clock.main as main
from punch_clock.modules.auth.application.dtos.authenticated_user import AuthenticatedUser
from punch_clock.shared.exceptions import ForbiddenError

MANAGER_ROUTES = {
    ("GET", "/api/employees"),
    ("GET", "/api/employees/{employee_id}"),
    ("GET", "/api/timesheets/{user_id}"),
    ("GET", "/api/hour-bank/{user_id}"),
    ("GET", "/api/adjustments"),
    ("GET", "/api/adjustments/pending-count"),
    ("GET", "/api/adjustments/{adjustment_id}"),
    ("POST", "/api/adjustments/{adjustment_id}/approve"),
    ("POST", "/api/adjustments/{adjustment_id}/reject"),
    ("GET", "/api/reports/filters"),
    ("GET", "/api/reports/monthly-summary"),
    ("GET", "/api/reports/occurrences"),
    ("GET", "/api/reports/hour-bank-balances"),
    ("GET", "/api/exports/timesheet/{user_id}"),
    ("GET", "/api/exports/reports/monthly-summary"),
    ("GET", "/api/exports/reports/occurrences"),
    ("GET", "/api/exports/reports/hour-bank-balances"),
    ("GET", "/api/team-dashboard/today"),
    ("GET", "/api/team-dashboard/summary"),
    ("GET", "/api/inconsistencies"),
    ("POST", "/api/inconsistencies/dismiss"),
    ("DELETE", "/api/inconsistencies/dismiss"),
    ("POST", "/api/inconsistencies/explain"),
    ("GET", "/api/punch-locations"),
}

ADMIN_ONLY_ROUTES = {
    ("GET", "/api/audit-logs"),
    ("GET", "/api/audit-logs/actions"),
    ("POST", "/api/users/{user_id}/roles"),
    ("DELETE", "/api/users/{user_id}/roles/{role}"),
    ("PUT", "/api/employees/{employee_id}/active"),
    ("POST", "/api/employees/{employee_id}/anonymize"),
    ("GET", "/api/work-sites"),
    ("POST", "/api/work-sites"),
    ("PUT", "/api/work-sites/{site_id}"),
    ("DELETE", "/api/work-sites/{site_id}"),
    ("PUT", "/api/geolocation/settings"),
    ("POST", "/api/geolocation/purge"),
}


def api_routes() -> list[APIRoute]:
    routers = [value for value in vars(main).values() if isinstance(value, APIRouter)]
    return [route for router in routers for route in router.routes if isinstance(route, APIRoute)]


def role_guards(route: APIRoute) -> list:
    return [
        dependency.dependency
        for dependency in route.dependencies
        if dependency.dependency.__qualname__.startswith("require_roles.")
    ]


def guarded_routes() -> list[tuple[str, str, APIRoute]]:
    return [
        (method, route.path, route)
        for route in api_routes()
        if role_guards(route)
        for method in route.methods
    ]


async def allowed(route: APIRoute, roles: tuple[str, ...]) -> bool:
    user = AuthenticatedUser(user_id=uuid4(), email="x@punchclock.dev", full_name="X", roles=roles)
    try:
        for guard in role_guards(route):
            await guard(user)
    except ForbiddenError:
        return False
    return True


async def test_manager_reaches_exactly_the_team_routes() -> None:
    reachable = {
        (method, path)
        for method, path, route in guarded_routes()
        if await allowed(route, ("Manager", "Employee"))
    }

    assert reachable == MANAGER_ROUTES


@pytest.mark.parametrize("roles", [("Admin",), ("Admin", "Manager")])
async def test_admin_reaches_every_guarded_route(roles: tuple[str, ...]) -> None:
    for _, path, route in guarded_routes():
        assert await allowed(route, roles), path


async def test_hr_reaches_every_route_except_system_administration() -> None:
    blocked = {
        (method, path)
        for method, path, route in guarded_routes()
        if not await allowed(route, ("HR", "Employee"))
    }

    assert blocked == ADMIN_ONLY_ROUTES


async def test_plain_user_reaches_no_guarded_route() -> None:
    for _, path, route in guarded_routes():
        assert not await allowed(route, ("Employee",)), path


def test_managers_route_is_declared_before_employee_detail() -> None:
    paths = [route.path for route in api_routes()]

    assert paths.index("/api/employees/managers") < paths.index("/api/employees/{employee_id}")


async def test_managers_route_is_company_wide_only() -> None:
    route = next(route for route in api_routes() if route.path == "/api/employees/managers")

    assert await allowed(route, ("Admin",)) is True
    assert await allowed(route, ("HR",)) is True
    assert await allowed(route, ("Manager",)) is False


@pytest.mark.parametrize(
    "path",
    [
        "/api/hour-bank/{user_id}/entries",
        "/api/schedules",
        "/api/absences",
        "/api/holidays",
        "/api/closures",
        "/api/audit-logs",
        "/api/roles",
    ],
)
async def test_company_modules_stay_closed_to_managers(path: str) -> None:
    routes = [route for method, route_path, route in guarded_routes() if route_path == path]

    assert routes, path
    for route in routes:
        assert await allowed(route, ("Manager",)) is False


async def test_hr_creates_and_edits_employees_but_never_toggles_them() -> None:
    routes = {(method, route.path): route for method, _, route in guarded_routes()}

    for key in [("POST", "/api/employees"), ("PUT", "/api/employees/{employee_id}")]:
        assert await allowed(routes[key], ("HR",)) is True
        assert await allowed(routes[key], ("SeniorManager",)) is False
    assert await allowed(routes[("PUT", "/api/employees/{employee_id}/active")], ("HR",)) is False


async def test_senior_manager_reaches_the_same_routes_as_a_manager() -> None:
    for _, path, route in guarded_routes():
        assert await allowed(route, ("SeniorManager",)) == await allowed(route, ("Manager",)), path


@pytest.mark.parametrize("roles", [("HR", "Employee"), ("SeniorManager",), ("Manager",)])
async def test_only_admins_change_roles_or_activation(roles: tuple[str, ...]) -> None:
    routes = {(method, route.path): route for method, _, route in guarded_routes()}

    for key in [
        ("POST", "/api/users/{user_id}/roles"),
        ("DELETE", "/api/users/{user_id}/roles/{role}"),
        ("PUT", "/api/employees/{employee_id}/active"),
        ("POST", "/api/employees/{employee_id}/anonymize"),
    ]:
        assert await allowed(routes[key], roles) is False, key
        assert await allowed(routes[key], ("Admin",)) is True, key
