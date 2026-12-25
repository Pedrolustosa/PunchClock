from dataclasses import dataclass, field
from typing import Protocol

from punch_clock.modules.inconsistencies.domain.finding import Finding, FindingFacts
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import Severity


@dataclass(frozen=True, slots=True)
class ExplainPayload:
    code: InconsistencyCode
    severity: Severity
    facts: FindingFacts = field(default_factory=dict)

    @classmethod
    def of(cls, finding: Finding) -> "ExplainPayload":
        return cls(code=finding.code, severity=finding.severity, facts=dict(finding.facts))


class FindingExplainer(Protocol):
    async def explain(self, prompt_payload: ExplainPayload) -> str: ...
