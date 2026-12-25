import pytest

from punch_clock.modules.exports.domain.exceptions import MissingLabelError
from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.labels import LABELS, label, missing_labels, placeholders

REQUIRED_KEYS = [
    "title.timesheet",
    "meta.monthClosed",
    "col.lunchStart",
    "status.holiday",
    "absence.Compensation",
    "occurrence.IncompleteDay",
    "weekday.Saturday",
    "weekdayLong.Sunday",
    "totals.employees",
    "note.adjusted",
    "signature.manager",
    "page",
    "sheet.balances",
]


def test_every_key_exists_in_both_languages() -> None:
    assert set(LABELS[ExportLang.PT]) == set(LABELS[ExportLang.EN])
    assert missing_labels() == []


def test_placeholders_match_in_both_languages() -> None:
    for key, text in LABELS[ExportLang.PT].items():
        assert placeholders(text) == placeholders(LABELS[ExportLang.EN][key]), key


@pytest.mark.parametrize("key", REQUIRED_KEYS)
def test_required_keys_exist(key: str) -> None:
    for lang in ExportLang:
        assert label(lang, key)


def test_fills_placeholders() -> None:
    assert label(ExportLang.PT, "page", page=1, total=3) == "Página 1 de 3"
    assert label(ExportLang.EN, "page", page=1, total=3) == "Page 1 of 3"
    assert label(ExportLang.PT, "totals.employees", count=4) == "4 funcionário(s)"
    assert label(ExportLang.EN, "meta.monthClosed", date="2026-12-01") == "Closed on 2026-12-01"


def test_missing_key_fails_clearly() -> None:
    with pytest.raises(MissingLabelError, match="title.unknown"):
        label(ExportLang.EN, "title.unknown")
