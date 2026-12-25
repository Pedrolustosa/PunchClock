from collections import Counter
from collections.abc import Sequence

from punch_clock.modules.team_dashboard.domain.today_counts import TodayCounts
from punch_clock.modules.team_dashboard.domain.today_employee import TodayEmployee
from punch_clock.modules.team_dashboard.domain.today_status import (
    EXPECTED_STATUSES,
    STATUS_PRIORITY,
    TodayStatus,
)


def build_today_snapshot(
    rows: Sequence[TodayEmployee],
) -> tuple[list[TodayEmployee], TodayCounts]:
    ordered = sorted(
        rows,
        key=lambda row: (STATUS_PRIORITY[row.status], row.full_name.casefold(), str(row.user_id)),
    )
    counts = Counter(row.status for row in rows)
    return ordered, TodayCounts(
        working=counts[TodayStatus.WORKING],
        on_lunch=counts[TodayStatus.ON_LUNCH],
        finished=counts[TodayStatus.FINISHED],
        late=counts[TodayStatus.LATE],
        no_show=counts[TodayStatus.NO_SHOW],
        not_started=counts[TodayStatus.NOT_STARTED],
        absent=counts[TodayStatus.ABSENT],
        holiday=counts[TodayStatus.HOLIDAY],
        day_off=counts[TodayStatus.DAY_OFF],
        total=len(rows),
        expected_today=sum(counts[status] for status in EXPECTED_STATUSES),
    )
