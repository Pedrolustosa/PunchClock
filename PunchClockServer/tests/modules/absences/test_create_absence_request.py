from uuid import uuid4

import pytest
from pydantic import ValidationError

from punch_clock.modules.absences.application.requests.create_absence_request import (
    CreateAbsenceRequest,
)
from punch_clock.modules.absences.application.requests.list_absences_params import (
    ListAbsencesParams,
)
from punch_clock.modules.absences.domain.absence_kind import AbsenceKind


def payload(**changes: object) -> dict[str, object]:
    return {
        "userId": str(uuid4()),
        "kind": "MedicalCertificate",
        "startDate": "2026-12-07",
        "endDate": "2026-12-09",
        "note": "  Atestado de 3 dias  ",
        **changes,
    }


def test_parses_and_trims_note() -> None:
    request = CreateAbsenceRequest.model_validate(payload())

    assert request.kind == AbsenceKind.MEDICAL_CERTIFICATE
    assert request.note == "Atestado de 3 dias"


@pytest.mark.parametrize("note", ["", "   ", None])
def test_empty_note_becomes_none(note: str | None) -> None:
    assert CreateAbsenceRequest.model_validate(payload(note=note)).note is None


def test_note_with_201_characters_is_rejected() -> None:
    with pytest.raises(ValidationError):
        CreateAbsenceRequest.model_validate(payload(note="x" * 201))


def test_note_with_200_characters_is_accepted() -> None:
    assert CreateAbsenceRequest.model_validate(payload(note="x" * 200)).note == "x" * 200


def test_unknown_kind_is_rejected() -> None:
    with pytest.raises(ValidationError):
        CreateAbsenceRequest.model_validate(payload(kind="Holiday"))


@pytest.mark.parametrize(
    ("start", "end"),
    [("2026-12-09", "2026-12-08"), ("2026-01-01", "2026-03-02")],
)
def test_invalid_period_is_rejected(start: str, end: str) -> None:
    with pytest.raises(ValidationError):
        CreateAbsenceRequest.model_validate(payload(startDate=start, endDate=end))


def test_sixty_day_period_is_accepted() -> None:
    request = CreateAbsenceRequest.model_validate(
        payload(startDate="2026-01-01", endDate="2026-03-01")
    )

    assert (request.end_date - request.start_date).days + 1 == 60


def test_list_params_reject_inverted_range() -> None:
    with pytest.raises(ValidationError):
        ListAbsencesParams.model_validate({"dateFrom": "2026-12-10", "dateTo": "2026-12-01"})


def test_list_params_normalize_search_and_aliases() -> None:
    params = ListAbsencesParams.model_validate({"search": "  ", "pageSize": 20, "kind": "Vacation"})

    assert params.search is None
    assert params.page_size == 20
    assert params.kind == AbsenceKind.VACATION
