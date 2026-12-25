from datetime import date, timedelta

from punch_clock.modules.absences.domain.absence_kind import AbsenceKind
from punch_clock.modules.punches.domain.punch import Punch
from punch_clock.modules.punches.domain.punch_type import PunchType
from punch_clock.modules.users.domain.user_role import UserRole
from tests.fakes import make_user
from tests.modules.absences.helpers import make_absence
from tests.modules.holidays.helpers import make_holiday
from tests.modules.team_dashboard.helpers import TODAY, manager, person
from tests.modules.timesheets.helpers import full_day, local_punch

ADMIN = make_user(email="admin@punchclock.dev", full_name="Administrador", roles=(UserRole.ADMIN,))
GESTORA = manager("Gestora Alves", "Diretoria")
ANA = person("Ana Souza", "TI", manager_id=GESTORA.id)
BRUNO = person("Bruno Lima", "RH", manager_id=GESTORA.id)
ELISA = person("Elisa Rocha", "TI", manager_id=GESTORA.id, is_active=False)
CARLA = person("Carla Dias", "Financeiro")
DAVI = person("Davi Melo", "Vendas")
EVERYONE = [ADMIN, GESTORA, ANA, BRUNO, ELISA, CARLA, DAVI]


def weekdays(first: date, last: date) -> list[date]:
    days = []
    current = first
    while current <= last:
        if current.weekday() < 5:
            days.append(current)
        current += timedelta(days=1)
    return days


def history() -> list[Punch]:
    punches: list[Punch] = []
    for day in weekdays(date(2026, 11, 2), TODAY - timedelta(days=1)):
        if day not in {date(2026, 12, 2), date(2026, 12, 10)}:
            punches += full_day(ANA.id, day)
    for day in weekdays(date(2026, 12, 1), TODAY - timedelta(days=1)):
        if day not in {date(2026, 12, 3), date(2026, 12, 8), date(2026, 12, 15)}:
            punches += full_day(BRUNO.id, day)
    punches += [
        local_punch(BRUNO.id, date(2026, 12, 8), PunchType.ENTRY, 8, 30),
        local_punch(BRUNO.id, date(2026, 12, 15), PunchType.ENTRY, 9, 0),
        local_punch(BRUNO.id, date(2026, 12, 15), PunchType.LUNCH_START, 12),
        local_punch(BRUNO.id, date(2026, 12, 15), PunchType.LUNCH_END, 13),
        local_punch(BRUNO.id, date(2026, 12, 15), PunchType.EXIT, 15),
    ]
    for day in weekdays(date(2026, 12, 1), TODAY - timedelta(days=1)):
        punches += full_day(CARLA.id, day)
    punches += [local_punch(CARLA.id, date(2026, 12, 9), PunchType.ENTRY, 8)]
    punches = [
        punch
        for punch in punches
        if not (punch.user_id == CARLA.id and punch.work_date == date(2026, 12, 9))
        or punch.type == PunchType.ENTRY
    ]
    punches += [local_punch(CARLA.id, date(2026, 12, 16), PunchType.ENTRY, 8)]
    punches = [
        punch
        for punch in punches
        if not (punch.user_id == CARLA.id and punch.work_date == date(2026, 12, 16))
        or punch.type == PunchType.ENTRY
    ]
    punches += full_day(DAVI.id, date(2026, 12, 14))
    punches += [
        local_punch(ANA.id, TODAY, PunchType.ENTRY, 8, 5),
        local_punch(ANA.id, TODAY, PunchType.LUNCH_START, 12),
    ]
    return punches


ABSENCES = [make_absence(ANA.id, date(2026, 12, 7), date(2026, 12, 7), AbsenceKind.VACATION)]
HOLIDAYS = [make_holiday(date(2026, 12, 11), "Feriado municipal")]
