from datetime import time
from typing import Any

import pytest
from pydantic import ValidationError

from punch_clock.modules.schedules.application.requests.upsert_schedule_request import (
    UpsertScheduleRequest,
)
from punch_clock.modules.schedules.domain.weekday import Weekday


def payload(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "startTime": "08:00",
        "endTime": "17:00",
        "lunchMinutes": 60,
        "toleranceMinutes": 10,
        "workDays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    }
    data.update(overrides)
    return data


def error_fields(error: ValidationError) -> list[str]:
    return [".".join(str(part) for part in item["loc"]) for item in error.errors()]


def test_valid_payload_is_accepted() -> None:
    request = UpsertScheduleRequest.model_validate(payload(startTime="07:30", endTime="23:59"))

    assert request.start_time == time(7, 30)
    assert request.end_time == time(23, 59)
    assert request.work_days[0] == Weekday.MONDAY


@pytest.mark.parametrize("value", ["8:00", "24:00", "08:00:00", "eight", "", "08:60", 800])
def test_invalid_time_format_is_rejected(value: object) -> None:
    with pytest.raises(ValidationError) as error:
        UpsertScheduleRequest.model_validate(payload(startTime=value))

    assert "startTime" in error_fields(error.value)


@pytest.mark.parametrize("end_time", ["08:00", "07:59"])
def test_end_time_not_after_start_time_is_rejected(end_time: str) -> None:
    with pytest.raises(ValidationError) as error:
        UpsertScheduleRequest.model_validate(payload(endTime=end_time))

    assert error_fields(error.value) == ["endTime"]
    assert "after the start time" in error.value.errors()[0]["msg"]


def test_lunch_longer_than_period_is_rejected() -> None:
    with pytest.raises(ValidationError) as error:
        UpsertScheduleRequest.model_validate(
            payload(startTime="08:00", endTime="10:00", lunchMinutes=120)
        )

    assert error_fields(error.value) == ["lunchMinutes"]
    assert "shorter than the time between" in error.value.errors()[0]["msg"]


@pytest.mark.parametrize(
    ("field", "value", "accepted"),
    [
        ("lunchMinutes", 0, True),
        ("lunchMinutes", 240, True),
        ("lunchMinutes", -1, False),
        ("lunchMinutes", 241, False),
        ("toleranceMinutes", 0, True),
        ("toleranceMinutes", 60, True),
        ("toleranceMinutes", -1, False),
        ("toleranceMinutes", 61, False),
    ],
)
def test_minute_limits(field: str, value: int, accepted: bool) -> None:
    data = payload(startTime="06:00", endTime="18:00", **{field: value})
    if accepted:
        UpsertScheduleRequest.model_validate(data)
        return
    with pytest.raises(ValidationError) as error:
        UpsertScheduleRequest.model_validate(data)
    assert error_fields(error.value) == [field]


@pytest.mark.parametrize("work_days", [[], ["Funday"], ["Monday", "monday"]])
def test_invalid_work_days_are_rejected(work_days: list[str]) -> None:
    with pytest.raises(ValidationError) as error:
        UpsertScheduleRequest.model_validate(payload(workDays=work_days))

    assert all(field.startswith("workDays") for field in error_fields(error.value))


def test_repeated_work_days_are_deduplicated() -> None:
    request = UpsertScheduleRequest.model_validate(
        payload(workDays=["Friday", "Monday", "Friday", "Monday"])
    )

    assert request.work_days == [Weekday.FRIDAY, Weekday.MONDAY]
