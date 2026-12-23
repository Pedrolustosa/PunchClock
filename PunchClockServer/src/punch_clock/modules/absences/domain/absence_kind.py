from enum import StrEnum


class AbsenceKind(StrEnum):
    VACATION = "Vacation"
    MEDICAL_CERTIFICATE = "MedicalCertificate"
    JUSTIFIED_ABSENCE = "JustifiedAbsence"
    COMPENSATION = "Compensation"
