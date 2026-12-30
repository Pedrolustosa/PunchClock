import pytest

from tests.shared.test_route_access import allowed, api_routes

ADMIN_ONLY = [
    ("GET", "/api/work-sites"),
    ("POST", "/api/work-sites"),
    ("PUT", "/api/work-sites/{site_id}"),
    ("DELETE", "/api/work-sites/{site_id}"),
    ("PUT", "/api/geolocation/settings"),
    ("POST", "/api/geolocation/purge"),
]
ANY_USER = [("GET", "/api/geolocation/settings"), ("POST", "/api/geolocation/acknowledge")]


def route_of(method: str, path: str):
    return next(route for route in api_routes() if route.path == path and method in route.methods)


@pytest.mark.parametrize(("method", "path"), ADMIN_ONLY)
async def test_admin_only_routes(method, path) -> None:
    route = route_of(method, path)

    assert await allowed(route, ("Admin",))
    assert not await allowed(route, ("Manager", "Employee"))
    assert not await allowed(route, ("Employee",))


async def test_review_route_is_for_admin_and_manager() -> None:
    route = route_of("GET", "/api/punch-locations")

    assert await allowed(route, ("Admin",))
    assert await allowed(route, ("Manager", "Employee"))
    assert not await allowed(route, ("Employee",))


@pytest.mark.parametrize(("method", "path"), ANY_USER)
async def test_settings_and_acknowledge_are_open_to_any_authenticated_user(method, path) -> None:
    route = route_of(method, path)

    assert await allowed(route, ("Employee",))
    assert any(
        dependency.call.__name__ == "get_current_user"
        for dependency in route.dependant.dependencies
    )
