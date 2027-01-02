import secrets
from collections.abc import Collection, Iterator, Mapping, MutableMapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID, uuid4

from punch_clock.core.config import Settings
from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.adjustments.domain.adjustment_kind import AdjustmentKind
from punch_clock.modules.adjustments.domain.adjustment_request import AdjustmentRequest
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.audit.domain.audit_log import AuditLog
from punch_clock.modules.auth.application.dtos.access_token_claims import AccessTokenClaims
from punch_clock.modules.auth.application.dtos.issued_refresh_token import IssuedRefreshToken
from punch_clock.modules.auth.domain.exceptions import InvalidAccessTokenError
from punch_clock.modules.auth.domain.refresh_token import RefreshToken
from punch_clock.modules.auth.infrastructure.in_memory_attempt_limiter import (
    InMemoryAttemptLimiter,
)
from punch_clock.modules.closures.domain.closure import MonthClosure
from punch_clock.modules.closures.domain.month_key import month_of, months_between
from punch_clock.modules.closures.domain.month_snapshot import MonthSnapshot
from punch_clock.modules.geolocation.domain.geolocation_mode import GeolocationMode
from punch_clock.modules.geolocation.domain.punch_location import (
    PunchLocation,
    PunchLocationRecord,
)
from punch_clock.modules.geolocation.domain.work_site import WorkSite
from punch_clock.modules.holidays.domain.holiday import Holiday
from punch_clock.modules.hour_bank.domain.hour_bank_entry import HourBankEntry
from punch_clock.modules.inconsistencies.application.ports.finding_explainer import ExplainPayload
from punch_clock.modules.inconsistencies.application.ports.finding_input_reader import (
    FindingInput,
)
from punch_clock.modules.inconsistencies.domain.day_punches import DayPunches
from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.thresholds import REFERENCE_DAYS
from punch_clock.modules.notifications.domain.notification import Notification
from punch_clock.modules.punches.domain.exceptions import PunchAlreadyRegisteredError
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_origin import PunchOrigin
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.roles.domain.role import Role
from punch_clock.modules.schedules.domain.default_schedule import default_schedule
from punch_clock.modules.schedules.domain.work_schedule import WorkSchedule
from punch_clock.modules.timesheets.application.dtos.timesheet_totals_dto import (
    TimesheetTotalsDto,
)
from punch_clock.modules.timesheets.application.month_period import MonthPeriod
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosureInfo,
    ScheduleSnapshot,
)
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import COMPANY_ROLES, UserRole
from punch_clock.shared.audit import AuditEvent
from punch_clock.shared.exceptions import ExternalServiceError
from punch_clock.shared.geolocation import (
    NOT_COLLECTED,
    LocationInput,
    LocationOutcome,
    LocationStatus,
    LocationSummary,
)
from punch_clock.shared.month_lock import MonthClosedError
from punch_clock.shared.notifications import NotificationRequest
from punch_clock.shared.team_access import Actor, NotInTeamError, TeamScope


class InMemoryUserRepository:
    def __init__(self, users: list[User] | None = None) -> None:
        self.users: dict[UUID, User] = {user.id: user for user in users or []}
        self.id_queries: list[set[UUID]] = []
        self.report_queries = 0

    async def get_by_id(self, user_id: UUID) -> User | None:
        return self.users.get(user_id)

    async def get_for_session(self, user_id: UUID) -> User | None:
        return self.users.get(user_id)

    async def bump_session_version(self, user_id: UUID) -> None:
        user = self.users[user_id]
        self.users[user_id] = replace(user, session_version=user.session_version + 1)

    async def list_by_ids(self, user_ids: Collection[UUID]) -> list[User]:
        self.id_queries.append(set(user_ids))
        return [user for user in self.users.values() if user.id in user_ids]

    async def get_by_email(self, email: str) -> User | None:
        return next((user for user in self.users.values() if user.email == email), None)

    async def get_by_registration_number(self, registration_number: str) -> User | None:
        wanted = registration_number.upper()
        return next(
            (
                user
                for user in self.users.values()
                if user.registration_number and user.registration_number.upper() == wanted
            ),
            None,
        )

    async def list_all(self) -> list[User]:
        return sorted(
            (user for user in self.users.values() if user.is_approved),
            key=lambda user: user.full_name,
        )

    async def list_active(self) -> list[User]:
        return [user for user in await self.list_all() if user.is_active]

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
        term = (search or "").casefold()
        matching = [
            user
            for user in self.users.values()
            if user.registration_status == registration_status
            and (include_anonymized or not user.is_anonymized)
            and (user_ids is None or user.id in user_ids)
            and (manager_id is None or user.manager_id == manager_id)
            and (
                not term
                or term in user.full_name.casefold()
                or term in user.email.casefold()
                or term in (user.registration_number or "").casefold()
            )
            and (
                status == EmployeeStatus.ALL or user.is_active == (status == EmployeeStatus.ACTIVE)
            )
        ]
        matching.sort(key=lambda user: (user.full_name.casefold(), str(user.id)))
        start = (page - 1) * page_size
        return matching[start : start + page_size], len(matching)

    async def list_for_report(
        self,
        status: EmployeeStatus,
        department: str | None,
        search: str | None,
        user_ids: Collection[UUID] | None = None,
    ) -> list[User]:
        self.report_queries += 1
        wanted = (department or "").casefold()
        matching, _ = await self.search(
            search,
            status,
            1,
            max(len(self.users), 1),
            user_ids=user_ids,
            include_anonymized=True,
        )
        return [
            user for user in matching if not wanted or (user.department or "").casefold() == wanted
        ]

    async def list_departments(self, user_ids: Collection[UUID] | None = None) -> list[str]:
        names = {
            user.department
            for user in self.users.values()
            if user.is_approved
            and user.department
            and user.department.strip()
            and (user_ids is None or user.id in user_ids)
        }
        return sorted(names, key=lambda name: (name.casefold(), name))

    async def count_active_admins(self) -> int:
        return sum(1 for user in self.users.values() if user.is_active and user.is_admin)

    async def get_company_approver_ids(self) -> list[UUID]:
        return [
            user.id
            for user in self.users.values()
            if user.is_active
            and user.is_approved
            and any(role in COMPANY_ROLES for role in user.roles)
        ]

    async def list_direct_report_ids(self, manager_id: UUID) -> list[UUID]:
        return [
            user.id
            for user in self.users.values()
            if user.manager_id == manager_id and user.is_approved
        ]

    async def count_active_reports(self, manager_id: UUID) -> int:
        return sum(
            1
            for user in self.users.values()
            if user.manager_id == manager_id and user.is_active and user.id != manager_id
        )

    async def get_manager_chain(self, user_id: UUID, max_depth: int) -> list[UUID]:
        chain: list[UUID] = []
        current = self.users.get(user_id)
        while current is not None and current.manager_id is not None and len(chain) < max_depth:
            chain.append(current.manager_id)
            if current.manager_id == user_id:
                break
            current = self.users.get(current.manager_id)
        return chain

    async def list_managers(self) -> list[User]:
        return sorted(
            (
                user
                for user in self.users.values()
                if user.is_active and user.is_approved and user.is_manager
            ),
            key=lambda user: (user.full_name.casefold(), str(user.id)),
        )

    async def add(self, user: User) -> None:
        self.users[user.id] = user

    async def update(self, user: User) -> None:
        self.users[user.id] = user


