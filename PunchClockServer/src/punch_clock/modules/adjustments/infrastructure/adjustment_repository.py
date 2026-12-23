from datetime import date
from uuid import UUID

from sqlalchemy import Select, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.modules.punches.application.day_validation import PunchType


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
    )


def by_user(
    user_id: UUID, status: AdjustmentStatus | None
) -> Select[tuple[AdjustmentRequestModel]]:
    statement = select(AdjustmentRequestModel).where(AdjustmentRequestModel.user_id == user_id)
    if status is not None:
        statement = statement.where(AdjustmentRequestModel.status == status.value)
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
