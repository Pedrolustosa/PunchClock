from collections.abc import Collection

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

API_PREFIX = "/api"
FIXED_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
)
CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'"
HSTS = "max-age=31536000; includeSubDomains"


def is_api_path(path: str) -> bool:
    return path == API_PREFIX or path.startswith(f"{API_PREFIX}/")


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, enable_hsts: bool, docs_paths: Collection[str]) -> None:
        self._app = app
        self._enable_hsts = enable_hsts
        self._docs_paths = frozenset(docs_paths)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path = scope["path"]

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                self._apply(MutableHeaders(scope=message), path)
            await send(message)

        await self._app(scope, receive, send_with_headers)

    def _apply(self, headers: MutableHeaders, path: str) -> None:
        for name, value in FIXED_HEADERS:
            headers.setdefault(name, value)
        if path not in self._docs_paths:
            headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if is_api_path(path):
            headers.setdefault("Cache-Control", "no-store")
        if self._enable_hsts:
            headers.setdefault("Strict-Transport-Security", HSTS)
