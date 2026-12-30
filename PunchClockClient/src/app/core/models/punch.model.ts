import { DevicePosition, LocationStatus } from './geolocation.model';

export type PunchType = 'Entry' | 'LunchStart' | 'LunchEnd' | 'Exit';

export const PUNCH_TYPES: readonly PunchType[] = ['Entry', 'LunchStart', 'LunchEnd', 'Exit'];

export type PunchOrigin = 'Clock' | 'Adjustment';

export type DayStatus = 'NotStarted' | 'Working' | 'OnLunch' | 'Finished';

export interface Punch {
  id: string;
  type: PunchType;
  punchedAt: string;
  workDate: string;
  origin: PunchOrigin;
  locationStatus: LocationStatus;
  locationSiteName: string | null;
}

export interface DaySummary {
  status: DayStatus;
  workedSeconds: number;
  lunchSeconds: number;
  firstEntryAt: string | null;
  lastPunchAt: string | null;
}

export interface TodayPunches {
  workDate: string;
  serverTime: string;
  punches: Punch[];
  allowedTypes: PunchType[];
  summary: DaySummary;
}

export interface RegisterPunchRequest {
  type: PunchType;
  location?: DevicePosition;
}
