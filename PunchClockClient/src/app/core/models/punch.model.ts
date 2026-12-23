export type PunchType = 'Entry' | 'LunchStart' | 'LunchEnd' | 'Exit';

export const PUNCH_TYPES: readonly PunchType[] = ['Entry', 'LunchStart', 'LunchEnd', 'Exit'];

export interface Punch {
  id: string;
  type: PunchType;
  punchedAt: string;
  workDate: string;
}

export interface TodayPunches {
  workDate: string;
  punches: Punch[];
  allowedTypes: PunchType[];
}

export interface RegisterPunchRequest {
  type: PunchType;
}
