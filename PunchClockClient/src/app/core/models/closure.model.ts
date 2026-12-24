import { Weekday } from './schedule.model';

export interface Closure {
  month: string;
  closedAt: string;
  closedBy: string;
  closedByName: string;
  employeeCount: number;
}

export interface SnapshotUser {
  id: string;
  fullName: string;
  email: string;
}

export interface EmployeeSnapshot {
  user: SnapshotUser;
  expectedSeconds: number;
  workedSeconds: number;
  balanceSeconds: number;
  overtimeSeconds: number;
  deficitSeconds: number;
  lateSeconds: number;
  earlyLeaveSeconds: number;
  countedDays: number;
  daysWithRecords: number;
  incompleteDays: number;
  absenceDays: number;
  unjustifiedAbsenceDays: number;
  holidayDays: number;
  startTime: string;
  endTime: string;
  lunchMinutes: number;
  toleranceMinutes: number;
  workDays: Weekday[];
}

export type BlockerCode = 'PendingAdjustments' | 'MonthNotEnded' | 'AlreadyClosed';
export type WarningCode = 'IncompleteDays';

export interface Blocker {
  code: BlockerCode;
  count: number;
}

export interface Warning {
  code: WarningCode;
  count: number;
}

export interface ClosureTotals {
  expectedSeconds: number;
  workedSeconds: number;
  balanceSeconds: number;
}

export interface ClosurePreview {
  month: string;
  canClose: boolean;
  blockers: Blocker[];
  warnings: Warning[];
  employees: EmployeeSnapshot[];
  totals: ClosureTotals;
}

export interface ClosureDetail {
  closure: Closure;
  employees: EmployeeSnapshot[];
}

export interface ClosuresResponse {
  items: Closure[];
}
