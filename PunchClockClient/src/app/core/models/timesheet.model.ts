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
}

export interface TimesheetTotals {
  workedSeconds: number;
  daysWithRecords: number;
  incompleteDays: number;
}

export interface Timesheet {
  userId: string;
  fullName: string;
  month: string;
  timeZone: string;
  days: TimesheetDay[];
  totals: TimesheetTotals;
}
