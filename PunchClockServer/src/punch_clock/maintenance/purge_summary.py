from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PurgeSummary:
    notifications: int
    refresh_tokens: int
    audit_logs: int
