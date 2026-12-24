import { Weekday } from './schedule.model';

export type HolidayKind = 'National' | 'Regional' | 'Company';

export const HOLIDAY_KINDS: readonly HolidayKind[] = ['National', 'Regional', 'Company'];

export const HOLIDAY_KIND_CLASSES: Record<HolidayKind, string> = {
  National: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  Regional: 'bg-sky-50 text-sky-700 ring-sky-300',
  Company: 'bg-violet-50 text-violet-700 ring-violet-300',
};

export const MIN_HOLIDAY_YEAR = 2000;

export const MAX_HOLIDAY_YEAR = 2100;

export const MIN_HOLIDAY_NAME_LENGTH = 3;

export const MAX_HOLIDAY_NAME_LENGTH = 80;

export interface Holiday {
  id: string;
  date: string;
  weekday: Weekday;
  name: string;
  kind: HolidayKind;
}

export interface HolidaysResponse {
  year: number;
  items: Holiday[];
}

export interface ImportResult {
  created: number;
  skipped: number;
  items: Holiday[];
}

export interface CreateHolidayPayload {
  date: string;
  name: string;
  kind: HolidayKind;
}

export interface DayHoliday {
  id: string;
  name: string;
  kind: HolidayKind;
}