class FakeTeamAccess:
    def __init__(self, users: InMemoryUserRepository) -> None:
        self._users = users
        self.checks: list[tuple[UUID, UUID]] = []

    async def scope(self, actor: Actor) -> TeamScope:
        if actor.has_company_scope:
            return TeamScope(all_users=True)
        if not actor.is_manager:
            return TeamScope(all_users=False)
        members: set[UUID] = set()
        frontier = [actor.user_id]
        while frontier:
            manager_id = frontier.pop()
            for report_id in await self._users.list_direct_report_ids(manager_id):
                if report_id == actor.user_id or report_id in members:
                    continue
                members.add(report_id)
                if actor.is_senior_manager:
                    frontier.append(report_id)
        return TeamScope(all_users=False, user_ids=frozenset(members))

    async def ensure_can_access(self, actor: Actor, target_user_id: UUID) -> None:
        self.checks.append((actor.user_id, target_user_id))
        if not (await self.scope(actor)).includes(target_user_id):
            raise NotInTeamError()


def admin_actor(user_id: UUID | None = None) -> Actor:
    return Actor(user_id=user_id or uuid4(), roles=frozenset({UserRole.ADMIN.value}))


def manager_actor(user_id: UUID) -> Actor:
    return Actor(
        user_id=user_id, roles=frozenset({UserRole.MANAGER.value, UserRole.EMPLOYEE.value})
    )


def actor_of(user: User) -> Actor:
    return Actor(user_id=user.id, roles=frozenset(role.value for role in user.roles))


class InMemoryRoleRepository:
    def __init__(self, names: list[str] | None = None) -> None:
        self.roles = [Role(id=uuid4(), name=name) for name in names or [r.value for r in UserRole]]

    async def get_by_name(self, name: str) -> Role | None:
        return next((role for role in self.roles if role.name == name), None)

    async def list_all(self) -> list[Role]:
        return list(self.roles)

    async def add(self, role: Role) -> None:
        self.roles.append(role)


class InMemoryRefreshTokenRepository:
    def __init__(self) -> None:
        self.tokens: dict[UUID, RefreshToken] = {}

    async def add(self, token: RefreshToken) -> None:
        self.tokens[token.id] = token

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        return next(
            (token for token in self.tokens.values() if token.token_hash == token_hash),
            None,
        )

    async def revoke(self, token_id: UUID, revoked_at: datetime) -> bool:
        token = self.tokens.get(token_id)
        if token is None or token.revoked_at is not None:
            return False
        self.tokens[token_id] = token.revoke(revoked_at)
        return True

    async def revoke_all_for_user(
        self, user_id: UUID, revoked_at: datetime, keep: UUID | None = None
    ) -> None:
        for token in list(self.tokens.values()):
            if token.user_id == user_id and token.revoked_at is None and token.id != keep:
                self.tokens[token.id] = token.revoke(revoked_at)


class FakeSessionRevoker:
    def __init__(self) -> None:
        self.revoked: list[UUID] = []
        self.kept: list[tuple[UUID, str | None]] = []

    async def revoke_all(self, user_id: UUID) -> None:
        self.revoked.append(user_id)

    async def revoke_others(self, user_id: UUID, current_refresh_token: str | None) -> None:
        self.kept.append((user_id, current_refresh_token))


