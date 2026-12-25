from dataclasses import dataclass
from datetime import UTC, date, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from punch_clock.modules.inconsistencies.application.ports.dismissal_repository import (
    DismissalRepository,
)
from punch_clock.modules.inconsistencies.application.ports.finding_input_reader import (
    FindingInputReader,
)
from punch_clock.modules.inconsistencies.application.requests.list_findings_params import (
    MAX_PERIOD_DAYS,
)
from punch_clock.modules.inconsistencies.domain.detector import detect_findings
from punch_clock.modules.inconsistencies.domain.dismissal import Dismissal
from punch_clock.modules.inconsistencies.domain.exceptions import (
    FindingNotFoundError,
    InvalidFindingPeriodError,
)
from punch_clock.modules.inconsistencies.domain.finding import Finding
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.application.employee_loader import load_report_employees
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.clock import Clock
from punch_clock.shared.team_access import Actor, TeamAccess

DEFAULT_PERIOD_DAYS = 7


@dataclass(frozen=True, slots=True)
class FindingFilters:
    date_from: date
    date_to: date
    user_id: UUID | None = None
    department: str | None = None
    severity: Severity | None = None
    code: InconsistencyCode | None = None
    include_dismissed: bool = False


@dataclass(frozen=True, slots=True)
class FindingView:
    finding: Finding
    employee: User
    dismissal: Dismissal | None = None

    @property
    def dismissed(self) -> bool:
        return self.dismissal is not None

    def sort_key(self) -> tuple[int, int, str, str]:
        return (
            -self.finding.work_date.toordinal(),
            self.finding.severity.rank,
            self.employee.full_name.casefold(),
            self.finding.code.value,
        )


class FindingService:
    def __init__(
        self,
        users: UserRepository,
        team: TeamAccess,
        reader: FindingInputReader,
        dismissals: DismissalRepository,
        clock: Clock,
        time_zone: ZoneInfo,
    ) -> None:
        self._users = users
        self._team = team
        self._reader = reader
        self._dismissals = dismissals
        self._clock = clock
        self._time_zone = time_zone

    def today(self) -> date:
        return self._clock.now().astimezone(UTC).astimezone(self._time_zone).date()

    def resolve_period(self, date_from: date | None, date_to: date | None) -> tuple[date, date]:
        today = self.today()
        span = timedelta(days=DEFAULT_PERIOD_DAYS - 1)
        if date_to is not None:
            end = date_to
        elif date_from is not None:
            end = min(date_from + span, today)
        else:
            end = today - timedelta(days=1)
        start = date_from or end - span
        if start > end:
            raise InvalidFindingPeriodError("'from' cannot be after 'to'.", field="from")
        if (end - start).days + 1 > MAX_PERIOD_DAYS:
            raise InvalidFindingPeriodError(f"The period cannot exceed {MAX_PERIOD_DAYS} days.")
        if end > today:
            raise InvalidFindingPeriodError("'to' cannot be in the future.")
        return start, end

    async def collect(self, actor: Actor, filters: FindingFilters) -> list[FindingView]:
        employees = await self._employees(actor, filters)
        if not employees:
            return []
        user_ids = [user.id for user in employees]
        source = await self._reader.read(user_ids, filters.date_from, filters.date_to)
        findings = detect_findings(source.days, source.history)
        dismissals = {
            dismissal.key: dismissal
            for dismissal in await self._dismissals.list_for(
                user_ids, filters.date_from, filters.date_to
            )
        }
        by_id = {user.id: user for user in employees}
        views = [
            FindingView(finding, by_id[finding.user_id], dismissals.get(finding.key))
            for finding in findings
            if filters.date_from <= finding.work_date <= filters.date_to
            and finding.user_id in by_id
            and (filters.severity is None or finding.severity == filters.severity)
            and (filters.code is None or finding.code == filters.code)
        ]
        if not filters.include_dismissed:
            views = [view for view in views if not view.dismissed]
        return sorted(views, key=FindingView.sort_key)

    async def find(
        self, actor: Actor, user_id: UUID, work_date: date, code: InconsistencyCode
    ) -> FindingView:
        await self._team.ensure_can_access(actor, user_id)
        employee = await self._users.get_by_id(user_id)
        if employee is None or work_date > self.today():
            raise FindingNotFoundError()
        source = await self._reader.read([user_id], work_date, work_date)
        finding = next(
            (
                item
                for item in detect_findings(source.days, source.history)
                if item.work_date == work_date and item.code == code
            ),
            None,
        )
        if finding is None:
            raise FindingNotFoundError()
        return FindingView(finding, employee, await self._dismissals.get(user_id, work_date, code))

    async def _employees(self, actor: Actor, filters: FindingFilters) -> list[User]:
        scope = await self._team.scope(actor)
        if filters.user_id is None:
            return await load_report_employees(
                self._users, EmployeeFilter(department=filters.department), scope
            )
        await self._team.ensure_can_access(actor, filters.user_id)
        employee = await self._users.get_by_id(filters.user_id)
        if employee is None:
            return []
        if filters.department and (employee.department or "").casefold() != (
            filters.department.casefold()
        ):
            return []
        return [employee]
