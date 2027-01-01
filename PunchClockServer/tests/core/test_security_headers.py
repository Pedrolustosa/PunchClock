from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI, Response

from punch_clock.core.config import Settings
from punch_clock.main import create_app
from punch_clock.modules.exports.api.router import file_response
from punch_clock.modules.exports.application.dtos.exported_file import ExportedFile
from punch_clock.shared.exceptions import TooManyRequestsError
from tests.fakes import make_settings

ORIGIN = "http://localhost:4200"
STRICT_CSP = "default-src 'none'; frame-ancestors 'none'"
FIXED = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}
DOCS_PATHS = ["/docs", "/redoc", "/openapi.json"]


def build_app(**overrides: object) -> FastAPI:
    settings = make_settings(cors_origins=[ORIGIN], **overrides)
    app = create_app(settings)

    @app.get("/api/test-export")
    async def export() -> Response:
        return file_response(
            ExportedFile(content=b"a;b\n", content_type="text/csv", file_name="espelho.csv")
        )

    @app.get("/api/test-cached")
    async def cached() -> Response:
        return Response(
            b"{}", media_type="application/json", headers={"Cache-Control": "max-age=60"}
        )

    @app.get("/api/test-own-headers")
    async def own_headers() -> Response:
        return Response(
            b"{}",
            media_type="application/json",
            headers={
                "X-Frame-Options": "SAMEORIGIN",
                "Content-Security-Policy": "default-src 'self'",
            },
        )

    @app.get("/api/test-limited")
    async def limited() -> Response:
        raise TooManyRequestsError("Muitas tentativas.", 899)

    return app


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    async with client_for(build_app()) as opened:
        yield opened


def client_for(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


def assert_api_headers(response: httpx.Response) -> None:
    for name, value in FIXED.items():
        assert response.headers[name] == value, name
    assert response.headers["content-security-policy"] == STRICT_CSP


def test_docs_are_off_by_default() -> None:
    assert Settings.model_fields["expose_docs"].default is False
    assert Settings.model_fields["enable_hsts"].default is False


@pytest.mark.parametrize("path", DOCS_PATHS)
async def test_docs_answer_404_when_hidden(client, path) -> None:
    response = await client.get(path)

    assert response.status_code == 404
    assert_api_headers(response)


@pytest.mark.parametrize("path", DOCS_PATHS)
async def test_docs_work_without_csp_when_exposed(path) -> None:
    async with client_for(build_app(expose_docs=True)) as client:
        response = await client.get(path)

    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
    for name, value in FIXED.items():
        assert response.headers[name] == value


async def test_exposed_docs_describe_the_api() -> None:
    async with client_for(build_app(expose_docs=True)) as client:
        schema = (await client.get("/openapi.json")).json()
        api = await client.get("/api/users/me")

    assert "/api/users/me" in schema["paths"]
    assert api.headers["content-security-policy"] == STRICT_CSP


@pytest.mark.parametrize(
    ("path", "status"),
    [("/api/users/me", 401), ("/api/does-not-exist", 404), ("/api/auth/registration-status", 200)],
)
async def test_api_responses_carry_the_security_headers(client, path, status) -> None:
    response = await client.get(path)

    assert response.status_code == status
    assert_api_headers(response)
    assert response.headers["cache-control"] == "no-store"


async def test_unauthenticated_profile_is_not_cached(client) -> None:
    response = await client.get("/api/users/me")

    assert response.headers.get_list("cache-control") == ["no-store"]


async def test_route_cache_control_is_kept(client) -> None:
    response = await client.get("/api/test-cached")

    assert response.headers.get_list("cache-control") == ["max-age=60"]


async def test_route_headers_are_not_overwritten(client) -> None:
    response = await client.get("/api/test-own-headers")

    assert response.headers.get_list("x-frame-options") == ["SAMEORIGIN"]
    assert response.headers.get_list("content-security-policy") == ["default-src 'self'"]


async def test_export_keeps_its_headers_and_exposes_the_file_name(client) -> None:
    response = await client.get("/api/test-export", headers={"Origin": ORIGIN})

    assert response.status_code == 200
    assert response.content == b"a;b\n"
    assert response.headers["content-disposition"].startswith('attachment; filename="espelho.csv"')
    assert response.headers.get_list("cache-control") == ["no-store"]
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "content-disposition" in response.headers["access-control-expose-headers"].lower()
    assert "retry-after" in response.headers["access-control-expose-headers"].lower()
    assert_api_headers(response)


async def test_rate_limited_response_exposes_retry_after_to_the_allowed_origin(client) -> None:
    response = await client.get("/api/test-limited", headers={"Origin": ORIGIN})

    assert response.status_code == 429
    assert response.headers["retry-after"] == "899"
    assert response.headers["access-control-allow-origin"] == ORIGIN
    exposed = [
        name.strip().lower()
        for name in response.headers["access-control-expose-headers"].split(",")
    ]
    assert "retry-after" in exposed


async def test_preflight_still_returns_the_cors_headers(client) -> None:
    response = await client.options(
        "/api/punches",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    assert_api_headers(response)


async def test_preflight_from_an_unknown_origin_is_still_refused(client) -> None:
    response = await client.options(
        "/api/punches",
        headers={"Origin": "https://evil.test", "Access-Control-Request-Method": "POST"},
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


async def test_hsts_is_absent_by_default(client) -> None:
    response = await client.get("/api/users/me")

    assert "strict-transport-security" not in response.headers


async def test_hsts_is_sent_when_enabled() -> None:
    async with client_for(build_app(enable_hsts=True)) as client:
        response = await client.get("/api/users/me")

    assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


async def test_non_api_paths_get_the_fixed_headers_without_forcing_no_store(client) -> None:
    response = await client.get("/")

    assert response.status_code == 404
    assert_api_headers(response)
    assert "cache-control" not in response.headers
