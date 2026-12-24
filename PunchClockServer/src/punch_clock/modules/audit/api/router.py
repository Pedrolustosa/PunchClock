from typing import Annotated

from fastapi import APIRouter, Depends, Query

from punch_clock.core.dependencies import ListAuditActionsHandlerDep, ListAuditLogsHandlerDep
from punch_clock.core.security import require_roles
from punch_clock.modules.audit.application.queries.list_audit_actions_query import (
    ListAuditActionsQuery,
)
from punch_clock.modules.audit.application.queries.list_audit_logs_query import (
    ListAuditLogsQuery,
)
from punch_clock.modules.audit.application.requests.list_audit_logs_params import (
    ListAuditLogsParams,
)
from punch_clock.modules.audit.application.responses.audit_actions_response import (
    AuditActionsResponse,
)
from punch_clock.modules.audit.application.responses.paged_audit_logs_response import (
    PagedAuditLogsResponse,
)
from punch_clock.modules.users.domain.user_role import UserRole

router = APIRouter(prefix="/api/audit-logs", tags=["Audit"])
admin_only = [Depends(require_roles(UserRole.ADMIN))]


@router.get("/actions", dependencies=admin_only)
async def list_audit_actions(handler: ListAuditActionsHandlerDep) -> AuditActionsResponse:
    return await handler.handle(ListAuditActionsQuery())


@router.get("", dependencies=admin_only)
async def list_audit_logs(
    params: Annotated[ListAuditLogsParams, Query()],
    handler: ListAuditLogsHandlerDep,
) -> PagedAuditLogsResponse:
    return await handler.handle(
        ListAuditLogsQuery(
            date_from=params.date_from,
            date_to=params.date_to,
            entity_type=params.entity_type.value if params.entity_type else None,
            action=params.action.value if params.action else None,
            search=params.search,
            page=params.page,
            page_size=params.page_size,
        )
    )
