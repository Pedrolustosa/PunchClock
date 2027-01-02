from collections.abc import Collection
from uuid import UUID

from sqlalchemy import Select, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.exceptions import (
    EmailAlreadyRegisteredError,
    RegistrationNumberAlreadyExistsError,
    UserNotFoundError,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES, LEADER_ROLES, UserRole
from punch_clock.modules.users.infrastructure.models import UserModel, UserRoleModel

LIKE_ESCAPE = "\\"


def to_entity(model: UserModel) -> User:
    role_names = sorted(role.role_name for role in model.roles)
    return User(
        id=model.id,
        full_name=model.full_name,
        email=model.email,
        phone_number=model.phone_number,
        password_hash=model.password_hash,
        roles=tuple(UserRole(name) for name in role_names),
        created_at=model.created_at,
        is_active=model.is_active,
        registration_number=model.registration_number,
        job_title=model.job_title,
        department=model.department,
        manager_id=model.manager_id,
        registration_status=RegistrationStatus(model.registration_status),
        session_version=model.session_version,
        anonymized_at=model.anonymized_at,
    )


APPROVED = UserModel.registration_status == RegistrationStatus.APPROVED.value


def escape_like(term: str) -> str:
    return (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )


def conflict_from(error: IntegrityError) -> Exception:
    if "registration_number" in str(error.orig):
        return RegistrationNumberAlreadyExistsError()
    return EmailAlreadyRegisteredError()


def filter_employees(
    statement: Select,
    search: str | None,
    status: EmployeeStatus,
    user_ids: Collection[UUID] | None = None,
    manager_id: UUID | None = None,
    registration_status: RegistrationStatus = RegistrationStatus.APPROVED,
    include_anonymized: bool = True,
) -> Select:
    statement = statement.where(UserModel.registration_status == registration_status.value)
    if not include_anonymized:
        statement = statement.where(UserModel.anonymized_at.is_(None))
    if user_ids is not None:
        statement = statement.where(UserModel.id.in_(list(user_ids)))
    if manager_id is not None:
        statement = statement.where(UserModel.manager_id == manager_id)
    if search:
        pattern = f"%{escape_like(search)}%"
        statement = statement.where(
            or_(
                UserModel.full_name.ilike(pattern, escape=LIKE_ESCAPE),
                UserModel.email.ilike(pattern, escape=LIKE_ESCAPE),
                UserModel.registration_number.ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    if status == EmployeeStatus.ACTIVE:
        statement = statement.where(UserModel.is_active.is_(True))
    elif status == EmployeeStatus.INACTIVE:
        statement = statement.where(UserModel.is_active.is_(False))
    return statement


class SqlAlchemyUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        model = await self._session.get(UserModel, user_id)
        return to_entity(model) if model else None

    async def get_for_session(self, user_id: UUID) -> User | None:
        result = await self._session.execute(
            select(UserModel).options(joinedload(UserModel.roles)).where(UserModel.id == user_id)
        )
        model = result.unique().scalar_one_or_none()
        return to_entity(model) if model else None

    async def bump_session_version(self, user_id: UUID) -> None:
        await self._session.execute(
            update(UserModel)
            .where(UserModel.id == user_id)
            .values(session_version=UserModel.session_version + 1)
        )

    async def list_by_ids(self, user_ids: Collection[UUID]) -> list[User]:
        if not user_ids:
            return []
        result = await self._session.execute(
            select(UserModel).where(UserModel.id.in_(list(user_ids)))
        )
        return [to_entity(model) for model in result.scalars()]

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.execute(select(UserModel).where(UserModel.email == email))
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def get_by_registration_number(self, registration_number: str) -> User | None:
        result = await self._session.execute(
            select(UserModel).where(
                func.upper(UserModel.registration_number) == registration_number.upper()
            )
        )
        model = result.scalar_one_or_none()
        return to_entity(model) if model else None

    async def list_all(self) -> list[User]:
        result = await self._session.execute(
            select(UserModel).where(APPROVED).order_by(UserModel.full_name)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_active(self) -> list[User]:
        result = await self._session.execute(
            select(UserModel)
            .where(UserModel.is_active.is_(True), APPROVED)
            .order_by(UserModel.full_name)
        )
        return [to_entity(model) for model in result.scalars()]

    async def search(
        self,
        search: str | None,
        status: EmployeeStatus,
        page: int,
        page_size: int,
        manager_id: UUID | None = None,
        user_ids: Collection[UUID] | None = None,
        registration_status: RegistrationStatus = RegistrationStatus.APPROVED,
        include_anonymized: bool = False,
    ) -> tuple[list[User], int]:
        filtered = filter_employees(
            select(UserModel),
            search,
            status,
            user_ids,
            manager_id,
            registration_status,
            include_anonymized,
        )
        total = await self._session.scalar(
            select(func.count()).select_from(filtered.order_by(None).subquery())
        )
        result = await self._session.execute(
            filtered.order_by(func.lower(UserModel.full_name), UserModel.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [to_entity(model) for model in result.scalars()], total or 0

    async def list_for_report(
        self,
        status: EmployeeStatus,
        department: str | None,
        search: str | None,
        user_ids: Collection[UUID] | None = None,
    ) -> list[User]:
        statement = filter_employees(select(UserModel), search, status, user_ids)
        if department:
            statement = statement.where(func.lower(UserModel.department) == department.lower())
        result = await self._session.execute(
            statement.order_by(func.lower(UserModel.full_name), UserModel.id)
        )
        return [to_entity(model) for model in result.scalars()]

    async def list_departments(self, user_ids: Collection[UUID] | None = None) -> list[str]:
        statement = select(UserModel.department).where(
            UserModel.department.is_not(None), func.trim(UserModel.department) != "", APPROVED
        )
        if user_ids is not None:
            statement = statement.where(UserModel.id.in_(list(user_ids)))
        result = await self._session.execute(statement.distinct())
        return sorted(set(result.scalars()), key=lambda name: (name.casefold(), name))

    async def count_active_admins(self) -> int:
        total = await self._session.scalar(
            select(func.count(func.distinct(UserModel.id)))
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(UserModel.is_active.is_(True), UserRoleModel.role_name == UserRole.ADMIN.value)
        )
        return total or 0

    async def get_company_approver_ids(self) -> list[UUID]:
        result = await self._session.execute(
            select(UserModel.id)
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.is_active.is_(True),
                APPROVED,
                UserRoleModel.role_name.in_([role.value for role in COMPANY_ROLES]),
            )
            .distinct()
        )
        return list(result.scalars())

    async def list_direct_report_ids(self, manager_id: UUID) -> list[UUID]:
        result = await self._session.execute(
            select(UserModel.id).where(UserModel.manager_id == manager_id, APPROVED)
        )
        return list(result.scalars())

    async def count_active_reports(self, manager_id: UUID) -> int:
        total = await self._session.scalar(
            select(func.count()).where(
                UserModel.manager_id == manager_id,
                UserModel.is_active.is_(True),
                UserModel.id != manager_id,
            )
        )
        return total or 0

    async def get_manager_chain(self, user_id: UUID, max_depth: int) -> list[UUID]:
        chain: list[UUID] = []
        current = user_id
        while len(chain) < max_depth:
            manager_id = await self._session.scalar(
                select(UserModel.manager_id).where(UserModel.id == current)
            )
            if manager_id is None:
                break
            chain.append(manager_id)
            if manager_id == user_id:
                break
            current = manager_id
        return chain

    async def list_managers(self) -> list[User]:
        result = await self._session.execute(
            select(UserModel)
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.is_active.is_(True),
                APPROVED,
                UserRoleModel.role_name.in_([role.value for role in LEADER_ROLES]),
            )
            .order_by(func.lower(UserModel.full_name), UserModel.id)
        )
        return [to_entity(model) for model in result.scalars().unique()]

    async def add(self, user: User) -> None:
        model = UserModel(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone_number=user.phone_number,
            password_hash=user.password_hash,
            created_at=user.created_at,
            is_active=user.is_active,
            registration_number=user.registration_number,
            job_title=user.job_title,
            department=user.department,
            manager_id=user.manager_id,
            registration_status=user.registration_status.value,
            session_version=user.session_version,
            anonymized_at=user.anonymized_at,
            roles=[UserRoleModel(user_id=user.id, role_name=role.value) for role in user.roles],
        )
        self._session.add(model)
        try:
            await self._session.flush()
        except IntegrityError as error:
            raise conflict_from(error) from error

    async def list_anonymization_candidates(self) -> list[User]:
        result = await self._session.execute(
            select(UserModel)
            .where(
                UserModel.is_active.is_(False),
                UserModel.anonymized_at.is_(None),
                UserModel.registration_status != RegistrationStatus.PENDING.value,
            )
            .order_by(UserModel.created_at, UserModel.id)
        )
        return [to_entity(model) for model in result.scalars()]

    async def update(self, user: User) -> None:
        model = await self._session.get(UserModel, user.id)
        if model is None:
            raise UserNotFoundError()

        model.full_name = user.full_name
        model.email = user.email
        model.phone_number = user.phone_number
        model.password_hash = user.password_hash
        model.is_active = user.is_active
        model.registration_number = user.registration_number
        model.job_title = user.job_title
        model.department = user.department
        model.manager_id = user.manager_id
        model.registration_status = user.registration_status.value

        wanted = {role.value for role in user.roles}
        current = {role.role_name for role in model.roles}
        kept = [role for role in model.roles if role.role_name in wanted]
        added = [UserRoleModel(user_id=user.id, role_name=name) for name in wanted - current]
        model.roles = [*kept, *added]
        try:
            await self._session.flush()
        except IntegrityError as error:
            raise conflict_from(error) from error
