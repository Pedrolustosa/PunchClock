import re

import httpx
from fastapi import FastAPI

from punch_clock.main import create_app

TRACE_ID_PATTERN = re.compile(r"^[0-9a-f]{8}$")


async def fail() -> None:
    raise RuntimeError("database went away")


def failing_app(method: str) -> FastAPI:
    app = create_app()
    app.add_api_route("/api/test-failure", fail, methods=[method])
    return app


def client_for(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="https://test")


async def test_unexpected_error_logs_method_path_and_trace_id_only(
    restored_logging, capsys
) -> None:
    async with client_for(failing_app("POST")) as client:
        response = await client.post(
            "/api/test-failure?search=Maria&userId=1",
            json={"note": "private note text", "email": "maria@example.com"},
            headers={"Authorization": "Bearer abc.def.ghi"},
        )

    assert response.status_code == 500
    problem = response.json()
    assert problem["detail"] == "An unexpected error occurred."
    assert TRACE_ID_PATTERN.match(problem["traceId"])
    assert "database went away" not in response.text
    output = capsys.readouterr().err
    assert (
        f"ERROR punch_clock.core.errors Unhandled error while processing POST /api/test-failure "
        f"(traceId {problem['traceId']})"
    ) in output
    assert "RuntimeError: database went away" in output
    for private in ("Maria", "userId", "private note text", "maria@example.com", "abc.def.ghi"):
        assert private not in output


async def test_each_unexpected_error_gets_its_own_trace_id(restored_logging) -> None:
    async with client_for(failing_app("GET")) as client:
        first = (await client.get("/api/test-failure")).json()["traceId"]
        second = (await client.get("/api/test-failure")).json()["traceId"]

    assert first != second


async def test_handled_errors_carry_no_trace_id() -> None:
    async with client_for(create_app()) as client:
        response = await client.get("/api/missing-route")

    assert response.status_code == 404
    assert "traceId" not in response.json()
