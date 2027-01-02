import re
from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from pydantic import TypeAdapter, ValidationError
from pydantic.networks import EmailStr

from punch_clock.modules.users.domain.anonymization import (
    anonymized_email,
    anonymized_name,
    check_eligibility,
    is_retention_pending,
)
from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.exceptions import (
    AnonymizationActiveUserError,
    AnonymizationOpenMonthsError,
    AnonymizationOverrideNotAllowedError,
    AnonymizationPendingAdjustmentsError,
    AnonymizationPendingRegistrationError,
    AnonymizationRetentionError,
    UserAnonymizedError,
)
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.shared.personal_data import UserActivity, month_key, months_between
from tests.fakes import make_user

TODAY = date(2030, 6, 15)
FIXED_ID = UUID("12345678-1234-5678-1234-567812345678")
OLD = UserActivity(last_activity=date(2020, 1, 31), months=frozenset({"2020-01"}))
RETENTION = AnonymizationReason.RETENTION_ELAPSED
REQUEST = AnonymizationReason.DATA_SUBJECT_REQUEST


def inactive_user():
    return make_user(is_active=False)


def eligible(
    user=None,
    activity: UserActivity = OLD,
    open_months: tuple[str, ...] = (),
    min_days: int = 1825,
    reason: AnonymizationReason = RETENTION,
    override: bool = False,
) -> bool:
    return check_eligibility(
        user or inactive_user(), activity, open_months, TODAY, min_days, reason, override
    )


def test_anonymized_name_is_deterministic_and_short() -> None:
    assert anonymized_name(FIXED_ID) == anonymized_name(FIXED_ID)
    assert re.fullmatch(r"Ex-funcionário [0-9a-f]{6}", anonymized_name(FIXED_ID))


def test_anonymized_values_differ_per_id() -> None:
    ids = [uuid4() for _ in range(200)]

    assert len({anonymized_email(item) for item in ids}) == len(ids)
    assert len({anonymized_name(item) for item in ids}) > 190


def test_anonymized_email_keeps_the_id_and_a_reserved_domain() -> None:
    email = anonymized_email(FIXED_ID)

    assert email == f"anonymized-{FIXED_ID}@anonymized.invalid"
    assert len(email) <= 254


def test_anonymized_email_can_never_be_used_to_sign_up() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(EmailStr).validate_python(anonymized_email(FIXED_ID))


def test_inactive_user_with_old_activity_is_eligible_without_override() -> None:
    assert eligible() is False


def test_rejected_registration_is_eligible() -> None:
    user = make_user(is_active=False, registration_status=RegistrationStatus.REJECTED)

    assert eligible(user) is False


@pytest.mark.parametrize(
    ("user", "error"),
    [
        (make_user(is_active=True), AnonymizationActiveUserError),
        (
            make_user(is_active=False, registration_status=RegistrationStatus.PENDING),
            AnonymizationPendingRegistrationError,
        ),
        (
            replace(make_user(is_active=False), anonymized_at=datetime(2030, 1, 1, tzinfo=UTC)),
            UserAnonymizedError,
        ),
    ],
    ids=["active", "pending", "already-anonymized"],
)
def test_account_state_is_checked(user, error) -> None:
    with pytest.raises(error):
        eligible(user)


def test_pending_adjustments_block() -> None:
    with pytest.raises(AnonymizationPendingAdjustmentsError):
        eligible(activity=replace(OLD, has_pending_adjustments=True))


def test_open_months_block_and_are_listed() -> None:
    with pytest.raises(AnonymizationOpenMonthsError) as raised:
        eligible(open_months=("2030-05", "2030-06"))

    assert raised.value.params == {"months": "2030-05, 2030-06"}
    assert raised.value.code == "user.anonymization_open_months"


def test_recent_activity_blocks_with_the_period_and_the_date() -> None:
    recent = UserActivity(last_activity=date(2029, 1, 10))

    with pytest.raises(AnonymizationRetentionError) as raised:
        eligible(activity=recent)

    assert raised.value.params == {"minDays": 1825, "lastActivity": "2029-01-10"}


def test_override_needs_a_data_subject_request() -> None:
    recent = UserActivity(last_activity=date(2029, 1, 10))

    with pytest.raises(AnonymizationOverrideNotAllowedError):
        eligible(activity=recent, reason=AnonymizationReason.OTHER, override=True)


def test_override_with_a_data_subject_request_skips_the_period() -> None:
    recent = UserActivity(last_activity=date(2029, 1, 10))

    assert eligible(activity=recent, reason=REQUEST, override=True) is True


def test_override_not_needed_is_not_reported() -> None:
    assert eligible(reason=REQUEST, override=True) is False


def test_zero_days_removes_the_period() -> None:
    assert eligible(activity=UserActivity(last_activity=TODAY), min_days=0) is False


@pytest.mark.parametrize(
    ("last", "expected"),
    [(None, False), (date(2025, 6, 15), False), (date(2025, 6, 16), True), (TODAY, True)],
)
def test_retention_boundary(last: date | None, expected: bool) -> None:
    assert is_retention_pending(last, TODAY, 1826) is expected


def test_activity_is_combined_across_modules() -> None:
    combined = UserActivity.combine(
        [
            UserActivity(last_activity=date(2020, 1, 2), months=frozenset({"2020-01"})),
            UserActivity(),
            UserActivity(last_activity=date(2021, 3, 4), has_pending_adjustments=True),
        ]
    )

    assert combined == UserActivity(
        last_activity=date(2021, 3, 4),
        months=frozenset({"2020-01"}),
        has_pending_adjustments=True,
    )


def test_months_between_spans_the_year() -> None:
    assert months_between(date(2020, 11, 20), date(2021, 2, 1)) == {
        "2020-11",
        "2020-12",
        "2021-01",
        "2021-02",
    }
    assert month_key(date(2021, 2, 1)) == "2021-02"