class InMemoryPunchRepository:
    def __init__(self, punches: list[Punch] | None = None) -> None:
        self.punches: dict[UUID, Punch] = {punch.id: punch for punch in punches or []}
        self.period_queries: list[tuple[UUID, date, date]] = []
        self.id_queries: list[set[UUID]] = []

    def snapshot(self) -> dict[UUID, Punch]:
        return dict(self.punches)

    def restore(self, saved: dict[UUID, Punch]) -> None:
        self.punches = dict(saved)

    async def add(self, punch: Punch) -> None:
        if any(
            stored.user_id == punch.user_id
            and stored.work_date == punch.work_date
            and stored.type == punch.type
            for stored in self.punches.values()
        ):
            raise PunchAlreadyRegisteredError()
        self.punches[punch.id] = punch

    async def get_by_id(self, punch_id: UUID) -> Punch | None:
        return self.punches.get(punch_id)

    async def list_by_ids(self, punch_ids: Collection[UUID]) -> list[Punch]:
        self.id_queries.append(set(punch_ids))
        return [punch for punch in self.punches.values() if punch.id in punch_ids]

    async def list_by_user_and_date(self, user_id: UUID, work_date: date) -> list[Punch]:
        matching = [
            punch
            for punch in self.punches.values()
            if punch.user_id == user_id and punch.work_date == work_date
        ]
        return sorted(matching, key=lambda punch: punch.punched_at)

    async def list_by_user_and_period(
        self, user_id: UUID, start_date: date, end_date: date
    ) -> list[Punch]:
        self.period_queries.append((user_id, start_date, end_date))
        matching = [
            punch
            for punch in self.punches.values()
            if punch.user_id == user_id and start_date <= punch.work_date <= end_date
        ]
        return sorted(matching, key=lambda punch: punch.punched_at)

    async def list_by_users_and_period(
        self, user_ids: Collection[UUID], start_date: date, end_date: date
    ) -> list[Punch]:
        self.period_queries.extend((user_id, start_date, end_date) for user_id in user_ids)
        matching = [
            punch
            for punch in self.punches.values()
            if punch.user_id in user_ids and start_date <= punch.work_date <= end_date
        ]
        return sorted(matching, key=lambda punch: punch.punched_at)

    async def list_by_date_for_users(
        self, work_date: date, user_ids: Collection[UUID]
    ) -> list[Punch]:
        matching = [
            punch
            for punch in self.punches.values()
            if punch.work_date == work_date and punch.user_id in user_ids
        ]
        return sorted(matching, key=lambda punch: punch.punched_at)

    async def get_first_work_date(self, user_id: UUID) -> date | None:
        dates = [punch.work_date for punch in self.punches.values() if punch.user_id == user_id]
        return min(dates, default=None)

    async def get_first_work_dates(self) -> dict[UUID, date]:
        firsts: dict[UUID, date] = {}
        for punch in self.punches.values():
            current = firsts.get(punch.user_id)
            if current is None or punch.work_date < current:
                firsts[punch.user_id] = punch.work_date
        return firsts


class FakePunchCorrector:
    def __init__(self, punches: InMemoryPunchRepository) -> None:
        self.punches = punches

    async def add(
        self, user_id: UUID, work_date: date, punch_type: PunchType, punched_at: datetime
    ) -> Punch:
        punch = Punch(
            id=uuid4(),
            user_id=user_id,
            type=punch_type,
            punched_at=punched_at,
            work_date=work_date,
            origin=PunchOrigin.ADJUSTMENT,
        )
        await self.punches.add(punch)
        return punch

    async def change_time(self, punch_id: UUID, punched_at: datetime) -> None:
        punch = self.punches.punches[punch_id]
        self.punches.punches[punch_id] = replace(
            punch, punched_at=punched_at, origin=PunchOrigin.ADJUSTMENT
        )

    async def remove(self, punch_id: UUID) -> None:
        del self.punches.punches[punch_id]


class LatestSchedules(MutableMapping[UUID, WorkSchedule]):
    def __init__(self, versions: dict[tuple[UUID, date], WorkSchedule]) -> None:
        self._versions = versions

    def _of(self, user_id: UUID) -> list[WorkSchedule]:
        return sorted(
            (version for (owner, _), version in self._versions.items() if owner == user_id),
            key=lambda version: version.effective_from,
        )

    def __getitem__(self, user_id: UUID) -> WorkSchedule:
        versions = self._of(user_id)
        if not versions:
            raise KeyError(user_id)
        return versions[-1]

    def __setitem__(self, user_id: UUID, schedule: WorkSchedule) -> None:
        self._versions[(user_id, schedule.effective_from)] = schedule

    def __delitem__(self, user_id: UUID) -> None:
        for key in [key for key in self._versions if key[0] == user_id]:
            del self._versions[key]

    def __iter__(self) -> Iterator[UUID]:
        return iter(dict.fromkeys(owner for owner, _ in self._versions))

    def __len__(self) -> int:
        return len({owner for owner, _ in self._versions})


class InMemoryScheduleRepository:
    def __init__(self, schedules: list[WorkSchedule] | None = None) -> None:
        self.versions: dict[tuple[UUID, date], WorkSchedule] = {
            (schedule.user_id, schedule.effective_from): schedule for schedule in schedules or []
        }
        self.schedules = LatestSchedules(self.versions)
        self.batch_queries = 0

    async def list_versions(self, user_id: UUID) -> list[WorkSchedule]:
        return sorted(
            (version for (owner, _), version in self.versions.items() if owner == user_id),
            key=lambda version: version.effective_from,
        )

    async def list_versions_for_users(self, user_ids: Collection[UUID]) -> list[WorkSchedule]:
        self.batch_queries += 1
        return sorted(
            (version for (owner, _), version in self.versions.items() if owner in user_ids),
            key=lambda version: (str(version.user_id), version.effective_from),
        )

    async def get_version(self, user_id: UUID, effective_from: date) -> WorkSchedule | None:
        return self.versions.get((user_id, effective_from))

    async def upsert_version(self, schedule: WorkSchedule) -> None:
        self.versions[(schedule.user_id, schedule.effective_from)] = schedule

    async def ensure_base_version(self, user_id: UUID, updated_at: datetime) -> bool:
        if any(owner == user_id for owner, _ in self.versions):
            return False
        base = replace(default_schedule(user_id), updated_at=updated_at)
        self.versions[(user_id, base.effective_from)] = base
        return True


