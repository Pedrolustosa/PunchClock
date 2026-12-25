from collections.abc import Collection
from datetime import date
from uuid import UUID

from sqlalchemy import ColumnElement, Select, Uuid, column, delete, exists, func, or_, select, table
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.absences.infrastructure.models import AbsenceModel

LIKE_ESCAPE = "\\"

users_table = table("users", column("id", Uuid()), column("full_name"), column("email"))


def escape_like(term: str) -> str:
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def to_entity(model: AbsenceModel) -> Absence:
    return Absence(
        id=model.id,
        user_id=model.user_id,
        kind=AbsenceKind(model.kind),
        start_date=model.start_date,
        end_date=model.end_date,
        note=model.note,
        created_by=model.created_by,
        created_at=model.created_at,
    )


def overlapping(user_id: UUID, start: date, end: date) -> list[ColumnElement[bool]]:
    return [
        AbsenceModel.user_id == user_id,
        AbsenceModel.start_date <= end,
        AbsenceModel.end_date >= start,
    ]


def filter_absences(
    user_id: UUID | None,
    kind: AbsenceKind | None,
    date_from: date | None,
    date_to: date | None,
    search: str | None,
) -> Select[tuple[AbsenceModel]]:
    statement = select(AbsenceModel)
    if user_id is not None:
        statement = statement.where(AbsenceModel.user_id == user_id)
    if kind is not None:
        statement = statement.where(AbsenceModel.kind == kind.value)
    if date_from is not None:
        statement = statement.where(AbsenceModel.end_date >= date_from)
    if date_to is not None:
        statement = statement.where(AbsenceModel.start_date <= date_to)
    if search:
        pattern = f"%{escape_like(search)}%"
        statement = statement.join(users_table, users_table.c.id == AbsenceModel.user_id).where(
            or_(
                users_table.c.full_name.ilike(pattern, escape=LIKE_ESCAPE),
                users_table.c.email.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return statement


class SqlAlchemyAbsenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, absence: Absence) -> None:
        self._session.add(
            AbsenceModel(
                id=absence.id,
                user_id=absence.user_id,
                kind=absence.kind.value,
                start_date=absence.start_date,
                end_date=absence.end_date,
                note=absence.note,
                created_by=absence.created_by,
                created_at=absence.created_at,
            )
        )
        await self._session.flush()

    async def get_by_id(self, absence_id: UUID) -> Absence | None:
        model = await self._session.get(AbsenceModel, absence_id)
        return to_entity(model) if model else None

    async def delete(self, absence: Absence) -> None:
        await self._session.execute(delete(AbsenceModel).where(AbsenceModel.id == absence.id))

    async def exists_overlap(self, user_id: UUID, start: date, end: date) -> bool:
        return bool(
            await self._session.scalar(select(exists().where(*overlapping(user_id, start, end))))
        )

    async def list_overlapping(self, user_id: UUID, start: date, end: date) -> list[Absence]:
        result = await self._session.execute(
            select(AbsenceModel)
            .where(*overlapping(user_id, start, end))
            .order_by(AbsenceModel.start_date)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_overlapping_for_users(
        self, user_ids: Collection[UUID], start: date, end: date
    ) -> list[Absence]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(AbsenceModel)
            .where(
                AbsenceModel.user_id.in_(list(user_ids)),
                AbsenceModel.start_date <= end,
                AbsenceModel.end_date >= start,
            )
            .order_by(AbsenceModel.start_date)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_covering_date(self, day: date, user_ids: Collection[UUID]) -> list[Absence]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(AbsenceModel)
            .where(
                AbsenceModel.user_id.in_(list(user_ids)),
                AbsenceModel.start_date <= day,
                AbsenceModel.end_date >= day,
            )
            .order_by(AbsenceModel.start_date)
        )
        return [to_entity(model) for model in result.scalars()]

    async def search(
        self,
        user_id: UUID | None,
        kind: AbsenceKind | None,
        date_from: date | None,
        date_to: date | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Absence], int]:
        filtered = filter_absences(user_id, kind, date_from, date_to, search)
        total = await self._session.scalar(select(func.count()).select_from(filtered.subquery()))
        result = await self._session.execute(
            filtered.order_by(
                AbsenceModel.start_date.desc(), AbsenceModel.created_at.desc(), AbsenceModel.id
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0
