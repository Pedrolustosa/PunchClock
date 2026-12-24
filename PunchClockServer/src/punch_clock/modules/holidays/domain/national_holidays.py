from datetime import date, timedelta

from punch_clock.modules.holidays.domain.easter import easter_sunday

FIXED_NATIONAL_HOLIDAYS: tuple[tuple[int, int, str], ...] = (
    (1, 1, "Confraternização Universal"),
    (4, 21, "Tiradentes"),
    (5, 1, "Dia do Trabalho"),
    (9, 7, "Independência do Brasil"),
    (10, 12, "Nossa Senhora Aparecida"),
    (11, 2, "Finados"),
    (11, 15, "Proclamação da República"),
    (11, 20, "Dia da Consciência Negra"),
    (12, 25, "Natal"),
)

GOOD_FRIDAY = "Sexta-feira Santa"


def national_holidays(year: int) -> list[tuple[date, str]]:
    holidays = [(date(year, month, day), name) for month, day, name in FIXED_NATIONAL_HOLIDAYS]
    holidays.append((easter_sunday(year) - timedelta(days=2), GOOD_FRIDAY))
    return sorted(holidays)
