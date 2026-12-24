import { EmployeeStatusFilter } from './employee.model';

export type OccurrenceType = 'UnjustifiedAbsence' | 'Late' | 'EarlyLeave' | 'IncompleteDay';

export const OCCURRENCE_TYPES: readonly OccurrenceType[] = [
  'UnjustifiedAbsence',
  'Late',
  'EarlyLeave',
  'IncompleteDay',
];

export const OCCURRENCE_TYPE_CLASSES: Record<OccurrenceType, string> = {
  UnjustifiedAbsence: 'bg-red-50 text-red-700 ring-red-600/20',
  Late: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  EarlyLeave: 'bg-orange-50 text-orange-800 ring-orange-600/20',
  IncompleteDay: 'bg-slate-100 text-slate-700 ring-slate-500/20',
};

export type SortDirection = 'asc' | 'desc';

export type MonthlySummarySort =
  | 'name'
  | 'expected'
  | 'worked'
  | 'balance'
  | 'overtime'
  | 'deficit'
  | 'late'
  | 'absences'
  | 'incomplete';

export const MONTHLY_SUMMARY_SORTS: readonly MonthlySummarySort[] = [
  'name',
  'expected',
  'worked',
  'balance',
  'overtime',
  'deficit',
  'late',
  'absences',
  'incomplete',
];

export type BalanceSort = 'name' | 'balance';

export const BALANCE_SORTS: readonly BalanceSort[] = ['name', 'balance'];

export interface ReportFilterValue {
  status: EmployeeStatusFilter;
  department: string | null;
  search: string;
}

export interface ReportEmployee {
  id: string;
  fullName: string;
  email: string;
  registrationNumber: string | null;
  department: string | null;
  jobTitle: string | null;
  isActive: boolean;
}

export interface MonthlySummaryRow {
  employee: ReportEmployee;
  expectedSeconds: number;
  workedSeconds: number;
  balanceSeconds: number;
  overtimeSeconds: number;
  deficitSeconds: number;
  lateSeconds: number;
  earlyLeaveSeconds: number;
  unjustifiedAbsenceDays: number;
  incompleteDays: number;
  daysWithRecords: number;
}

export interface MonthlySummaryTotals extends Omit<MonthlySummaryRow, 'employee'> {
  employeeCount: number;
}

export interface MonthlySummaryReport {
  month: string;
  isClosed: boolean;
  items: MonthlySummaryRow[];
  totals: MonthlySummaryTotals;
}

export interface Occurrence {
  date: string;
  weekday: string;
  employee: ReportEmployee;
  type: OccurrenceType;
  valueSeconds: number | null;
}

export interface OccurrencesReport {
  dateFrom: string;
  dateTo: string;
  items: Occurrence[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  summary: Record<OccurrenceType, number>;
}

export interface BalanceRow {
  employee: ReportEmployee;
  balanceSeconds: number;
  calculatedSeconds: number;
  adjustmentsSeconds: number;
  since: string | null;
}

export interface BalanceTotals {
  employeeCount: number;
  positiveSeconds: number;
  negativeSeconds: number;
  netSeconds: number;
}

export interface BalancesReport {
  items: BalanceRow[];
  totals: BalanceTotals;
}

export interface ReportFilters {
  departments: string[];
}

export interface MonthlySummaryParams extends ReportFilterValue {
  month: string;
  sortBy: MonthlySummarySort;
  direction: SortDirection;
}

export interface OccurrencesParams extends ReportFilterValue {
  dateFrom: string;
  dateTo: string;
  types: OccurrenceType[];
  page: number;
  pageSize: number;
}

export interface BalancesParams extends ReportFilterValue {
  sortBy: BalanceSort;
  direction: SortDirection;
}
