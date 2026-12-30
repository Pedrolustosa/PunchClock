import asyncio
import logging
import random
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx

from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import get_session_factory
from punch_clock.core.initializer import initialize_database
from punch_clock.main import create_app
from punch_clock.modules.auth.infrastructure.jwt_token_service import JwtTokenService
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository
from punch_clock.modules.users.domain.user import User
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository

logger = logging.getLogger(__name__)

DEMO_DOMAIN = "punchclock.dev"
MARKER_EMAIL = f"ana.lima@{DEMO_DOMAIN}"
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
WORK_WEEK = WEEKDAYS[:5]
SITE = (-8.0476, -34.877)
METERS_PER_DEGREE = 111_195
MIN_WORKDAYS = 20


class DemoSeedError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Shift:
    start: time = time(8, 0)
    end: time = time(17, 0)
    lunch_minutes: int = 60
    tolerance_minutes: int = 10
    work_days: tuple[str, ...] = WORK_WEEK

    def payload(self) -> dict[str, Any]:
        return {
            "startTime": self.start.strftime("%H:%M"),
            "endTime": self.end.strftime("%H:%M"),
            "lunchMinutes": self.lunch_minutes,
            "toleranceMinutes": self.tolerance_minutes,
            "workDays": list(self.work_days),
        }


DEFAULT_SHIFT = Shift()


@dataclass(frozen=True, slots=True)
class Person:
    key: str
    full_name: str
    roles: tuple[str, ...]
    department: str
    job_title: str
    registration: str
    manager: str | None = None
    shift: Shift = DEFAULT_SHIFT

    @property
    def email(self) -> str:
        first, *rest = self.full_name.lower().split()
        return f"{first}.{rest[-1]}@{DEMO_DOMAIN}"


PEOPLE: tuple[Person, ...] = (
    Person(
        "helena", "Helena Rocha", ("HR", "Employee"), "Recursos Humanos", "Analista de RH", "RH-001"
    ),
    Person(
        "paula",
        "Paula Ribeiro",
        ("SeniorManager", "Employee"),
        "Diretoria",
        "Gerente Geral",
        "DR-001",
    ),
    Person(
        "marina",
        "Marina Alves",
        ("Manager", "Employee"),
        "Operações",
        "Coordenadora de Operações",
        "OP-010",
        "paula",
    ),
    Person(
        "rafael",
        "Rafael Costa",
        ("Manager", "Employee"),
        "Comercial",
        "Coordenador Comercial",
        "CM-020",
        "paula",
    ),
    Person(
        "ana",
        "Ana Lima",
        ("Employee",),
        "Operações",
        "Assistente de Operações",
        "OP-011",
        "marina",
    ),
    Person(
        "davi",
        "Davi Souza",
        ("Employee",),
        "Operações",
        "Analista de Operações",
        "OP-012",
        "marina",
        Shift(start=time(9, 0), end=time(18, 0)),
    ),
    Person(
        "beto",
        "Beto Nunes",
        ("Employee",),
        "Comercial",
        "Vendedor",
        "CM-021",
        "rafael",
        Shift(start=time(12, 0), end=time(18, 0), lunch_minutes=15, tolerance_minutes=5),
    ),
    Person(
        "caio",
        "Caio Prado",
        ("Employee",),
        "Logística",
        "Auxiliar de Logística",
        "LG-030",
        None,
        Shift(start=time(7, 0), end=time(16, 0), tolerance_minutes=15),
    ),
    Person(
        "dora",
        "Dora Mendes",
        ("Employee",),
        "Operações",
        "Assistente Administrativa",
        "OP-013",
        "marina",
    ),
)

BY_KEY = {person.key: person for person in PEOPLE}


