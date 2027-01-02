from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import get_engine
from punch_clock.core.errors import register_exception_handlers
from punch_clock.core.initializer import initialize_database
from punch_clock.core.logging import configure_logging
from punch_clock.core.security_headers import SecurityHeadersMiddleware
from punch_clock.modules.absences.api.router import router as absences_router
from punch_clock.modules.adjustments.api.router import router as adjustments_router
from punch_clock.modules.audit.api.router import router as audit_router
from punch_clock.modules.auth.api.router import router as auth_router
from punch_clock.modules.closures.api.router import router as closures_router
from punch_clock.modules.exports.api.router import router as exports_router
from punch_clock.modules.geolocation.api.router import router as geolocation_router
from punch_clock.modules.holidays.api.router import router as holidays_router
from punch_clock.modules.hour_bank.api.router import router as hour_bank_router
from punch_clock.modules.inconsistencies.api.router import router as inconsistencies_router
from punch_clock.modules.notifications.api.router import router as notifications_router
from punch_clock.modules.punches.api.router import router as punches_router
from punch_clock.modules.reports.api.router import router as reports_router
from punch_clock.modules.roles.api.router import router as roles_router
from punch_clock.modules.schedules.api.router import router as schedules_router
from punch_clock.modules.team_dashboard.api.router import router as team_dashboard_router
from punch_clock.modules.timesheets.api.router import router as timesheets_router
from punch_clock.modules.users.api.employees_router import router as employees_router
from punch_clock.modules.users.api.router import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await initialize_database(get_settings())
    yield
    await get_engine().dispose()


DOCS_URL = "/docs"
REDOC_URL = "/redoc"
OPENAPI_URL = "/openapi.json"
OAUTH2_REDIRECT_URL = "/docs/oauth2-redirect"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    docs_paths = (
        [DOCS_URL, OAUTH2_REDIRECT_URL, REDOC_URL, OPENAPI_URL] if settings.expose_docs else []
    )
    app = FastAPI(
        title=f"{settings.app_name} API",
        description=settings.app_description,
        version="1.0.0",
        lifespan=lifespan,
        docs_url=DOCS_URL if settings.expose_docs else None,
        redoc_url=REDOC_URL if settings.expose_docs else None,
        openapi_url=OPENAPI_URL if settings.expose_docs else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )
    app.add_middleware(
        SecurityHeadersMiddleware, enable_hsts=settings.enable_hsts, docs_paths=docs_paths
    )
    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(employees_router)
    app.include_router(roles_router)
    app.include_router(punches_router)
    app.include_router(schedules_router)
    app.include_router(timesheets_router)
    app.include_router(hour_bank_router)
    app.include_router(adjustments_router)
    app.include_router(absences_router)
    app.include_router(holidays_router)
    app.include_router(closures_router)
    app.include_router(reports_router)
    app.include_router(exports_router)
    app.include_router(audit_router)
    app.include_router(team_dashboard_router)
    app.include_router(notifications_router)
    app.include_router(inconsistencies_router)
    app.include_router(geolocation_router)
    return app


app = create_app()
