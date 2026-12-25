from punch_clock.modules.inconsistencies.application.ports.finding_explainer import (
    ExplainPayload,
)
from punch_clock.modules.inconsistencies.application.services.explain_prompt import (
    MAX_EXPLANATION_LENGTH,
    build_explain_messages,
    clip_explanation,
)
from punch_clock.modules.inconsistencies.domain.detector import detect_findings
from tests.modules.inconsistencies.helpers import YESTERDAY, make_day, make_world


def all_payloads(world):
    days = [
        make_day(world.ana.id, YESTERDAY, ("22:00", "22:01", "22:10", "23:59")),
        make_day(world.ana.id, YESTERDAY.replace(day=23), ("06:00", "12:00", "13:00", "19:30")),
        make_day(world.ana.id, YESTERDAY.replace(day=22), ("08:00",), absence="Vacation"),
    ]
    return [ExplainPayload.of(finding) for finding in detect_findings(days, [])]


def test_prompt_has_no_personal_or_absolute_data() -> None:
    world = make_world()
    payloads = all_payloads(world)
    assert len(payloads) >= 4

    for payload in payloads:
        messages = build_explain_messages(payload)
        content = messages.system + messages.user
        for forbidden in (
            world.ana.full_name,
            "Ana",
            world.ana.email,
            "Vendas",
            str(world.ana.id),
            world.ana.id.hex,
            "2026",
            YESTERDAY.isoformat(),
        ):
            assert forbidden not in content


def test_prompt_carries_only_code_severity_and_facts() -> None:
    payload = all_payloads(make_world())[0]

    user = build_explain_messages(payload).user

    assert payload.code.value in user
    assert payload.severity.value in user
    for value in payload.facts.values():
        assert str(value) in user


def test_system_prompt_sets_the_limits() -> None:
    system = build_explain_messages(all_payloads(make_world())[0]).system

    assert "600" in system
    assert "fraude" in system
    assert "invente" in system


def test_payload_of_finding_copies_only_public_fields() -> None:
    payload = all_payloads(make_world())[0]

    assert set(payload.__dataclass_fields__) == {"code", "severity", "facts"}


def test_clip_explanation() -> None:
    assert clip_explanation("  oi  ") == "oi"
    assert len(clip_explanation("a" * 1000)) == MAX_EXPLANATION_LENGTH
