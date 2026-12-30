from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "Admin"
    HR = "HR"
    SENIOR_MANAGER = "SeniorManager"
    MANAGER = "Manager"
    EMPLOYEE = "Employee"


COMPANY_ROLES = (UserRole.ADMIN, UserRole.HR)

LEADER_ROLES = (UserRole.SENIOR_MANAGER, UserRole.MANAGER)

REVIEWER_ROLES = (UserRole.ADMIN, UserRole.HR, UserRole.SENIOR_MANAGER, UserRole.MANAGER)
