from enum import StrEnum


class AnonymizationReason(StrEnum):
    RETENTION_ELAPSED = "RetentionElapsed"
    DATA_SUBJECT_REQUEST = "DataSubjectRequest"
    OTHER = "Other"
