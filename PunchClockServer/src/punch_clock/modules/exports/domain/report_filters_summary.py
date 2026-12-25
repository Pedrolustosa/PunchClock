from collections.abc import Sequence
from dataclasses import dataclass, field

from punch_clock.modules.exports.domain.export_format import ExportLang
from punch_clock.modules.exports.domain.labels import label

ACTIVE_STATUSES = {"active", "inactive"}


@dataclass(frozen=True, slots=True)
class ReportFilterSummary:
    status: str = "all"
    department: str | None = None
    search: str | None = None
    types: Sequence[str] = field(default_factory=tuple)
    all_types: Sequence[str] = field(default_factory=tuple)

    def describe(self, lang: ExportLang) -> str:
        parts: list[str] = []
        if self.department:
            parts.append(f"{label(lang, 'meta.department')}: {self.department}")
        if self.status in ACTIVE_STATUSES:
            parts.append(
                f"{label(lang, 'meta.status')}: {label(lang, f'employeeStatus.{self.status}')}"
            )
        if self.search:
            parts.append(f"{label(lang, 'meta.search')}: {self.search}")
        if self.types and set(self.types) != set(self.all_types):
            names = ", ".join(
                label(lang, f"occurrence.{kind}") for kind in self.all_types if kind in self.types
            )
            parts.append(f"{label(lang, 'meta.types')}: {names}")
        return " | ".join(parts) if parts else label(lang, "meta.none")
