from typing import Any

import pytest
from pydantic import ValidationError

from punch_clock.modules.users.application.requests.create_employee_request import (
    CreateEmployeeRequest,
)
from punch_clock.modules.users.application.requests.list_employees_request import (
    ListEmployeesRequest,
)
from punch_clock.modules.users.application.requests.update_employee_request import (
    UpdateEmployeeRequest,
)
from punch_clock.modules.users.domain.employee_status import EmployeeStatus
from punch_clock.modules.users.domain.user_role import UserRole


def create_payload(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "fullName": "Maria Silva",
        "email": "maria@punchclock.dev",
        "password": "Secret123",
        "roles": ["Employee"],
        "registrationNumber": "ab-123",
        "jobTitle": "  Analyst  ",
        "department": "Finance",
    }
    data.update(overrides)
    return data


def error_fields(error: ValidationError) -> list[str]:
    return [".".join(str(part) for part in item["loc"]) for item in error.errors()]


def test_optional_fields_are_normalized() -> None:
    request = CreateEmployeeRequest.model_validate(
        create_payload(registrationNumber="  ab-123 ", jobTitle="  Analyst  ", department="   ")
    )

    assert request.registration_number == "AB-123"
    assert request.job_title == "Analyst"
    assert request.department is None


@pytest.mark.parametrize("value", ["", "   ", None])
def test_blank_registration_number_becomes_null(value: str | None) -> None:
    request = UpdateEmployeeRequest.model_validate(
        {
            "fullName": "Maria",
            "email": "maria@punchclock.dev",
            "roles": ["Employee"],
            "registrationNumber": value,
            "jobTitle": "",
        }
    )

    assert request.registration_number is None
    assert request.job_title is None


@pytest.mark.parametrize("value", ["AB 123", "AB_123", "ÁB-1", "AB#1", "A" * 21])
def test_invalid_registration_number_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError) as error:
        CreateEmployeeRequest.model_validate(create_payload(registrationNumber=value))

    assert error_fields(error.value) == ["registrationNumber"]


def test_registration_number_with_twenty_characters_is_accepted() -> None:
    request = CreateEmployeeRequest.model_validate(create_payload(registrationNumber="a" * 20))

    assert request.registration_number == "A" * 20


@pytest.mark.parametrize("field", ["jobTitle", "department"])
def test_details_longer_than_80_characters_are_rejected(field: str) -> None:
    with pytest.raises(ValidationError) as error:
        CreateEmployeeRequest.model_validate(create_payload(**{field: "x" * 81}))

    assert error_fields(error.value) == [field]


@pytest.mark.parametrize("roles", [[], ["Supervisor"]])
def test_invalid_roles_are_rejected(roles: list[str]) -> None:
    with pytest.raises(ValidationError) as error:
        CreateEmployeeRequest.model_validate(create_payload(roles=roles))

    assert all(field.startswith("roles") for field in error_fields(error.value))


def test_repeated_roles_are_deduplicated() -> None:
    request = CreateEmployeeRequest.model_validate(
        create_payload(roles=["Employee", "Admin", "Employee"])
    )

    assert request.roles == [UserRole.EMPLOYEE, UserRole.ADMIN]


@pytest.mark.parametrize("password", ["short1A", "alllowercase1", "NoNumbersHere"])
def test_password_policy_matches_registration(password: str) -> None:
    with pytest.raises(ValidationError) as error:
        CreateEmployeeRequest.model_validate(create_payload(password=password))

    assert error_fields(error.value) == ["password"]


def test_list_request_defaults() -> None:
    request = ListEmployeesRequest.model_validate({})

    assert request.status == EmployeeStatus.ALL
    assert request.page == 1
    assert request.page_size == 10
    assert request.search is None


def test_list_request_reads_camel_case_and_normalizes_search() -> None:
    request = ListEmployeesRequest.model_validate(
        {"pageSize": "25", "page": "3", "status": "inactive", "search": "  ana "}
    )

    assert request.page_size == 25
    assert request.page == 3
    assert request.status == EmployeeStatus.INACTIVE
    assert request.search == "ana"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"pageSize": 0}, "pageSize"),
        ({"pageSize": 101}, "pageSize"),
        ({"page": 0}, "page"),
        ({"status": "archived"}, "status"),
    ],
)
def test_invalid_list_parameters_are_rejected(payload: dict[str, Any], field: str) -> None:
    with pytest.raises(ValidationError) as error:
        ListEmployeesRequest.model_validate(payload)

    assert error_fields(error.value) == [field]
