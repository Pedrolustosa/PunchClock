from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from punch_clock.modules.absences.domain.absence import Absence
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind

NOW = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
TODAY = date(2026, 12, 23)


def make_absence(
    user_id: UUID,
    start: date,
    end: date | None = None,
    kind: AbsenceKind = AbsenceKind.VACATION,
    note: str | None = None,
    created_at: datetime = NOW,
) -> Absence:
    return Absence(
        id=uuid4(),
        user_id=user_id,
        kind=kind,
        start_date=start,
        end_date=end or start,
        note=note,
        created_by=uuid4(),
        created_at=created_at,
    )
