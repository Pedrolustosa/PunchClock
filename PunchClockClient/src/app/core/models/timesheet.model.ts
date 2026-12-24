import { DayAbsence } from './absence.model';
import { DayHoliday } from './holiday.model';
import { Punch } from './punch.model';
import { Weekday } from './schedule.model';

export interface TimesheetDay {
  date: string;
  weekday: Weekday;
  isWorkDay: boolean;
  isToday: boolean;
  isFuture: boolean;
  punches: Punch[];
  workedSeconds: number;
  lunchSeconds: number;
  isIncomplete: boolean;
  expectedSeconds: number;
  balanceSeconds: number;
  lateSeconds: number;
  earlyLeaveSeconds: number;
  countsForBalance: boolean;
  absence: DayAbsence | null;
  isUnjustifiedAbsence: boolean;
  holiday: DayHoliday | null;
}

export interface TimesheetTotals {
  workedSeconds: number;
  daysWithRecords: number;
  incompleteDays: number;
  expectedSeconds: number;
  balanceSeconds: number;
  overtimeSeconds: number;
  deficitSeconds: number;
  lateSeconds: number;
  earlyLeaveSeconds: number;
  countedDays: number;
  absenceDays: number;
  unjustifiedAbsenceDays: number;
  holidayDays: number;
}

export interface TimesheetClosure {
  closedAt: string;
  closedByName: string;
}

export interface Timesheet {
  userId: string;
  fullName: string;
  month: string;
  timeZone: string;
  days: TimesheetDay[];
  totals: TimesheetTotals;
  closure: TimesheetClosure | null;
}
