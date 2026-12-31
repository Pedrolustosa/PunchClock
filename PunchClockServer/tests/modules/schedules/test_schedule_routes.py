import pytest

from punch_clock.modules.schedules.api.router import router
from punch_clock.modules.schedules.domain.exceptions import EffectiveDateTooFarError
from punch_clock.shared.exceptions import UnprocessableError
from tests.shared.test_route_access import allowed

ROLE_SETS = [("Admin",), ("HR",), ("Manager",), ("SeniorManager",), ("Employee",), ()]


def route(method: str, path: str):
    return next(
        item
        for item in router.routes
        if item.path == path and method in getattr(item, "methods", ())
    )


def test_history_route_is_declared() -> None:
    assert route("GET", "/api/schedules/{user_id}/history").response_model.__name__ == (
        "ScheduleHistoryResponse"
    )


@pytest.mark.parametrize("roles", ROLE_SETS)
async def test_history_has_the_same_access_as_employee_schedule(roles) -> None:
    history = route("GET", "/api/schedules/{user_id}/history")
    detail = route("GET", "/api/schedules/{user_id}")

    assert await allowed(history, roles) == await allowed(detail, roles)


@pytest.mark.parametrize("roles", ROLE_SETS)
async def test_write_access_is_unchanged(roles) -> None:
    write = route("PUT", "/api/schedules/{user_id}")
    detail = route("GET", "/api/schedules/{user_id}")

    assert await allowed(write, roles) == await allowed(detail, roles)
    assert await allowed(write, roles) == (roles in [("Admin",), ("HR",)])


def test_effective_date_too_far_is_a_422() -> None:
    assert issubclass(EffectiveDateTooFarError, UnprocessableError)
