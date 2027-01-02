import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import punch_clock.main
from punch_clock.core.database import get_session
from punch_clock.core.dependencies import get_password_hasher
from punch_clock.modules.absences.infrastructure.models import AbsenceModel
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.closures.infrastructure.models import MonthSnapshotModel
from punch_clock.modules.geolocation.infrastructure.models import PunchLocationModel
from punch_clock.modules.hour_bank.infrastructure.models import HourBankEntryModel
from punch_clock.modules.punches.infrastructure.models import PunchModel
from punch_clock.modules.users.domain.anonymization import anonymized_name
from tests.fakes import FakePasswordHasher
from tests.modules.users.personal_data_seed import (
    ADMIN,
    HR,
    MANAGER,
    MARKER,
    OTHER,
    PASSWORD,
    WORK_MONTH,
    all_rows,
    former_employee,
    rows_mentioning,
    seed_work,
)
from tests.sql_database import sql_sessions

APPLICATION = punch_clock.main.app
ANA = former_employee()
EMPLOYEES = "/api/employees"


@pytest.fixture
async def factory(tmp_path: Path) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    async with sql_sessions(ADMIN, HR, MANAGER, OTHER, ANA, path=tmp_path / "e2e.db") as made:
        async with made() as session:
            await seed_work(session, ANA)
            await session.commit()
        yield made


@pytest.fixture
async def client(factory) -> AsyncIterator[httpx.AsyncClient]:
    async def session() -> AsyncIterator[AsyncSession]:
        async with factory() as opened:
            yield opened

    APPLICATION.dependency_overrides[get_session] = session
    APPLICATION.dependency_overrides[get_password_hasher] = FakePasswordHasher
    transport = httpx.ASGITransport(app=APPLICATION)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as opened:
        yield opened
    APPLICATION.dependency_overrides.clear()


async def sign_in(client: httpx.AsyncClient, email: str) -> dict[str, str]:
    response = await client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    client.cookies.clear()
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


async def anonymize(client, headers, **body) -> httpx.Response:
    payload = {"reasonCode": "RetentionElapsed", **body}
    return await client.post(f"{EMPLOYEES}/{ANA.id}/anonymize", json=payload, headers=headers)


async def work_records(factory) -> dict[str, list]:
    async with factory() as session:
        punches = await all_rows(session, PunchModel)
        snapshots = await all_rows(session, MonthSnapshotModel)
        absences = await all_rows(session, AbsenceModel)
        entries = await all_rows(session, HourBankEntryModel)
        locations = await all_rows(session, PunchLocationModel)
    return {
        "punches": sorted((p.id, p.type, p.punched_at, p.work_date) for p in punches),
        "snapshots": sorted(
            (s.user_id, s.worked_seconds, s.balance_seconds, s.absence_days) for s in snapshots
        ),
        "absences": sorted((a.id, a.kind, a.start_date, a.end_date) for a in absences),
        "entries": sorted((e.id, e.kind, e.seconds, e.work_date) for e in entries),
        "locations": sorted(
            (x.punch_id, x.status, x.site_name, x.distance_meters) for x in locations
        ),
    }


async def test_nothing_personal_is_left_in_any_table(client, factory) -> None:
    admin = await sign_in(client, ADMIN.email)
    async with factory() as session:
        before = await rows_mentioning(session, MARKER, ANA.email)
    records = await work_records(factory)

    response = await anonymize(client, admin)

    assert response.status_code == 200, response.text
    assert before.keys() >= {
        "users",
        "absences",
        "adjustment_requests",
        "hour_bank_entries",
        "inconsistency_dismissals",
        "notifications",
        "audit_logs",
    }
    async with factory() as session:
        assert await rows_mentioning(session, MARKER, ANA.email) == {}
        locations = await all_rows(session, PunchLocationModel)
    assert {(x.latitude, x.longitude, x.accuracy_meters) for x in locations} == {(None,) * 3}
    assert await work_records(factory) == records


