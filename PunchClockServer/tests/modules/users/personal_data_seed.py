import json
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from punch_clock.core.database import Base
from punch_clock.modules.absences.infrastructure.models import AbsenceModel
from punch_clock.modules.adjustments.infrastructure.models import AdjustmentRequestModel
from punch_clock.modules.audit.infrastructure.models import AuditLogModel
from punch_clock.modules.auth.application.handlers.login_handler import email_key
from punch_clock.modules.auth.infrastructure.models import AuthAttemptModel, RefreshTokenModel
from punch_clock.modules.closures.infrastructure.models import (
    MonthClosureModel,
    MonthSnapshotModel,
)
from punch_clock.modules.geolocation.infrastructure.models import (
    LocationAcknowledgementModel,
    PunchLocationModel,
)
from punch_clock.modules.hour_bank.infrastructure.models import HourBankEntryModel
from punch_clock.modules.inconsistencies.infrastructure.models import (
    InconsistencyDismissalModel,
)
from punch_clock.modules.notifications.infrastructure.models import NotificationModel
from punch_clock.modules.punches.infrastructure.models import PunchModel
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import make_user

MARKER = "zqxmark"
WORK_MONTH = "2020-01"
WORK_DAY = date(2020, 1, 15)
DONE = datetime(2020, 1, 31, 20, tzinfo=UTC)
PASSWORD = "Secret123!"


def person(name: str, email: str, roles=(UserRole.EMPLOYEE,), **changes) -> User:
    user = make_user(email=email, full_name=name, roles=roles)
    return replace(user, password_hash=f"hashed:{PASSWORD}", **changes)


ADMIN = person("Admin", "admin@punchclock.dev", (UserRole.ADMIN,))
HR = person("Helena RH", "helena@punchclock.dev", (UserRole.HR,))
MANAGER = person("Marcos Gestor", "marcos@punchclock.dev", (UserRole.MANAGER,))
OTHER = person("Olga Colega", "olga@punchclock.dev")


def former_employee(**changes) -> User:
    user = person(
        f"Ana {MARKER.capitalize()} Lima",
        f"ana.{MARKER}@example.com",
        phone_number=f"+55 {MARKER}",
        registration_number=f"R{MARKER}",
        job_title=f"Analista {MARKER}",
        department="Financeiro",
        manager_id=MANAGER.id,
        is_active=False,
        created_at=DONE - timedelta(days=60),
    )
    return replace(user, **changes)


@dataclass(frozen=True, slots=True)
class Seeded:
    punch_ids: tuple[UUID, ...]
    adjustment_id: UUID
    closure_id: UUID


def audit(
    action: str,
    actor: User | None,
    subject: User | None,
    details: dict,
    occurred_at: datetime = DONE,
) -> AuditLogModel:
    return AuditLogModel(
        id=uuid4(),
        occurred_at=occurred_at,
        actor_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else "System",
        actor_email=actor.email if actor else None,
        action=action,
        entity_type=action.split(".")[0],
        entity_id=str(subject.id) if subject else None,
        subject_user_id=subject.id if subject else None,
        subject_name=subject.full_name if subject else None,
        details=json.dumps(details, ensure_ascii=False),
    )


async def close_month(session: AsyncSession, month: str, users: list[User]) -> UUID:
    closure = MonthClosureModel(id=uuid4(), month=month, closed_by=ADMIN.id, closed_at=DONE)
    session.add(closure)
    await session.flush()
    for user in users:
        session.add(
            MonthSnapshotModel(
                id=uuid4(),
                closure_id=closure.id,
                user_id=user.id,
                expected_seconds=28800 * 22,
                worked_seconds=28800 * 21,
                balance_seconds=-28800,
                overtime_seconds=0,
                deficit_seconds=28800,
                late_seconds=600,
                early_leave_seconds=0,
                counted_days=22,
                days_with_records=21,
                incomplete_days=0,
                absence_days=1,
                unjustified_absence_days=0,
                holiday_days=0,
                start_time=time(8),
                end_time=time(17),
                lunch_minutes=60,
                tolerance_minutes=10,
                work_days="Monday,Tuesday,Wednesday,Thursday,Friday",
            )
        )
    await session.flush()
    return closure.id


