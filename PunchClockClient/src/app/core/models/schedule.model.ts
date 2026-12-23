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
}
