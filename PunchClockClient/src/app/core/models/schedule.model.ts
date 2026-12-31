import { User } from './user.model';

export type Weekday =
  | 'Monday'
  | 'Tuesday'
  | 'Wednesday'
  | 'Thursday'
  | 'Friday'
  | 'Saturday'
  | 'Sunday';

export const WEEKDAYS: readonly Weekday[] = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

export interface ScheduleVersion {
  userId: string;
  effectiveFrom: string;
  startTime: string;
  endTime: string;
  lunchMinutes: number;
  toleranceMinutes: number;
  workDays: Weekday[];
  dailyMinutes: number;
  updatedAt: string | null;
}

export interface Schedule {
  userId: string;
  startTime: string;
  endTime: string;
  lunchMinutes: number;
  toleranceMinutes: number;
  workDays: Weekday[];
  dailyMinutes: number;
  isDefault: boolean;
  updatedAt: string | null;
  effectiveFrom: string | null;
  upcoming: ScheduleVersion | null;
}

export interface UpsertScheduleResponse extends Schedule {
  affectedPastMonths: string[];
}

export interface ScheduleHistoryResponse {
  items: ScheduleVersion[];
}

export interface EmployeeSchedule {
  user: User;
  schedule: Schedule;
}

export interface EmployeeSchedulesResponse {
  items: EmployeeSchedule[];
}

export interface UpsertScheduleRequest {
  startTime: string;
  endTime: string;
  lunchMinutes: number;
  toleranceMinutes: number;
  workDays: Weekday[];
  effectiveFrom?: string;
}