@dataclass(frozen=True, slots=True)
class Calendar:
    today: date
    holidays: frozenset[date]

    @property
    def current_month(self) -> date:
        return self.today.replace(day=1)

    @property
    def previous_month(self) -> date:
        return (self.current_month - timedelta(days=1)).replace(day=1)

    @property
    def closed_month(self) -> date:
        return (self.previous_month - timedelta(days=1)).replace(day=1)

    @property
    def yesterday(self) -> date:
        return self.today - timedelta(days=1)

    def days(self, start: date, end: date) -> list[date]:
        return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]

    def workdays(self, start: date, end: date, shift: Shift = DEFAULT_SHIFT) -> list[date]:
        return [
            day
            for day in self.days(start, end)
            if WEEKDAYS[day.weekday()] in shift.work_days and day not in self.holidays
        ]

    def month_end(self, month: date) -> date:
        return (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def month_key(month: date) -> str:
    return month.strftime("%Y-%m")


@dataclass(slots=True)
class DayPlan:
    times: dict[PunchType, time]
    exact: bool = False


@dataclass(slots=True)
class Plan:
    calendar: Calendar
    absences: list[dict[str, Any]] = field(default_factory=list)
    days: dict[str, dict[date, DayPlan]] = field(default_factory=dict)
    punch_ids: dict[tuple[str, date, PunchType], UUID] = field(default_factory=dict)
    marks: dict[str, date] = field(default_factory=dict)


def shifted(value: time, minutes: int, seconds: int = 0) -> time:
    moment = datetime.combine(date(2000, 1, 1), value) + timedelta(minutes=minutes, seconds=seconds)
    return moment.time()


def regular_day(person: Person, day: date) -> DayPlan:
    rng = random.Random(f"{person.key}:{day.isoformat()}")
    shift = person.shift
    lunch_start = shifted(shift.start, 4 * 60 if shift.lunch_minutes >= 60 else 3 * 60)
    entry = shifted(shift.start, rng.randint(-7, 6), rng.randint(0, 59))
    lunch_out = shifted(lunch_start, rng.randint(-5, 10), rng.randint(0, 59))
    lunch_back = shifted(lunch_out, shift.lunch_minutes + rng.randint(-3, 6), rng.randint(0, 59))
    exit_time = shifted(shift.end, rng.randint(-6, 12), rng.randint(0, 59))
    return DayPlan(
        {
            PunchType.ENTRY: entry,
            PunchType.LUNCH_START: lunch_out,
            PunchType.LUNCH_END: lunch_back,
            PunchType.EXIT: exit_time,
        }
    )


def first_workday(calendar: Calendar, month: date, weekday: str, skip: int = 0) -> date:
    matches = [
        day
        for day in calendar.workdays(month, calendar.month_end(month))
        if WEEKDAYS[day.weekday()] == weekday
    ]
    return matches[min(skip, len(matches) - 1)]


def absence(key: str, kind: str, start: date, end: date, note: str) -> dict[str, Any]:
    return {"person": key, "kind": kind, "start": start, "end": end, "note": note}


def plan_absences(calendar: Calendar) -> list[dict[str, Any]]:
    previous = calendar.previous_month
    closed = calendar.closed_month
    vacation_start = first_workday(calendar, previous, "Monday", 1)
    vacation_days = calendar.workdays(vacation_start, vacation_start + timedelta(days=6))[:5]
    upcoming = (calendar.month_end(calendar.today) + timedelta(days=1)).replace(day=1)
    upcoming_start = first_workday(calendar, upcoming, "Monday")
    recent = calendar.workdays(calendar.today - timedelta(days=14), calendar.yesterday)
    return [
        absence(
            "ana",
            "JustifiedAbsence",
            first_workday(calendar, previous, "Wednesday"),
            first_workday(calendar, previous, "Wednesday"),
            "Consulta médica com declaração entregue ao RH",
        ),
        absence(
            "beto",
            "Vacation",
            vacation_days[0],
            vacation_days[-1],
            "Férias programadas",
        ),
        absence(
            "caio",
            "MedicalCertificate",
            recent[-6],
            recent[-6],
            "Atestado médico de um dia",
        ),
        absence(
            "davi",
            "Compensation",
            first_workday(calendar, closed, "Friday", 1),
            first_workday(calendar, closed, "Friday", 1),
            "Compensação de horas extras do trimestre",
        ),
        absence(
            "dora",
            "JustifiedAbsence",
            first_workday(calendar, closed, "Tuesday", 2),
            first_workday(calendar, closed, "Tuesday", 2),
            "Acompanhamento de familiar",
        ),
        absence(
            "ana",
            "Vacation",
            upcoming_start,
            upcoming_start + timedelta(days=4),
            "Férias aprovadas pelo gestor",
        ),
    ]


def build_plan(calendar: Calendar) -> Plan:
    plan = Plan(calendar=calendar, absences=plan_absences(calendar))
    excused: dict[str, set[date]] = {person.key: set() for person in PEOPLE}
    for item in plan.absences:
        excused[item["person"]].update(calendar.days(item["start"], item["end"]))

    for person in PEOPLE:
        workdays = [
            day
            for day in calendar.workdays(calendar.closed_month, calendar.yesterday, person.shift)
            if day not in excused[person.key]
        ]
        plan.days[person.key] = {day: regular_day(person, day) for day in workdays}

    special_days(plan, excused)
    for key, days in plan.days.items():
        for day, day_plan in days.items():
            for punch_type in day_plan.times:
                plan.punch_ids[(key, day, punch_type)] = uuid4()
    return plan


def recent_workdays(plan: Plan, key: str) -> list[date]:
    days = sorted(plan.days[key])
    if len(days) < MIN_WORKDAYS:
        raise DemoSeedError("Not enough recent workdays to build the demo scenarios.")
    return days


def special_days(plan: Plan, excused: dict[str, set[date]]) -> None:
    calendar = plan.calendar
    ana = recent_workdays(plan, "ana")
    davi = recent_workdays(plan, "davi")
    beto = recent_workdays(plan, "beto")
    caio = recent_workdays(plan, "caio")

    plan.marks["ana_incomplete"] = ana[-3]
    del plan.days["ana"][ana[-3]].times[PunchType.EXIT]
    plan.marks["ana_late"] = ana[-8]
    plan.days["ana"][ana[-8]].times[PunchType.ENTRY] = time(8, 42, 17)
    plan.marks["ana_overtime"] = ana[-5]
    plan.days["ana"][ana[-5]].times[PunchType.EXIT] = time(19, 12, 40)
    plan.marks["ana_cancelled"] = ana[-14]
    for day in ana[-19:-16]:
        plan.days["ana"][day] = DayPlan(
            {
                PunchType.ENTRY: time(8, 0),
                PunchType.LUNCH_START: time(12, 0),
                PunchType.LUNCH_END: time(13, 0),
                PunchType.EXIT: time(17, 0),
            },
            exact=True,
        )
    closed_late = sorted(day for day in plan.days["ana"] if day < calendar.previous_month)[3]
    plan.days["ana"][closed_late].times[PunchType.ENTRY] = time(8, 27, 5)

    plan.marks["davi_outlier"] = davi[-6]
    plan.days["davi"][davi[-6]].times[PunchType.ENTRY] = time(11, 4, 12)
    plan.days["davi"][davi[-6]].times[PunchType.LUNCH_START] = time(13, 30, 2)
    plan.days["davi"][davi[-6]].times[PunchType.LUNCH_END] = time(14, 28, 45)
    plan.days["davi"][davi[-6]].times[PunchType.EXIT] = time(20, 3, 9)
    short_lunch = plan.days["davi"][davi[-4]].times
    short_lunch[PunchType.LUNCH_END] = shifted(short_lunch[PunchType.LUNCH_START], 20)
    plan.days["davi"][davi[-9]].times[PunchType.EXIT] = time(16, 28, 31)
    plan.marks["davi_rejected"] = davi[-10]

    vacation = next(item for item in plan.absences if item["person"] == "beto")
    plan.marks["beto_during_vacation"] = vacation["start"]
    plan.days["beto"][vacation["start"]] = regular_day(BY_KEY["beto"], vacation["start"])
    plan.days["beto"][beto[-7]] = DayPlan(
        {
            PunchType.ENTRY: time(7, 2, 10),
            PunchType.LUNCH_START: time(12, 1, 44),
            PunchType.LUNCH_END: time(12, 17, 3),
            PunchType.EXIT: time(20, 16, 52),
        }
    )
    plan.marks["beto_changed"] = beto[-2]
    worked_holiday = sorted(
        day
        for day in calendar.holidays
        if calendar.closed_month <= day <= calendar.yesterday
        and WEEKDAYS[day.weekday()] in WORK_WEEK
        and day not in excused["beto"]
    )
    if worked_holiday:
        plan.marks["beto_holiday"] = worked_holiday[0]
        plan.days["beto"][worked_holiday[0]] = regular_day(BY_KEY["beto"], worked_holiday[0])

    quick = plan.days["caio"][caio[-5]].times
    quick[PunchType.LUNCH_START] = time(11, 0, 10)
    quick[PunchType.LUNCH_END] = time(11, 1, 5)
    plan.days["caio"][caio[-9]].times[PunchType.EXIT] = time(22, 41, 30)
    plan.marks["caio_incomplete"] = caio[-4]
    del plan.days["caio"][caio[-4]].times[PunchType.EXIT]
    plan.marks["caio_changed"] = caio[-11]


def to_punches(plan: Plan, users: dict[str, User], zone: ZoneInfo) -> list[Punch]:
    punches: list[Punch] = []
    for key, days in plan.days.items():
        for day, day_plan in days.items():
            for punch_type, moment in day_plan.times.items():
                punched_at = datetime.combine(day, moment, tzinfo=zone).astimezone(UTC)
                punches.append(
                    Punch(
                        id=plan.punch_ids[(key, day, punch_type)],
                        user_id=users[key].id,
                        type=punch_type,
                        punched_at=punched_at,
                        work_date=day,
                    )
                )
    return punches


class DemoApi:
    def __init__(self, client: httpx.AsyncClient, tokens: JwtTokenService) -> None:
        self._client = client
        self._tokens = tokens
        self._headers: dict[str, dict[str, str]] = {}

    def sign_in(self, key: str, user: User) -> None:
        self._headers[key] = {"Authorization": f"Bearer {self._tokens.create_access_token(user)}"}

    async def call(self, key: str, method: str, path: str, body: Any = None) -> Any:
        response = await self._client.request(method, path, json=body, headers=self._headers[key])
        if response.status_code >= 400:
            detail = response.text[:300]
            raise DemoSeedError(f"{method} {path} as {key} failed: {response.status_code} {detail}")
        return response.json() if response.content else None


async def load_user(email: str) -> User | None:
    async with get_session_factory()() as session:
        return await SqlAlchemyUserRepository(session).get_by_email(email)


async def load_admin() -> User:
    async with get_session_factory()() as session:
        users = SqlAlchemyUserRepository(session)
        for user_id in await users.get_company_approver_ids():
            user = await users.get_by_id(user_id)
            if user is not None and user.is_admin:
                return user
    raise DemoSeedError("No active Admin found. Set SEED_ADMIN_PASSWORD and start the API once.")


async def store_punches(punches: Iterable[Punch]) -> None:
    async with get_session_factory()() as session:
        repository = SqlAlchemyPunchRepository(session)
        for punch in punches:
            await repository.add(punch)
        await session.commit()


async def import_holidays(api: DemoApi, years: Iterable[int]) -> frozenset[date]:
    holidays: set[date] = set()
    for year in sorted(set(years)):
        await api.call("admin", "POST", "/api/holidays/import-national", {"year": year})
        listed = await api.call("admin", "GET", f"/api/holidays?year={year}")
        holidays.update(date.fromisoformat(item["date"]) for item in listed["items"])
    return frozenset(holidays)


async def create_people(api: DemoApi, password: str) -> dict[str, User]:
    users: dict[str, User] = {}
    for person in PEOPLE:
        manager = users[person.manager].id if person.manager else None
        await api.call(
            "admin" if person.key == "helena" else "helena",
            "POST",
            "/api/employees",
            {
                "fullName": person.full_name,
                "email": person.email,
                "roles": list(person.roles),
                "registrationNumber": person.registration,
                "jobTitle": person.job_title,
                "department": person.department,
                "managerId": str(manager) if manager else None,
                "password": password,
            },
        )
        user = await load_user(person.email)
        if user is None:
            raise DemoSeedError(f"Employee {person.email} was not created.")
        users[person.key] = user
        api.sign_in(person.key, user)
        if person.shift != DEFAULT_SHIFT:
            await api.call("helena", "PUT", f"/api/schedules/{user.id}", person.shift.payload())
    return users


def hhmm(value: time) -> str:
    return value.strftime("%H:%M")


async def request_adjustment(api: DemoApi, key: str, body: dict[str, Any]) -> str:
    created = await api.call(key, "POST", "/api/adjustments", body)
    return created["id"]


async def run_adjustments(api: DemoApi, plan: Plan) -> None:
    marks = plan.marks
    punch = plan.punch_ids

    await request_adjustment(
        api,
        "ana",
        {
            "kind": "Add",
            "workDate": marks["ana_incomplete"].isoformat(),
            "punchType": "Exit",
            "requestedTime": "17:06",
            "reason": "Esqueci de registrar a saída ao fim do expediente",
        },
    )
    late = await request_adjustment(
        api,
        "ana",
        {
            "kind": "Change",
            "workDate": marks["ana_late"].isoformat(),
            "punchId": str(punch[("ana", marks["ana_late"], PunchType.ENTRY)]),
            "requestedTime": "08:03",
            "reason": "O relógio travou e só registrou depois que reiniciou",
        },
    )
    await api.call(
        "marina", "POST", f"/api/adjustments/{late}/approve", {"note": "Confirmado com a portaria."}
    )
    cancelled = await request_adjustment(
        api,
        "ana",
        {
            "kind": "Change",
            "workDate": marks["ana_cancelled"].isoformat(),
            "punchId": str(punch[("ana", marks["ana_cancelled"], PunchType.EXIT)]),
            "requestedTime": "17:30",
            "reason": "Achei que tinha saído mais tarde, vou conferir antes",
        },
    )
    await api.call("ana", "POST", f"/api/adjustments/{cancelled}/cancel")

    rejected = await request_adjustment(
        api,
        "davi",
        {
            "kind": "Remove",
            "workDate": marks["davi_rejected"].isoformat(),
            "punchId": str(punch[("davi", marks["davi_rejected"], PunchType.EXIT)]),
            "reason": "A saída foi registrada por engano antes da reunião",
        },
    )
    await api.call(
        "marina",
        "POST",
        f"/api/adjustments/{rejected}/reject",
        {"note": "A saída confere com o controle de acesso do prédio."},
    )

    beto = await request_adjustment(
        api,
        "beto",
        {
            "kind": "Change",
            "workDate": marks["beto_changed"].isoformat(),
            "punchId": str(punch[("beto", marks["beto_changed"], PunchType.EXIT)]),
            "requestedTime": "18:40",
            "reason": "Fiquei para fechar o pedido de um cliente",
        },
    )
    await api.call("paula", "POST", f"/api/adjustments/{beto}/approve", None)

    await request_adjustment(
        api,
        "caio",
        {
            "kind": "Add",
            "workDate": marks["caio_incomplete"].isoformat(),
            "punchType": "Exit",
            "requestedTime": "16:05",
            "reason": "O leitor estava fora do ar na saída",
        },
    )
    caio = await request_adjustment(
        api,
        "caio",
        {
            "kind": "Change",
            "workDate": marks["caio_changed"].isoformat(),
            "punchId": str(punch[("caio", marks["caio_changed"], PunchType.ENTRY)]),
            "requestedTime": "06:55",
            "reason": "Cheguei antes para receber a carga do fornecedor",
        },
    )
    await api.call(
        "helena", "POST", f"/api/adjustments/{caio}/approve", {"note": "Recebimento confirmado."}
    )


async def run_absences(api: DemoApi, plan: Plan, users: dict[str, User]) -> None:
    for item in plan.absences:
        await api.call(
            "helena",
            "POST",
            "/api/absences",
            {
                "userId": str(users[item["person"]].id),
                "kind": item["kind"],
                "startDate": item["start"].isoformat(),
                "endDate": item["end"].isoformat(),
                "note": item["note"],
            },
        )


async def run_hour_bank(api: DemoApi, plan: Plan, users: dict[str, User]) -> None:
    calendar = plan.calendar
    entries = [
        ("ana", "Credit", 120, calendar.closed_month, "Saldo inicial migrado do sistema anterior"),
        ("caio", "Debit", 60, calendar.previous_month, "Folga concedida na sexta-feira"),
        ("davi", "Credit", 90, calendar.previous_month, "Treinamento fora do horário"),
    ]
    for key, kind, minutes, work_date, reason in entries:
        await api.call(
            "helena",
            "POST",
            f"/api/hour-bank/{users[key].id}/entries",
            {"kind": kind, "minutes": minutes, "workDate": work_date.isoformat(), "reason": reason},
        )


def site_offset(meters_north: float) -> tuple[float, float]:
    return SITE[0] + meters_north / METERS_PER_DEGREE, SITE[1]


async def run_geolocation(api: DemoApi) -> None:
    await api.call("admin", "PUT", "/api/geolocation/settings", {"mode": "Record"})
    await api.call(
        "admin",
        "POST",
        "/api/work-sites",
        {"name": "Matriz Recife", "latitude": SITE[0], "longitude": SITE[1], "radiusMeters": 150},
    )
    for key, meters in (("ana", 40.0), ("davi", 2300.0)):
        await api.call(key, "POST", "/api/geolocation/acknowledge")
        latitude, longitude = site_offset(meters)
        await api.call(
            key,
            "POST",
            "/api/punches",
            {
                "type": "Entry",
                "location": {"latitude": latitude, "longitude": longitude, "accuracyMeters": 18},
            },
        )
    await api.call("marina", "POST", "/api/punches", {"type": "Entry"})


async def run_dismissal(api: DemoApi, plan: Plan, users: dict[str, User]) -> None:
    await api.call(
        "marina",
        "POST",
        "/api/inconsistencies/dismiss",
        {
            "userId": str(users["davi"].id),
            "workDate": plan.marks["davi_outlier"].isoformat(),
            "code": "EntryTimeOutlier",
            "note": "Consulta médica avisada com antecedência",
        },
    )


async def seed_demo(settings: Settings) -> dict[str, int] | None:
    if settings.seed_demo_password is None:
        raise DemoSeedError("Set SEED_DEMO_PASSWORD to load the demo data.")
    await initialize_database(settings)
    if await load_user(MARKER_EMAIL) is not None:
        logger.info("Demo data already loaded.")
        return None

    zone = ZoneInfo(settings.work_time_zone)
    today = datetime.now(UTC).astimezone(zone).date()
    transport = httpx.ASGITransport(app=create_app(), client=("127.0.0.1", 50000))
    async with httpx.AsyncClient(transport=transport, base_url="https://demo.local") as client:
        api = DemoApi(client, JwtTokenService(settings))
        api.sign_in("admin", await load_admin())

        start = Calendar(today, frozenset()).closed_month
        upcoming = Calendar(today, frozenset()).month_end(today) + timedelta(days=1)
        holidays = await import_holidays(api, range(start.year, upcoming.year + 1))
        calendar = Calendar(today, holidays)

        users = await create_people(api, settings.seed_demo_password.get_secret_value())
        plan = build_plan(calendar)
        punches = to_punches(plan, users, zone)
        await store_punches(punches)

        await run_absences(api, plan, users)
        await run_hour_bank(api, plan, users)
        await api.call(
            "helena", "POST", "/api/closures", {"month": month_key(calendar.closed_month)}
        )
        await run_adjustments(api, plan)
        await run_geolocation(api)
        await run_dismissal(api, plan, users)
        await api.call(
            "admin", "PUT", f"/api/employees/{users['dora'].id}/active", {"isActive": False}
        )

    return {"employees": len(users), "punches": len(punches) + 3, "absences": len(plan.absences)}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        summary = asyncio.run(seed_demo(get_settings()))
    except DemoSeedError as error:
        logger.error(str(error))
        sys.exit(1)
    if summary is not None:
        logger.info(
            "Demo data loaded: %(employees)s employees, %(punches)s punches, "
            "%(absences)s absences.",
            summary,
        )


if __name__ == "__main__":
    main()
