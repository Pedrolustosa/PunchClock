from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from punch_clock.core.config import get_settings
from punch_clock.maintenance.anonymization_summary import AnonymizationSummary
from punch_clock.maintenance.employee_anonymizer import EmployeeAnonymizer
from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.modules.users.domain.exceptions import AnonymizationOpenMonthsError
from punch_clock.modules.users.domain.registration_status import RegistrationStatus
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from tests.fakes import FixedClock
from tests.modules.users.personal_data_seed import (
    ADMIN,
    HR,
    MANAGER,
    OTHER,
    former_employee,
    seed_work,
)
from tests.sql_database import sql_sessions

NOW = datetime(2030, 6, 15, 12, tzinfo=UTC)
RETENTION = AnonymizationReason.RETENTION_ELAPSED
ANA = former_employee()
PENDING = replace(
    former_employee(),
    id=uuid4(),
    email="pendente@example.com",
    registration_number=None,
    registration_status=RegistrationStatus.PENDING,
)


def test_summary_describes_counts_and_reasons() -> None:
    summary = AnonymizationSummary(
        anonymized=[uuid4()],
        skipped=Counter({"user.b": 1, "user.a": 2}),
    )

    assert summary.describe() == "anonimizados: 1, ignorados: 3, motivos: user.a=2, user.b=1"
    assert AnonymizationSummary().describe() == "anonimizados: 0, ignorados: 0, motivos: nenhum"


async def test_batch_skips_pending_and_active_accounts() -> None:
    async with sql_sessions(ADMIN, HR, MANAGER, OTHER, ANA, PENDING) as factory:
        async with factory() as session:
            await seed_work(session, ANA)
            await session.commit()
            candidates = await SqlAlchemyUserRepository(session).list_anonymization_candidates()
        anonymizer = EmployeeAnonymizer(factory, get_settings(), FixedClock(NOW))

        summary = await anonymizer.anonymize_inactive(365, RETENTION, dry_run=False)

        async with factory() as session:
            stored = await SqlAlchemyUserRepository(session).get_by_id(ANA.id)

    assert [user.id for user in candidates] == [ANA.id]
    assert summary.anonymized == [ANA.id]
    assert summary.skipped == Counter()
    assert stored is not None and stored.anonymized_at == NOW


async def test_single_user_errors_reach_the_caller() -> None:
    async with sql_sessions(ADMIN, HR, MANAGER, OTHER, ANA) as factory:
        async with factory() as session:
            await seed_work(session, ANA, with_closure=False)
            await session.commit()
        anonymizer = EmployeeAnonymizer(factory, get_settings(), FixedClock(NOW))

        with pytest.raises(AnonymizationOpenMonthsError):
            await anonymizer.anonymize(ANA.id, RETENTION, False, dry_run=True)