async def seed_work(session: AsyncSession, ana: User, with_closure: bool = True) -> Seeded:
    punch_ids = []
    for offset, (kind, hour) in enumerate([("Entry", 11), ("Exit", 20)]):
        punch = PunchModel(
            id=uuid4(),
            user_id=ana.id,
            type=kind,
            punched_at=datetime.combine(WORK_DAY, time(hour), UTC),
            work_date=WORK_DAY,
            origin="Clock",
        )
        session.add(punch)
        await session.flush()
        punch_ids.append(punch.id)
        session.add(
            PunchLocationModel(
                punch_id=punch.id,
                user_id=ana.id,
                status="Inside",
                site_id=None,
                site_name="Sede",
                distance_meters=12 + offset,
                accuracy_meters=8,
                latitude=-8.0476 - offset,
                longitude=-34.877,
                work_date=WORK_DAY,
            )
        )
    adjustment_id = uuid4()
    session.add_all(
        [
            LocationAcknowledgementModel(user_id=ana.id, notice_version=1, acknowledged_at=DONE),
            AbsenceModel(
                id=uuid4(),
                user_id=ana.id,
                kind="MedicalCertificate",
                start_date=date(2020, 1, 20),
                end_date=date(2020, 1, 20),
                note=f"CID F32 {MARKER}",
                created_by=HR.id,
                created_at=DONE,
            ),
            AdjustmentRequestModel(
                id=adjustment_id,
                user_id=ana.id,
                work_date=WORK_DAY,
                kind="Add",
                punch_type="LunchStart",
                punch_id=None,
                requested_at=datetime.combine(WORK_DAY, time(15), UTC),
                reason=f"Esqueci {MARKER}",
                status="Approved",
                created_at=DONE,
                updated_at=DONE,
                decided_by=MANAGER.id,
                decided_at=DONE,
                decision_note=f"Ok {MARKER}",
            ),
            HourBankEntryModel(
                id=uuid4(),
                user_id=ana.id,
                work_date=WORK_DAY,
                kind="Credit",
                seconds=3600,
                reason=f"Plantao {MARKER}",
                created_by=HR.id,
                created_at=DONE,
            ),
            InconsistencyDismissalModel(
                id=uuid4(),
                user_id=ana.id,
                work_date=WORK_DAY,
                code="IncompleteDay",
                note=f"Justificado {MARKER}",
                dismissed_by_id=MANAGER.id,
                dismissed_by_name=MANAGER.full_name,
                dismissed_at=DONE,
            ),
            InconsistencyDismissalModel(
                id=uuid4(),
                user_id=OTHER.id,
                work_date=WORK_DAY,
                code="IncompleteDay",
                note="Sem problema",
                dismissed_by_id=ana.id,
                dismissed_by_name=ana.full_name,
                dismissed_at=DONE,
            ),
            NotificationModel(
                id=uuid4(),
                user_id=ana.id,
                kind="AdjustmentApproved",
                params=json.dumps({"note": f"Ok {MARKER}"}),
                link="/adjustments",
                created_at=DONE,
            ),
            NotificationModel(
                id=uuid4(),
                user_id=MANAGER.id,
                kind="AdjustmentRequested",
                params=json.dumps({"employeeName": ana.full_name, "workDate": "2020-01-15"}),
                link=f"/adjustments/review/{adjustment_id}",
                created_at=DONE,
            ),
            RefreshTokenModel(
                id=uuid4(),
                user_id=ana.id,
                token_hash=uuid4().hex,
                expires_at=DONE + timedelta(days=7),
                created_at=DONE,
            ),
            AuthAttemptModel(id=uuid4(), key=email_key(ana.email), attempted_at=DONE),
            audit("Auth.LoginSucceeded", ana, ana, {}),
            audit(
                "Employee.Created",
                HR,
                ana,
                {
                    "email": ana.email,
                    "registrationNumber": ana.registration_number,
                    "jobTitle": ana.job_title,
                    "department": ana.department,
                    "manager": MANAGER.full_name,
                },
            ),
            audit(
                "Employee.Updated",
                HR,
                ana,
                {
                    "changes": {
                        "fullName": [f"Ana {MARKER} Antiga", ana.full_name],
                        "email": [f"old.{MARKER}@example.com", ana.email],
                    }
                },
            ),
            audit("Employee.Updated", HR, OTHER, {"changes": {"manager": [None, ana.full_name]}}),
            audit("Absence.Created", ana, OTHER, {"kind": "Vacation", "hasNote": False}),
            audit("Employee.Deactivated", ADMIN, ana, {}, DONE + timedelta(days=1)),
        ]
    )
    closure_id = await close_month(session, WORK_MONTH, [ana, OTHER]) if with_closure else uuid4()
    await session.flush()
    return Seeded(tuple(punch_ids), adjustment_id, closure_id)


async def rows_mentioning(session: AsyncSession, *needles: str) -> dict[str, int]:
    found: dict[str, int] = {}
    wanted = [needle.casefold() for needle in needles]
    for table in Base.metadata.sorted_tables:
        rows = (await session.execute(text(f'SELECT * FROM "{table.name}"'))).all()
        hits = sum(
            1 for row in rows if any(needle in repr(tuple(row)).casefold() for needle in wanted)
        )
        if hits:
            found[table.name] = hits
    return found


async def all_rows(session: AsyncSession, model) -> list:
    return list(await session.scalars(select(model)))
