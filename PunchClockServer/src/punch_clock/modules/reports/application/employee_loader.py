from punch_clock.modules.reports.application.employee_filter import EmployeeFilter
from punch_clock.modules.reports.domain.exceptions import ReportTooLargeError
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.team_access import TeamScope

MAX_REPORT_EMPLOYEES = 500


async def load_report_employees(
    users: UserRepository, filters: EmployeeFilter, scope: TeamScope
) -> list[User]:
    employees = await users.list_for_report(
        filters.status, filters.department, filters.search, scope.restriction()
    )
    if len(employees) > MAX_REPORT_EMPLOYEES:
        raise ReportTooLargeError(MAX_REPORT_EMPLOYEES)
    return employees
