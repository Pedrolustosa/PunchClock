from collections import Counter
from collections.abc import Sequence

from punch_clock.modules.inconsistencies.application.dtos.finding_dto import FindingDto
from punch_clock.modules.inconsistencies.application.dtos.findings_summary_dto import (
    FindingsSummaryDto,
)
from punch_clock.modules.inconsistencies.application.services.finding_service import FindingView
from punch_clock.modules.inconsistencies.domain.inconsistency_code import InconsistencyCode
from punch_clock.modules.inconsistencies.domain.severity import SEVERITY_ORDER


def to_finding_dto(view: FindingView) -> FindingDto:
    dismissal = view.dismissal
    return FindingDto(
        user_id=view.finding.user_id,
        employee_name=view.employee.full_name,
        department=view.employee.department,
        work_date=view.finding.work_date,
        code=view.finding.code,
        severity=view.finding.severity,
        facts=dict(view.finding.facts),
        dismissed=dismissal is not None,
        dismissed_at=dismissal.dismissed_at if dismissal else None,
        dismissed_by_name=dismissal.dismissed_by_name if dismissal else None,
        note=dismissal.note if dismissal else None,
    )


def to_summary_dto(views: Sequence[FindingView]) -> FindingsSummaryDto:
    severities = Counter(view.finding.severity for view in views)
    codes = Counter(view.finding.code for view in views)
    return FindingsSummaryDto(
        total=len(views),
        by_severity={severity.value: severities[severity] for severity in SEVERITY_ORDER},
        by_code={code.value: codes[code] for code in InconsistencyCode},
    )


def finding_entity_id(user_id: object, work_date: object, code: object) -> str:
    return f"{user_id}:{work_date}:{code}"