class InMemoryHourBankEntryRepository:
    def __init__(self, entries: list[HourBankEntry] | None = None) -> None:
        self.entries: dict[UUID, HourBankEntry] = {entry.id: entry for entry in entries or []}

    async def add(self, entry: HourBankEntry) -> None:
        self.entries[entry.id] = entry

    async def list_by_user(self, user_id: UUID) -> list[HourBankEntry]:
        matching = [entry for entry in self.entries.values() if entry.user_id == user_id]
        return sorted(matching, key=lambda entry: (entry.work_date, entry.created_at), reverse=True)

    async def list_by_users(self, user_ids: Collection[UUID]) -> list[HourBankEntry]:
        matching = [entry for entry in self.entries.values() if entry.user_id in user_ids]
        return sorted(matching, key=lambda entry: (entry.work_date, entry.created_at), reverse=True)


class FakeMonthTotalsProvider:
    def __init__(self, balances: dict[MonthPeriod, int] | None = None) -> None:
        self.balances = balances or {}
        self.calls: list[tuple[UUID, MonthPeriod]] = []
        self.batches = 0

    async def month_totals_for(
        self,
        requests: Collection[tuple[UUID, MonthPeriod]],
        first_work_dates: Mapping[UUID, date | None],
    ) -> dict[tuple[UUID, MonthPeriod], TimesheetTotalsDto]:
        self.batches += 1
        return {(user_id, period): self._totals(user_id, period) for user_id, period in requests}

    def _totals(self, user_id: UUID, period: MonthPeriod) -> TimesheetTotalsDto:
        self.calls.append((user_id, period))
        balance = self.balances.get(period, 0)
        return TimesheetTotalsDto(
            worked_seconds=0,
            days_with_records=0,
            incomplete_days=0,
            expected_seconds=0,
            balance_seconds=balance,
            overtime_seconds=max(balance, 0),
            deficit_seconds=max(-balance, 0),
            late_seconds=0,
            early_leave_seconds=0,
            counted_days=0,
        )


class InMemoryAdjustmentRepository:
    def __init__(
        self,
        requests: list[AdjustmentRequest] | None = None,
        users: InMemoryUserRepository | None = None,
    ) -> None:
        self.requests: dict[UUID, AdjustmentRequest] = {
            request.id: request for request in requests or []
        }
        self.users = users or InMemoryUserRepository()

    def snapshot(self) -> dict[UUID, AdjustmentRequest]:
        return dict(self.requests)

    def restore(self, saved: dict[UUID, AdjustmentRequest]) -> None:
        self.requests = dict(saved)

    async def get_by_id(self, adjustment_id: UUID) -> AdjustmentRequest | None:
        return self.requests.get(adjustment_id)

    async def list_ids_for_user(self, user_id: UUID) -> list[UUID]:
        return [request.id for request in self.requests.values() if request.user_id == user_id]

    async def claim_pending(
        self,
        adjustment_id: UUID,
        decided_by: UUID,
        decided_at: datetime,
        status: AdjustmentStatus,
        note: str | None,
    ) -> bool:
        request = self.requests.get(adjustment_id)
        if request is None or request.status != AdjustmentStatus.PENDING:
            return False
        self.requests[adjustment_id] = replace(
            request,
            status=status,
            decided_by=decided_by,
            decided_at=decided_at,
            decision_note=note,
            updated_at=decided_at,
        )
        return True

    async def search_all(
        self,
        status: AdjustmentStatus | None,
        search: str | None,
        page: int,
        page_size: int,
        user_ids: Collection[UUID] | None = None,
    ) -> tuple[list[AdjustmentRequest], int]:
        term = (search or "").casefold()

        def matches(request: AdjustmentRequest) -> bool:
            if status is not None and request.status != status:
                return False
            if user_ids is not None and request.user_id not in user_ids:
                return False
            if not term:
                return True
            owner = self.users.users.get(request.user_id)
            return owner is not None and (
                term in owner.full_name.casefold() or term in owner.email.casefold()
            )

        matching = [request for request in self.requests.values() if matches(request)]
        pending = sorted(
            (request for request in matching if request.status == AdjustmentStatus.PENDING),
            key=lambda request: (request.created_at, str(request.id)),
        )
        others = sorted(
            (request for request in matching if request.status != AdjustmentStatus.PENDING),
            key=lambda request: request.created_at,
            reverse=True,
        )
        ordered = pending + others
        start = (page - 1) * page_size
        return ordered[start : start + page_size], len(ordered)

    async def count_pending(self, user_ids: Collection[UUID] | None = None) -> int:
        return sum(
            1
            for request in self.requests.values()
            if request.status == AdjustmentStatus.PENDING
            and (user_ids is None or request.user_id in user_ids)
        )

    async def count_pending_in_period(self, start: date, end: date) -> int:
        return sum(
            1
            for request in self.requests.values()
            if request.status == AdjustmentStatus.PENDING and start <= request.work_date <= end
        )

    async def add(self, request: AdjustmentRequest) -> None:
        self.requests[request.id] = request

    async def update(self, request: AdjustmentRequest) -> None:
        self.requests[request.id] = request

    async def get_by_id_for_user(
        self, adjustment_id: UUID, user_id: UUID
    ) -> AdjustmentRequest | None:
        request = self.requests.get(adjustment_id)
        return request if request and request.user_id == user_id else None

    async def exists_pending(
        self,
        user_id: UUID,
        kind: AdjustmentKind,
        work_date: date,
        punch_type: PunchType | None,
        punch_id: UUID | None,
    ) -> bool:
        for request in self.requests.values():
            if request.user_id != user_id or request.status != AdjustmentStatus.PENDING:
                continue
            if kind == AdjustmentKind.ADD:
                if (
                    request.kind == AdjustmentKind.ADD
                    and request.work_date == work_date
                    and request.punch_type == punch_type
                ):
                    return True
            elif request.punch_id == punch_id:
                return True
        return False

    async def search_by_user(
        self,
        user_id: UUID,
        status: AdjustmentStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AdjustmentRequest], int]:
        matching = [
            request
            for request in self.requests.values()
            if request.user_id == user_id and (status is None or request.status == status)
        ]
        matching.sort(key=lambda request: (request.created_at, str(request.id)), reverse=True)
        start = (page - 1) * page_size
        return matching[start : start + page_size], len(matching)


