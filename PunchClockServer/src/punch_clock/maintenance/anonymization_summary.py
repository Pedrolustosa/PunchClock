from collections import Counter
from dataclasses import dataclass, field
from uuid import UUID


@dataclass(slots=True)
class AnonymizationSummary:
    anonymized: list[UUID] = field(default_factory=list)
    skipped: Counter[str] = field(default_factory=Counter)

    def describe(self) -> str:
        reasons = ", ".join(f"{code}={count}" for code, count in sorted(self.skipped.items()))
        return (
            f"anonimizados: {len(self.anonymized)}, ignorados: {self.skipped.total()}, "
            f"motivos: {reasons or 'nenhum'}"
        )