async def test_result_and_audit_event_carry_no_removed_data(client, factory) -> None:
    admin = await sign_in(client, ADMIN.email)

    response = await anonymize(client, admin)

    body = response.json()
    assert set(body) == {"anonymizedAt", "tables", "retentionOverridden"}
    assert body["retentionOverridden"] is False
    async with factory() as session:
        [event] = await session.scalars(
            select(AuditLogModel).where(AuditLogModel.action == "Employee.Anonymized")
        )
    details = json.loads(event.details)
    assert details["source"] == "Api"
    assert details["tables"] == body["tables"]
    assert MARKER not in event.details.casefold()
    assert ANA.email not in event.details


async def test_period_report_keeps_the_employee_under_the_new_name(client, factory) -> None:
    admin = await sign_in(client, ADMIN.email)
    before = await client.get(
        "/api/reports/monthly-summary", params={"month": WORK_MONTH}, headers=admin
    )

    await anonymize(client, admin)
    after = await client.get(
        "/api/reports/monthly-summary", params={"month": WORK_MONTH}, headers=admin
    )

    rows_before = {row["employee"]["id"]: row for row in before.json()["items"]}
    rows_after = {row["employee"]["id"]: row for row in after.json()["items"]}
    assert rows_after.keys() == rows_before.keys()
    ana = rows_after[str(ANA.id)]
    assert ana["employee"]["fullName"] == anonymized_name(ANA.id)
    assert ana["workedSeconds"] == rows_before[str(ANA.id)]["workedSeconds"]
    assert after.json()["totals"] == before.json()["totals"]


async def test_afterwards_the_account_is_read_only_and_hidden(client) -> None:
    admin = await sign_in(client, ADMIN.email)
    await anonymize(client, admin)

    update = await client.put(
        f"{EMPLOYEES}/{ANA.id}",
        json={
            "fullName": "Ana Volta",
            "email": "ana.volta@punchclock.dev",
            "roles": ["Employee"],
            "registrationNumber": None,
            "jobTitle": None,
            "department": None,
            "managerId": None,
        },
        headers=admin,
    )
    reactivate = await client.put(
        f"{EMPLOYEES}/{ANA.id}/active", json={"isActive": True}, headers=admin
    )
    repeat = await anonymize(client, admin)
    login = await client.post("/api/auth/login", json={"email": ANA.email, "password": PASSWORD})
    default_list = await client.get(EMPLOYEES, params={"pageSize": 100}, headers=admin)
    with_anonymized = await client.get(
        EMPLOYEES, params={"pageSize": 100, "includeAnonymized": "true"}, headers=admin
    )
    detail = await client.get(f"{EMPLOYEES}/{ANA.id}", headers=admin)

    assert (update.status_code, update.json()["code"]) == (409, "user.anonymized")
    assert (reactivate.status_code, reactivate.json()["code"]) == (409, "user.anonymized")
    assert (repeat.status_code, repeat.json()["code"]) == (409, "user.anonymized")
    assert login.status_code == 401
    assert str(ANA.id) not in {item["id"] for item in default_list.json()["items"]}
    assert str(ANA.id) in {item["id"] for item in with_anonymized.json()["items"]}
    assert detail.status_code == 200
    assert detail.json()["anonymizedAt"] is not None
    assert detail.json()["fullName"] == anonymized_name(ANA.id)


@pytest.mark.parametrize("email", [HR.email, MANAGER.email, OTHER.email])
async def test_only_admins_may_anonymize(client, email: str) -> None:
    headers = await sign_in(client, email)

    response = await anonymize(client, headers)

    assert response.status_code == 403


async def test_eligibility_errors_are_conflicts_with_a_code(client) -> None:
    admin = await sign_in(client, ADMIN.email)

    response = await anonymize(client, admin, overrideRetention=True)

    assert response.status_code == 409
    assert response.json()["code"] == "user.anonymization_override_not_allowed"


async def test_unknown_reason_is_rejected(client) -> None:
    admin = await sign_in(client, ADMIN.email)

    response = await anonymize(client, admin, reasonCode="Because")

    assert response.status_code == 422


async def test_anonymized_email_cannot_be_reused_for_a_new_employee(client) -> None:
    admin = await sign_in(client, ADMIN.email)
    await anonymize(client, admin)

    response = await client.post(
        EMPLOYEES,
        json={
            "fullName": "Intrusa",
            "email": f"anonymized-{ANA.id}@anonymized.invalid",
            "password": "Strong#Pass123",
            "roles": ["Employee"],
        },
        headers=admin,
    )

    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == ["email"]
