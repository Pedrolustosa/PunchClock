from datetime import date, timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.inconsistencies.domain.detector import detect_findings
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity
from tests.modules.inconsistencies.helpers import make_day

ANA = uuid4()
BIA = uuid4()
MONDAY = date(2026, 12, 7)


def codes(findings, code: InconsistencyCode):
    return [finding for finding in findings if finding.code == code]


class TestIdenticalTimes:
    def test_three_identical_workdays_flag_only_the_last(self) -> None:
        days = [make_day(ANA, MONDAY + timedelta(days=offset)) for offset in range(3)]

        found = codes(detect_findings(days, []), InconsistencyCode.IDENTICAL_TIMES)

        assert [finding.work_date for finding in found] == [MONDAY + timedelta(days=2)]
        assert found[0].severity == Severity.MEDIUM
        assert found[0].facts == {"days": 3, "times": "08:00, 12:00, 13:00, 17:00"}

    def test_one_minute_difference_breaks_it(self) -> None:
        days = [
            make_day(ANA, MONDAY),
            make_day(ANA, MONDAY + timedelta(days=1), ("08:00", "12:00", "13:01", "17:00")),
            make_day(ANA, MONDAY + timedelta(days=2)),
        ]

        assert codes(detect_findings(days, []), InconsistencyCode.IDENTICAL_TIMES) == []

    def test_days_with_a_single_punch_are_ignored(self) -> None:
        days = [make_day(ANA, MONDAY + timedelta(days=offset), ("08:00",)) for offset in range(3)]

        assert codes(detect_findings(days, []), InconsistencyCode.IDENTICAL_TIMES) == []

    def test_weekend_without_punches_keeps_the_sequence(self) -> None:
        thursday = date(2026, 12, 10)
        days = [make_day(ANA, thursday), make_day(ANA, thursday + timedelta(days=1))]
        days.append(make_day(ANA, thursday + timedelta(days=4)))

        found = codes(detect_findings(days, []), InconsistencyCode.IDENTICAL_TIMES)

        assert [finding.work_date for finding in found] == [date(2026, 12, 14)]

    def test_history_days_count_for_the_sequence(self) -> None:
        history = [make_day(ANA, MONDAY), make_day(ANA, MONDAY + timedelta(days=1))]
        days = [make_day(ANA, MONDAY + timedelta(days=2))]

        found = codes(detect_findings(days, history), InconsistencyCode.IDENTICAL_TIMES)

        assert len(found) == 1

    def test_other_users_do_not_mix(self) -> None:
        days = [
            make_day(ANA, MONDAY),
            make_day(BIA, MONDAY + timedelta(days=1)),
            make_day(ANA, MONDAY + timedelta(days=2)),
        ]

        assert codes(detect_findings(days, []), InconsistencyCode.IDENTICAL_TIMES) == []


def reference(count: int, end: date = date(2026, 12, 10)) -> list:
    entries = ["07:58", "08:00", "08:02", "08:01", "07:59"]
    return [
        make_day(ANA, end - timedelta(days=offset + 1), (entries[offset % len(entries)], "17:00"))
        for offset in range(count)
    ]


class TestEntryTimeOutlier:
    DAY = date(2026, 12, 10)

    def test_entry_far_from_the_median_is_flagged(self) -> None:
        found = codes(
            detect_findings([make_day(ANA, self.DAY, ("09:00", "17:00"))], reference(10)),
            InconsistencyCode.ENTRY_TIME_OUTLIER,
        )

        assert len(found) == 1
        assert found[0].severity == Severity.LOW
        assert found[0].facts == {"entry": "09:00", "median": "08:00", "diffMinutes": 60}

    def test_difference_below_the_floor_is_not_flagged(self) -> None:
        found = detect_findings([make_day(ANA, self.DAY, ("08:40", "17:00"))], reference(10))

        assert codes(found, InconsistencyCode.ENTRY_TIME_OUTLIER) == []

    def test_nine_reference_days_are_not_enough(self) -> None:
        found = detect_findings([make_day(ANA, self.DAY, ("10:00", "17:00"))], reference(9))

        assert codes(found, InconsistencyCode.ENTRY_TIME_OUTLIER) == []

    def test_analyzed_day_is_not_in_its_own_reference(self) -> None:
        analyzed = make_day(ANA, self.DAY, ("10:00", "17:00"))

        found = detect_findings([analyzed], [*reference(9), analyzed])

        assert codes(found, InconsistencyCode.ENTRY_TIME_OUTLIER) == []

    def test_reference_older_than_sixty_days_is_ignored(self) -> None:
        old = reference(10, end=self.DAY - timedelta(days=60))

        found = detect_findings([make_day(ANA, self.DAY, ("10:00", "17:00"))], old)

        assert codes(found, InconsistencyCode.ENTRY_TIME_OUTLIER) == []

    def test_day_without_entry_is_ignored(self) -> None:
        day = make_day(ANA, self.DAY, ("12:00", "13:00"), types=("LunchStart", "LunchEnd"))

        assert (
            codes(detect_findings([day], reference(10)), InconsistencyCode.ENTRY_TIME_OUTLIER) == []
        )


