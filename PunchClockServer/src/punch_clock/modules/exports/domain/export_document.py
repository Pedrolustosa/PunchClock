from dataclasses import dataclass, field
from datetime import date

from punch_clock.modules.exports.domain.column_kind import ColumnKind

type CellValue = str | int | date | None


@dataclass(frozen=True, slots=True)
class ExportColumn:
    key: str
    label: str
    kind: ColumnKind
    signed: bool = False


@dataclass(frozen=True, slots=True)
class ExportSummaryItem:
    label: str
    kind: ColumnKind
    value: CellValue
    signed: bool = False


@dataclass(frozen=True, slots=True)
class ExportTable:
    sheet_name: str
    columns: list[ExportColumn]
    rows: list[list[CellValue]]
    totals: list[CellValue] | None = None
    summary: list[ExportSummaryItem] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ExportDocument:
    title: str
    metadata: list[tuple[str, str]]
    tables: list[ExportTable]
    notes: list[str] = field(default_factory=list)
    signature_lines: bool = False

    @property
    def row_count(self) -> int:
        return sum(len(table.rows) for table in self.tables)