class InMemoryAbsenceRepository:
    def __init__(
        self,
        absences: list[Absence] | None = None,
        users: InMemoryUserRepository | None = None,
    ) -> None:
        self.absences: dict[UUID, Absence] = {absence.id: absence for absence in absences or []}
        self.users = users or InMemoryUserRepository()
        self.overlap_queries: list[tuple[UUID, date, date]] = []

    async def add(self, absence: Absence) -> None:
        self.absences[absence.id] = absence

    async def get_by_id(self, absence_id: UUID) -> Absence | None:
        return self.absences.get(absence_id)

    async def delete(self, absence: Absence) -> None:
        self.absences.pop(absence.id, None)

    def _overlapping(self, user_id: UUID, start: date, end: date) -> list[Absence]:
        return [
            absence
            for absence in self.absences.values()
            if absence.user_id == user_id
            and absence.start_date <= end
            and absence.end_date >= start
        ]

    async def exists_overlap(self, user_id: UUID, start: date, end: date) -> bool:
        return bool(self._overlapping(user_id, start, end))

    async def list_overlapping(self, user_id: UUID, start: date, end: date) -> list[Absence]:
        self.overlap_queries.append((user_id, start, end))
        return sorted(
            self._overlapping(user_id, start, end), key=lambda absence: absence.start_date
        )

    async def list_overlapping_for_users(
        self, user_ids: Collection[UUID], start: date, end: date
    ) -> list[Absence]:
        self.overlap_queries.extend((user_id, start, end) for user_id in user_ids)
        return sorted(
            (
                absence
                for absence in self.absences.values()
                if absence.user_id in user_ids
                and absence.start_date <= end
                and absence.end_date >= start
            ),
            key=lambda absence: absence.start_date,
        )

    async def list_covering_date(self, day: date, user_ids: Collection[UUID]) -> list[Absence]:
        return sorted(
            (
                absence
                for absence in self.absences.values()
                if absence.user_id in user_ids and absence.covers(day)
            ),
            key=lambda absence: absence.start_date,
        )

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
        term = (search or "").casefold()

        def matches(absence: Absence) -> bool:
            if user_id is not None and absence.user_id != user_id:
                return False
            if kind is not None and absence.kind != kind:
                return False
            if date_from is not None and absence.end_date < date_from:
                return False
            if date_to is not None and absence.start_date > date_to:
                return False
            if term:
                owner = self.users.users.get(absence.user_id)
                return owner is not None and (
                    term in owner.full_name.casefold() or term in owner.email.casefold()
                )
            return True

        matching = sorted(
            (absence for absence in self.absences.values() if matches(absence)),
            key=lambda absence: (absence.start_date, absence.created_at),
            reverse=True,
        )
        start = (page - 1) * page_size
        return matching[start : start + page_size], len(matching)


class InMemoryHolidayRepository:
    def __init__(self, holidays: list[Holiday] | None = None) -> None:
        self.holidays: dict[UUID, Holiday] = {holiday.id: holiday for holiday in holidays or []}
        self.range_queries: list[tuple[date, date]] = []

    async def add(self, holiday: Holiday) -> None:
        self.holidays[holiday.id] = holiday

    async def add_many(self, holidays: Collection[Holiday]) -> None:
        for holiday in holidays:
            self.holidays[holiday.id] = holiday

    async def get_by_id(self, holiday_id: UUID) -> Holiday | None:
        return self.holidays.get(holiday_id)

    async def delete(self, holiday: Holiday) -> None:
        self.holidays.pop(holiday.id, None)

    async def exists_on(self, day: date) -> bool:
        return any(holiday.date == day for holiday in self.holidays.values())

    async def existing_dates(self, start: date, end: date) -> set[date]:
        return {holiday.date for holiday in self.holidays.values() if start <= holiday.date <= end}

    async def list_between(self, start: date, end: date) -> list[Holiday]:
        self.range_queries.append((start, end))
        return sorted(
            (holiday for holiday in self.holidays.values() if start <= holiday.date <= end),
            key=lambda holiday: holiday.date,
        )


class InMemoryClosureRepository:
    def __init__(self) -> None:
        self.closures: dict[str, MonthClosure] = {}
        self.snapshots: dict[UUID, list[MonthSnapshot]] = {}

    async def add(self, closure: MonthClosure, snapshots: Sequence[MonthSnapshot]) -> None:
        self.closures[closure.month] = closure
        self.snapshots[closure.id] = list(snapshots)

    async def get_by_month(self, month: str) -> MonthClosure | None:
        return self.closures.get(month)

    async def list_all(self) -> list[MonthClosure]:
        return sorted(self.closures.values(), key=lambda closure: closure.month, reverse=True)

    async def list_snapshots(self, closure_id: UUID) -> list[MonthSnapshot]:
        return list(self.snapshots.get(closure_id, []))

    async def delete(self, closure: MonthClosure) -> None:
        self.closures.pop(closure.month, None)
        self.snapshots.pop(closure.id, None)

    async def count_snapshots(self, closure_ids: Collection[UUID]) -> dict[UUID, int]:
        return {
            closure_id: len(self.snapshots[closure_id])
            for closure_id in closure_ids
            if closure_id in self.snapshots
        }

    def snapshot(self) -> tuple[dict[str, MonthClosure], dict[UUID, list[MonthSnapshot]]]:
        return dict(self.closures), {key: list(value) for key, value in self.snapshots.items()}

    def restore(
        self, saved: tuple[dict[str, MonthClosure], dict[UUID, list[MonthSnapshot]]]
    ) -> None:
        self.closures, self.snapshots = dict(saved[0]), dict(saved[1])


