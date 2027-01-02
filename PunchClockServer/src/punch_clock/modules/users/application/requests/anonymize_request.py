from punch_clock.modules.users.domain.anonymization_reason import AnonymizationReason
from punch_clock.shared.schemas import CamelModel


class AnonymizeRequest(CamelModel):
    reason_code: AnonymizationReason
    override_retention: bool = False
