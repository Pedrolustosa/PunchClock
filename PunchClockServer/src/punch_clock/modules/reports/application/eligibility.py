from collections.abc import Mapping, Sequence
from datetime import date
from uuid import UUID

from punch_clock.modules.users.domain.user import User


def started_by(
    users: Sequence[User], first_work_dates: Mapping[UUID, date], last_day: date
) -> list[User]:
    return [
        user
        for user in users
        if user.id in first_work_dates and first_work_dates[user.id] <= last_day
    ]
