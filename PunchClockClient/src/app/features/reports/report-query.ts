import { ParamMap } from '@angular/router';
import { EMPLOYEE_STATUS_FILTERS, EmployeeStatusFilter } from '../../core/models/employee.model';
import { ReportFilterValue, SortDirection } from '../../core/models/report.model';

export const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
export const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

export const EMPTY_FILTERS: ReportFilterValue = { status: 'all', department: null, search: '' };

export function parseFilters(query: ParamMap): ReportFilterValue {
  const status = query.get('status') as EmployeeStatusFilter;
  return {
    status: EMPLOYEE_STATUS_FILTERS.includes(status) ? status : 'all',
    department: query.get('department')?.trim() || null,
    search: (query.get('search') ?? '').trim(),
  };
}

export function filterQueryParams(filters: ReportFilterValue): Record<string, string | null> {
  return {
    status: filters.status === 'all' ? null : filters.status,
    department: filters.department,
    search: filters.search || null,
  };
}

export function exportFilterParams(filters: ReportFilterValue): Record<string, string | null> {
  return {
    status: filters.status,
    department: filters.department,
    search: filters.search.trim() || null,
  };
}

export function parseChoice<T extends string>(value: string | null, options: readonly T[], fallback: T): T {
  return options.includes(value as T) ? (value as T) : fallback;
}

export function parseDirection(value: string | null): SortDirection {
  return value === 'desc' ? 'desc' : 'asc';
}

export function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

export function localToday(): string {
  return new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(
    new Date(),
  );
}

export function localMonth(): string {
  return localToday().slice(0, 7);
}

export function shiftDays(date: string, days: number): string {
  const [year, month, day] = date.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
}

export function shiftMonth(month: string, delta: number): string {
  const [year, monthNumber] = month.split('-').map(Number);
  const shifted = new Date(Date.UTC(year, monthNumber - 1 + delta, 1));
  return `${shifted.getUTCFullYear()}-${String(shifted.getUTCMonth() + 1).padStart(2, '0')}`;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86400000) + 1;
}

export function balanceClass(seconds: number): string {
  if (Math.abs(seconds) < 60) {
    return 'text-slate-900';
  }
  return seconds > 0 ? 'text-emerald-700' : 'text-red-700';
}
