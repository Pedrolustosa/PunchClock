from collections.abc import Collection
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Select, Uuid, case, column, exists, func, or_, select, table, update
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.modules.punches.application.day_validation import PunchType

LIKE_ESCAPE = "\\"

users_table = table("users", column("id", Uuid()), column("full_name"), column("email"))


def escape_like(term: str) -> str:
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def to_entity(model: AdjustmentRequestModel) -> AdjustmentRequest:
    return AdjustmentRequest(
        id=model.id,
        user_id=model.user_id,
        work_date=model.work_date,
        kind=AdjustmentKind(model.kind),
        punch_type=PunchType(model.punch_type) if model.punch_type else None,
        punch_id=model.punch_id,
        requested_at=model.requested_at,
        reason=model.reason,
        status=AdjustmentStatus(model.status),
        created_at=model.created_at,
        updated_at=model.updated_at,
        decided_by=model.decided_by,
        decided_at=model.decided_at,
        decision_note=model.decision_note,
    )


def by_user(
    user_id: UUID, status: AdjustmentStatus | None
) -> Select[tuple[AdjustmentRequestModel]]:
    statement = select(AdjustmentRequestModel).where(AdjustmentRequestModel.user_id == user_id)
    if status is not None:
        statement = statement.where(AdjustmentRequestModel.status == status.value)
    return statement


def filter_all(
    status: AdjustmentStatus | None,
    search: str | None,
    user_ids: Collection[UUID] | None = None,
) -> Select[tuple[AdjustmentRequestModel]]:
    statement = select(AdjustmentRequestModel)
    if user_ids is not None:
        statement = statement.where(AdjustmentRequestModel.user_id.in_(list(user_ids)))
    if status is not None:
        statement = statement.where(AdjustmentRequestModel.status == status.value)
    if search:
        pattern = f"%{escape_like(search)}%"
        statement = statement.join(
            users_table, users_table.c.id == AdjustmentRequestModel.user_id
        ).where(
            or_(
                users_table.c.full_name.ilike(pattern, escape=LIKE_ESCAPE),
                users_table.c.email.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return statement


class SqlAlchemyAdjustmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, request: AdjustmentRequest) -> None:
        self._session.add(
            AdjustmentRequestModel(
                id=request.id,
                user_id=request.user_id,
                work_date=request.work_date,
                kind=request.kind.value,
                punch_type=request.punch_type.value if request.punch_type else None,
                punch_id=request.punch_id,
                requested_at=request.requested_at,
                reason=request.reason,
                status=request.status.value,
                created_at=request.created_at,
                updated_at=request.updated_at,
            )
        )
        await self._session.flush()

    async def update(self, request: AdjustmentRequest) -> None:
        model = await self._session.get(AdjustmentRequestModel, request.id)
        if model is None:
            return
        model.status = request.status.value
        model.updated_at = request.updated_at
        await self._session.flush()

    async def get_by_id(self, adjustment_id: UUID) -> AdjustmentRequest | None:
        model = await self._session.get(AdjustmentRequestModel, adjustment_id)
        return to_entity(model) if model else None

    async def get_by_id_for_user(
        self, adjustment_id: UUID, user_id: UUID
    ) -> AdjustmentRequest | None:
        result = await self._session.execute(
            select(AdjustmentRequestModel).where(
                AdjustmentRequestModel.id == adjustment_id,
                AdjustmentRequestModel.user_id == user_id,
            )
        )
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def list_ids_for_user(self, user_id: UUID) -> list[UUID]:
        result = await self._session.scalars(
            select(AdjustmentRequestModel.id).where(AdjustmentRequestModel.user_id == user_id)
        )
        return list(result)

    async def exists_pending(
        self,
        user_id: UUID,
        kind: AdjustmentKind,
        work_date: date,
        punch_type: PunchType | None,
        punch_id: UUID | None,
    ) -> bool:
        conditions = [
            AdjustmentRequestModel.user_id == user_id,
            AdjustmentRequestModel.status == AdjustmentStatus.PENDING.value,
        ]
        if kind == AdjustmentKind.ADD:
            conditions += [
                AdjustmentRequestModel.kind == AdjustmentKind.ADD.value,
                AdjustmentRequestModel.work_date == work_date,
                AdjustmentRequestModel.punch_type == (punch_type.value if punch_type else None),
            ]
        else:
            conditions.append(AdjustmentRequestModel.punch_id == punch_id)
        return bool(await self._session.scalar(select(exists().where(*conditions))))

    async def search_by_user(
        self,
        user_id: UUID,
        status: AdjustmentStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AdjustmentRequest], int]:
        filtered = by_user(user_id, status)
        total = await self._session.scalar(select(func.count()).select_from(filtered.subquery()))
        result = await self._session.execute(
            filtered.order_by(
                AdjustmentRequestModel.created_at.desc(), AdjustmentRequestModel.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0

    async def claim_pending(
        self,
        adjustment_id: UUID,
        decided_by: UUID,
        decided_at: datetime,
        status: AdjustmentStatus,
        note: str | None,
    ) -> bool:
        result = await self._session.execute(
            update(AdjustmentRequestModel)
            .where(
                AdjustmentRequestModel.id == adjustment_id,
                AdjustmentRequestModel.status == AdjustmentStatus.PENDING.value,
            )
            .values(
                status=status.value,
                decided_by=decided_by,
                decided_at=decided_at,
                decision_note=note,
                updated_at=decided_at,
            )
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def search_all(
        self,
        status: AdjustmentStatus | None,
        search: str | None,
        page: int,
        page_size: int,
        user_ids: Collection[UUID] | None = None,
    ) -> tuple[list[AdjustmentRequest], int]:
        filtered = filter_all(status, search, user_ids)
        total = await self._session.scalar(select(func.count()).select_from(filtered.subquery()))
        is_pending = AdjustmentRequestModel.status == AdjustmentStatus.PENDING.value
        result = await self._session.execute(
            filtered.order_by(
                case((is_pending, 0), else_=1),
                case((is_pending, AdjustmentRequestModel.created_at), else_=None).asc(),
                AdjustmentRequestModel.created_at.desc(),
                AdjustmentRequestModel.id,
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0

    async def count_pending(self, user_ids: Collection[UUID] | None = None) -> int:
        statement = select(func.count()).where(
            AdjustmentRequestModel.status == AdjustmentStatus.PENDING.value
        )
        if user_ids is not None:
            statement = statement.where(AdjustmentRequestModel.user_id.in_(list(user_ids)))
        total = await self._session.scalar(statement)
        return total or 0

    async def count_pending_in_period(self, start: date, end: date) -> int:
        total = await self._session.scalar(
            select(func.count()).where(
                AdjustmentRequestModel.status == AdjustmentStatus.PENDING.value,
                AdjustmentRequestModel.work_date >= start,
                AdjustmentRequestModel.work_date <= end,
            )
        )
        return total or 0
