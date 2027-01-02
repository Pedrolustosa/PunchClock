import hashlib
from collections.abc import Sequence
from datetime import date, timedelta
from uuid import UUID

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
from punch_clock.modules.users.domain.user import User
from punch_clock.shared.personal_data import UserActivity

ANONYMIZED_NAME_PREFIX = "Ex-funcionário"

ANONYMIZED_EMAIL_DOMAIN = "anonymized.invalid"

NAME_HASH_LENGTH = 6


def anonymized_name(user_id: UUID) -> str:
    digest = hashlib.sha256(str(user_id).encode()).hexdigest()[:NAME_HASH_LENGTH]
    return f"{ANONYMIZED_NAME_PREFIX} {digest}"


def anonymized_email(user_id: UUID) -> str:
    return f"anonymized-{user_id}@{ANONYMIZED_EMAIL_DOMAIN}"


def is_retention_pending(last_activity: date | None, today: date, min_days: int) -> bool:
    if last_activity is None or min_days == 0:
        return False
    return last_activity > today - timedelta(days=min_days)


def check_eligibility(
    user: User,
    activity: UserActivity,
    open_months: Sequence[str],
    today: date,
    min_days: int,
    reason: AnonymizationReason,
    override_retention: bool,
) -> bool:
    if user.is_anonymized:
        raise UserAnonymizedError()
    if user.is_pending:
        raise AnonymizationPendingRegistrationError()
    if user.is_active:
        raise AnonymizationActiveUserError()
    if activity.has_pending_adjustments:
        raise AnonymizationPendingAdjustmentsError()
    if open_months:
        raise AnonymizationOpenMonthsError(open_months)
    if override_retention and reason != AnonymizationReason.DATA_SUBJECT_REQUEST:
        raise AnonymizationOverrideNotAllowedError()
    if not is_retention_pending(activity.last_activity, today, min_days):
        return False
    if override_retention:
        return True
    assert activity.last_activity is not None
    raise AnonymizationRetentionError(min_days, activity.last_activity)