class FakeMonthLock:
    def __init__(self, *closed_months: str) -> None:
        self.closed_months = set(closed_months)

    async def is_closed(self, day: date) -> bool:
        return month_of(day) in self.closed_months

    async def ensure_open(self, day: date) -> None:
        if await self.is_closed(day):
            raise MonthClosedError(month_of(day))

    async def ensure_period_open(self, start: date, end: date) -> None:
        for month in months_between(start, end):
            if month in self.closed_months:
                raise MonthClosedError(month)


class FakeClosedMonthReader:
    def __init__(
        self,
        closures: dict[str, ClosureInfo] | None = None,
        schedules: dict[tuple[UUID, str], ScheduleSnapshot] | None = None,
    ) -> None:
        self.closures = closures or {}
        self.schedules = schedules or {}

    async def get_closure(self, month: str) -> ClosureInfo | None:
        return self.closures.get(month)

    async def get_schedule_snapshots(
        self, user_ids: Collection[UUID], months: Collection[str]
    ) -> dict[tuple[UUID, str], ScheduleSnapshot]:
        return {
            key: snapshot
            for key, snapshot in self.schedules.items()
            if key[0] in user_ids and key[1] in months
        }


class FakeClosedBalanceReader:
    def __init__(self, balances: dict[tuple[UUID, str], int] | None = None) -> None:
        self.balances = balances or {}

    async def get_closed_balances_for_users(
        self, user_ids: Collection[UUID], months: Sequence[str]
    ) -> dict[UUID, dict[str, int]]:
        balances: dict[UUID, dict[str, int]] = {}
        for (user_id, month), balance in self.balances.items():
            if user_id in user_ids and month in months:
                balances.setdefault(user_id, {})[month] = balance
        return balances

    async def closed_months(self, months: Sequence[str]) -> set[str]:
        closed = {month for _, month in self.balances}
        return {month for month in months if month in closed}


class FakeAuditLogger:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def record(self, event: AuditEvent) -> None:
        self.events.append(event)


class FakeNotificationPublisher:
    def __init__(self) -> None:
        self.requests: list[NotificationRequest] = []

    async def publish(self, request: NotificationRequest) -> None:
        self.requests.append(request)


class InMemoryNotificationRepository:
    def __init__(self, notifications: list[Notification] | None = None) -> None:
        self.notifications: list[Notification] = list(notifications or [])

    async def add_many(self, notifications: Sequence[Notification]) -> None:
        for notification in notifications:
            if notification.dedupe_key is not None and await self.exists_by_dedupe_key(
                notification.user_id, notification.dedupe_key
            ):
                raise ValueError("Duplicated notification dedupe key.")
            self.notifications.append(notification)

    async def exists_by_dedupe_key(self, user_id: UUID, key: str) -> bool:
        return any(
            item.user_id == user_id and item.dedupe_key == key for item in self.notifications
        )

    async def existing_dedupe_keys(self, user_id: UUID, keys: Collection[str]) -> set[str]:
        return {
            item.dedupe_key
            for item in self.notifications
            if item.user_id == user_id and item.dedupe_key in keys and item.dedupe_key is not None
        }

    async def get_for_user(self, notification_id: UUID, user_id: UUID) -> Notification | None:
        return next(
            (
                item
                for item in self.notifications
                if item.id == notification_id and item.user_id == user_id
            ),
            None,
        )

    async def mark_read(self, notification_id: UUID, user_id: UUID, now: datetime) -> bool:
        found = await self.get_for_user(notification_id, user_id)
        if found is None:
            return False
        if found.read_at is None:
            self._replace(replace(found, read_at=now))
        return True

    async def mark_all_read(self, user_id: UUID, now: datetime) -> int:
        unread = [
            item for item in self.notifications if item.user_id == user_id and item.read_at is None
        ]
        for item in unread:
            self._replace(replace(item, read_at=now))
        return len(unread)

    async def search(
        self, user_id: UUID, unread_only: bool, page: int, page_size: int
    ) -> tuple[list[Notification], int]:
        matches = [
            item
            for item in self.notifications
            if item.user_id == user_id and (not unread_only or item.read_at is None)
        ]
        matches.sort(key=lambda item: (item.created_at, str(item.id)), reverse=True)
        start = (page - 1) * page_size
        return matches[start : start + page_size], len(matches)

    async def count_unread(self, user_id: UUID) -> int:
        return sum(
            1 for item in self.notifications if item.user_id == user_id and item.read_at is None
        )

    def _replace(self, updated: Notification) -> None:
        self.notifications = [
            updated if item.id == updated.id else item for item in self.notifications
        ]

    def snapshot(self) -> list[Notification]:
        return list(self.notifications)

    def restore(self, saved: list[Notification]) -> None:
        self.notifications = list(saved)