class TestLunchOutOfRange:
    @pytest.mark.parametrize(
        ("lunch_end", "expected"),
        [("12:29", True), ("12:30", False), ("14:01", True), ("14:00", False)],
    )
    def test_limits(self, lunch_end: str, expected: bool) -> None:
        day = make_day(ANA, MONDAY, ("08:00", "12:00", lunch_end, "17:00"))

        found = codes(detect_findings([day], []), InconsistencyCode.LUNCH_OUT_OF_RANGE)

        assert bool(found) is expected

    def test_facts_and_severity(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00", "12:00", "12:20", "17:00"))

        [found] = codes(detect_findings([day], []), InconsistencyCode.LUNCH_OUT_OF_RANGE)

        assert found.severity == Severity.MEDIUM
        assert found.facts == {"actualMinutes": 20, "expectedMinutes": 60}

    def test_without_lunch_end_is_ignored(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00", "12:00"), types=("Entry", "LunchStart"))

        assert codes(detect_findings([day], []), InconsistencyCode.LUNCH_OUT_OF_RANGE) == []

    def test_without_expected_lunch_is_ignored(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00", "12:00", "12:05", "17:00"), lunch=None)

        assert codes(detect_findings([day], []), InconsistencyCode.LUNCH_OUT_OF_RANGE) == []


class TestLongDay:
    @pytest.mark.parametrize(("exit_time", "expected"), [("19:00", False), ("19:01", True)])
    def test_twelve_hours_after_lunch(self, exit_time: str, expected: bool) -> None:
        day = make_day(ANA, MONDAY, ("06:00", "12:00", "13:00", exit_time))

        found = codes(detect_findings([day], []), InconsistencyCode.LONG_DAY)

        assert bool(found) is expected
        if expected:
            assert found[0].severity == Severity.HIGH
            assert found[0].facts == {"workedMinutes": 721}

    def test_without_lunch_counts_the_whole_span(self) -> None:
        day = make_day(ANA, MONDAY, ("06:00", "18:01"))

        assert len(codes(detect_findings([day], []), InconsistencyCode.LONG_DAY)) == 1

    def test_incomplete_day_is_ignored(self) -> None:
        day = make_day(ANA, MONDAY, ("05:00", "12:00", "13:00"))

        assert codes(detect_findings([day], []), InconsistencyCode.LONG_DAY) == []


class TestQuickSuccession:
    def test_under_two_minutes_is_flagged(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00:00", "08:01:59"))

        [found] = codes(detect_findings([day], []), InconsistencyCode.QUICK_SUCCESSION)

        assert found.severity == Severity.LOW
        assert found.facts == {"first": "08:00", "second": "08:01", "seconds": 119}

    def test_exactly_two_minutes_is_not_flagged(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00:00", "08:02:00"))

        assert codes(detect_findings([day], []), InconsistencyCode.QUICK_SUCCESSION) == []

    def test_only_punches_of_the_same_day(self) -> None:
        late = make_day(ANA, MONDAY, ("08:00", "23:59:30"))
        early = make_day(ANA, MONDAY + timedelta(days=1), ("00:00:30", "17:00"))

        assert codes(detect_findings([late, early], []), InconsistencyCode.QUICK_SUCCESSION) == []


class TestPunchDuringAbsence:
    @pytest.mark.parametrize("kind", ["Vacation", "MedicalCertificate", "JustifiedAbsence"])
    def test_justified_absences_are_flagged(self, kind: str) -> None:
        day = make_day(ANA, MONDAY, ("08:00",), absence=kind, lunch=None)

        [found] = codes(detect_findings([day], []), InconsistencyCode.PUNCH_DURING_ABSENCE)

        assert found.severity == Severity.HIGH
        assert found.facts == {"absenceKind": kind}

    def test_compensation_is_not_flagged(self) -> None:
        day = make_day(ANA, MONDAY, ("08:00",), absence="Compensation", lunch=None)

        assert codes(detect_findings([day], []), InconsistencyCode.PUNCH_DURING_ABSENCE) == []

    def test_holiday_is_not_flagged(self) -> None:
        day = make_day(
            ANA, MONDAY, ("08:00",), is_work_day=False, is_holiday=True, absence="Vacation"
        )

        assert codes(detect_findings([day], []), InconsistencyCode.PUNCH_DURING_ABSENCE) == []

    def test_weekend_inside_vacation_is_flagged(self) -> None:
        day = make_day(ANA, date(2026, 12, 12), ("08:00",), is_work_day=False, absence="Vacation")

        assert len(codes(detect_findings([day], []), InconsistencyCode.PUNCH_DURING_ABSENCE)) == 1

    def test_absence_without_punch_is_not_flagged(self) -> None:
        day = make_day(ANA, MONDAY, (), types=(), absence="Vacation", lunch=None)

        assert detect_findings([day], []) == []


class TestUnusualHour:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [("22:00", True), ("04:59", True), ("21:59", False), ("05:00", False)],
    )
    def test_limits(self, value: str, expected: bool) -> None:
        day = make_day(ANA, MONDAY, (value,))

        found = codes(detect_findings([day], []), InconsistencyCode.UNUSUAL_HOUR)

        assert bool(found) is expected
        if expected:
            assert found[0].severity == Severity.MEDIUM
            assert found[0].facts == {"times": value}


def test_one_day_can_have_several_codes_but_one_per_code() -> None:
    day = make_day(ANA, MONDAY, ("22:00:00", "22:01:00", "22:02:30", "22:03:00"), lunch=60)

    found = detect_findings([day], [])

    assert sorted(finding.code for finding in found) == sorted(
        [
            InconsistencyCode.LUNCH_OUT_OF_RANGE,
            InconsistencyCode.QUICK_SUCCESSION,
            InconsistencyCode.UNUSUAL_HOUR,
        ]
    )
    assert len({finding.code for finding in found}) == len(found)
    assert codes(found, InconsistencyCode.UNUSUAL_HOUR)[0].facts == {
        "times": "22:00, 22:01, 22:02, 22:03"
    }


def test_duplicated_days_are_analyzed_once() -> None:
    day = make_day(ANA, MONDAY, ("23:00",))

    assert len(detect_findings([day, day], [])) == 1