class FakeFindingInputReader:
    def __init__(self, days: list[DayPunches] | None = None) -> None:
        self.days: list[DayPunches] = list(days or [])
        self.reads: list[tuple[frozenset[UUID], date, date]] = []

    async def read(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> FindingInput:
        self.reads.append((frozenset(user_ids), date_from, date_to))
        start = date_from - timedelta(days=REFERENCE_DAYS)
        chosen = [
            day
            for day in self.days
            if day.user_id in user_ids and start <= day.work_date <= date_to
        ]
        return FindingInput(
            days=[day for day in chosen if day.work_date >= date_from],
            history=[day for day in chosen if day.work_date < date_from],
        )


class InMemoryDismissalRepository:
    def __init__(self, dismissals: list[Dismissal] | None = None) -> None:
        self.dismissals: dict[tuple[UUID, date, InconsistencyCode], Dismissal] = {
            dismissal.key: dismissal for dismissal in dismissals or []
        }

    async def add(self, dismissal: Dismissal) -> None:
        if dismissal.key in self.dismissals:
            raise ValueError("Duplicated dismissal.")
        self.dismissals[dismissal.key] = dismissal

    async def remove(self, dismissal: Dismissal) -> None:
        self.dismissals.pop(dismissal.key, None)

    async def get(
        self, user_id: UUID, work_date: date, code: InconsistencyCode
    ) -> Dismissal | None:
        return self.dismissals.get((user_id, work_date, code))

    async def list_for(
        self, user_ids: Collection[UUID], date_from: date, date_to: date
    ) -> list[Dismissal]:
        return [
            dismissal
            for dismissal in self.dismissals.values()
            if dismissal.user_id in user_ids and date_from <= dismissal.work_date <= date_to
        ]

    def snapshot(self) -> dict[tuple[UUID, date, InconsistencyCode], Dismissal]:
        return dict(self.dismissals)

    def restore(self, saved: dict[tuple[UUID, date, InconsistencyCode], Dismissal]) -> None:
        self.dismissals = dict(saved)


class FakeFindingExplainer:
    def __init__(self, text: str = "Explicação.", fail: bool = False) -> None:
        self.text = text
        self.fail = fail
        self.payloads: list[ExplainPayload] = []

    async def explain(self, prompt_payload: ExplainPayload) -> str:
        self.payloads.append(prompt_payload)
        if self.fail:
            raise ExternalServiceError()
        return self.text


class InMemoryWorkSiteRepository:
    def __init__(self, sites: list[WorkSite] | None = None) -> None:
        self.sites: dict[UUID, WorkSite] = {site.id: site for site in sites or []}

    async def add(self, site: WorkSite) -> None:
        self.sites[site.id] = site

    async def get(self, site_id: UUID) -> WorkSite | None:
        return self.sites.get(site_id)

    async def update(self, site: WorkSite) -> None:
        self.sites[site.id] = site

    async def delete(self, site: WorkSite) -> None:
        self.sites.pop(site.id, None)

    async def list_all(self) -> list[WorkSite]:
        return sorted(self.sites.values(), key=lambda site: site.name)

    async def list_active(self) -> list[WorkSite]:
        return [site for site in await self.list_all() if site.is_active]

    async def exists_name(self, name: str, except_id: UUID | None = None) -> bool:
        return any(
            site.name_normalized == name and site.id != except_id for site in self.sites.values()
        )

    async def count(self) -> int:
        return len(self.sites)

    async def count_active(self) -> int:
        return len(await self.list_active())

    def snapshot(self) -> dict[UUID, WorkSite]:
        return dict(self.sites)

    def restore(self, saved: dict[UUID, WorkSite]) -> None:
        self.sites = dict(saved)


class InMemorySettingsRepository:
    def __init__(self, mode: GeolocationMode | None = None) -> None:
        self.mode = mode

    async def get_mode(self) -> GeolocationMode:
        return self.mode or GeolocationMode.OFF

    async def set_mode(self, mode: GeolocationMode) -> None:
        self.mode = mode

    def snapshot(self) -> GeolocationMode | None:
        return self.mode

    def restore(self, saved: GeolocationMode | None) -> None:
        self.mode = saved


class InMemoryAcknowledgementRepository:
    def __init__(self, versions: dict[UUID, tuple[int, datetime]] | None = None) -> None:
        self.versions: dict[UUID, tuple[int, datetime]] = dict(versions or {})

    async def get_version(self, user_id: UUID) -> int | None:
        entry = self.versions.get(user_id)
        return entry[0] if entry else None

    async def upsert(self, user_id: UUID, version: int, at: datetime) -> None:
        self.versions[user_id] = (version, at)

    def snapshot(self) -> dict[UUID, tuple[int, datetime]]:
        return dict(self.versions)

    def restore(self, saved: dict[UUID, tuple[int, datetime]]) -> None:
        self.versions = dict(saved)


class InMemoryPunchLocationRepository:
    def __init__(
        self,
        locations: list[PunchLocation] | None = None,
        punches: "InMemoryPunchRepository | None" = None,
    ) -> None:
        self.locations: dict[UUID, PunchLocation] = {
            location.punch_id: location for location in locations or []
        }
        self.punches = punches
        self.summary_queries: list[set[UUID]] = []

    async def add(self, location: PunchLocation) -> None:
        self.locations[location.punch_id] = location

    async def get_summaries(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]:
        self.summary_queries.append(set(punch_ids))
        return {
            punch_id: LocationSummary(location.status, location.site_name)
            for punch_id, location in self.locations.items()
            if punch_id in punch_ids
        }

    async def get_for_punches(self, punch_ids: Collection[UUID]) -> dict[UUID, LocationSummary]:
        return await self.get_summaries(punch_ids)

    async def search(
        self,
        user_ids: Collection[UUID],
        from_: date,
        to: date,
        status: LocationStatus | None,
        page: int,
        page_size: int,
    ) -> tuple[list[PunchLocationRecord], int]:
        punches = self.punches.punches if self.punches else {}
        records = [
            PunchLocationRecord(
                location=location,
                punch_type=punches[location.punch_id].type.value,
                punched_at=punches[location.punch_id].punched_at,
            )
            for location in self.locations.values()
            if location.user_id in user_ids
            and from_ <= location.work_date <= to
            and (status is None or location.status == status)
            and location.punch_id in punches
        ]
        records.sort(key=lambda record: record.punched_at, reverse=True)
        start = (page - 1) * page_size
        return records[start : start + page_size], len(records)

    async def purge_coordinates(self, before_date: date) -> int:
        purged = 0
        for punch_id, location in list(self.locations.items()):
            if location.work_date < before_date and location.latitude is not None:
                self.locations[punch_id] = replace(
                    location, latitude=None, longitude=None, accuracy_meters=None
                )
                purged += 1
        return purged

    def snapshot(self) -> dict[UUID, PunchLocation]:
        return dict(self.locations)

    def restore(self, saved: dict[UUID, PunchLocation]) -> None:
        self.locations = dict(saved)


class FakePunchLocationPolicy:
    def __init__(
        self,
        outcome: LocationOutcome = NOT_COLLECTED,
        error: Exception | None = None,
        locations: InMemoryPunchLocationRepository | None = None,
    ) -> None:
        self.outcome = outcome
        self.error = error
        self.locations = locations
        self.evaluations: list[tuple[UUID, LocationInput | None]] = []
        self.attached: list[tuple[UUID, UUID, date, LocationOutcome]] = []

    async def evaluate(self, user_id: UUID, location: LocationInput | None) -> LocationOutcome:
        self.evaluations.append((user_id, location))
        if self.error is not None:
            raise self.error
        return self.outcome

    async def attach(
        self, punch_id: UUID, user_id: UUID, work_date: date, outcome: LocationOutcome
    ) -> None:
        if outcome.status == LocationStatus.NOT_COLLECTED:
            return
        self.attached.append((punch_id, user_id, work_date, outcome))
        if self.locations is not None:
            await self.locations.add(
                PunchLocation(
                    punch_id=punch_id,
                    user_id=user_id,
                    work_date=work_date,
                    status=outcome.status,
                    site_id=outcome.site_id,
                    site_name=outcome.site_name,
                    distance_meters=outcome.distance_meters,
                    accuracy_meters=outcome.accuracy_meters,
                    latitude=outcome.latitude,
                    longitude=outcome.longitude,
                )
            )


class InMemoryAuditLogRepository:
    def __init__(self, logs: list[AuditLog] | None = None) -> None:
        self.logs: list[AuditLog] = list(logs or [])

    async def add(self, log: AuditLog) -> None:
        self.logs.append(log)

    async def search(
        self,
        date_from: datetime | None,
        date_to: datetime | None,
        entity_type: str | None,
        action: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]:
        term = search.casefold() if search else None
        matches = [
            log
            for log in self.logs
            if (date_from is None or log.occurred_at >= date_from)
            and (date_to is None or log.occurred_at < date_to)
            and (entity_type is None or log.entity_type == entity_type)
            and (action is None or log.action == action)
            and (
                term is None
                or any(
                    term in (value or "").casefold()
                    for value in (log.actor_name, log.actor_email, log.subject_name)
                )
            )
        ]
        matches.sort(key=lambda log: (log.occurred_at, str(log.id)), reverse=True)
        start = (page - 1) * page_size
        return matches[start : start + page_size], len(matches)

    def snapshot(self) -> list[AuditLog]:
        return list(self.logs)

    def restore(self, saved: list[AuditLog]) -> None:
        self.logs = list(saved)


def open_limiter() -> InMemoryAttemptLimiter:
    return InMemoryAttemptLimiter(10_000, timedelta(minutes=1), FixedClock(datetime.now(UTC)))


class FixedClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def now(self) -> datetime:
        return self.current


class FakePasswordHasher:
    async def hash(self, password: str) -> str:
        return f"hashed:{password}"

    async def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == f"hashed:{password}"

    async def dummy_hash(self) -> str:
        return "hashed:\u0000"


class FakeTokenService:
    def create_access_token(self, user: User) -> str:
        return f"access-{user.id}"

    def decode_access_token(self, token: str) -> AccessTokenClaims:
        raise InvalidAccessTokenError()

    def issue_refresh_token(self) -> IssuedRefreshToken:
        token = f"refresh-{uuid4().hex}"
        return IssuedRefreshToken(
            token=token,
            token_hash=self.hash_refresh_token(token),
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )

    def hash_refresh_token(self, token: str) -> str:
        return f"hash:{token}"


class TransactionalStore(Protocol):
    def snapshot(self) -> Any: ...

    def restore(self, saved: Any) -> None: ...


class FakeUnitOfWork:
    def __init__(self, *stores: TransactionalStore) -> None:
        self.commits = 0
        self.rollbacks = 0
        self._stores = stores
        self._saved = [store.snapshot() for store in stores]

    async def commit(self) -> None:
        self.commits += 1
        self._saved = [store.snapshot() for store in self._stores]

    async def rollback(self) -> None:
        self.rollbacks += 1
        for store, saved in zip(self._stores, self._saved, strict=True):
            store.restore(saved)


def make_user(
    email: str = "john@punchclock.dev",
    password: str = "Secret123",
    roles: tuple[UserRole, ...] = (UserRole.EMPLOYEE,),
    full_name: str = "John Doe",
    is_active: bool = True,
    registration_number: str | None = None,
    manager_id: UUID | None = None,
    registration_status: RegistrationStatus = RegistrationStatus.APPROVED,
) -> User:
    return User(
        id=uuid4(),
        full_name=full_name,
        email=email,
        phone_number="+55 81 99999-0000",
        password_hash=f"hashed:{password}",
        roles=roles,
        created_at=datetime.now(UTC),
        is_active=is_active,
        registration_number=registration_number,
        manager_id=manager_id,
        registration_status=registration_status,
    )


def make_refresh_token(
    user: User,
    token: str,
    expires_in: timedelta = timedelta(days=7),
    revoked: bool = False,
) -> RefreshToken:
    now = datetime.now(UTC)
    stored = RefreshToken(
        id=uuid4(),
        user_id=user.id,
        token_hash=f"hash:{token}",
        expires_at=now + expires_in,
        created_at=now,
    )
    return replace(stored, revoked_at=now) if revoked else stored


def make_settings(**values: Any) -> Settings:
    return Settings(_env_file=None, jwt_secret_key=secrets.token_urlsafe(48), **values)
