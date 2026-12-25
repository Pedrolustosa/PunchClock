export type TodayStatus =
  | 'Working'
  | 'OnLunch'
  | 'Finished'
  | 'Late'
  | 'NoShow'
  | 'NotStarted'
  | 'Absent'
  | 'Holiday'
  | 'DayOff';

export interface TodayEmployee {
  userId: string;
  fullName: string;
  email: string;
  department: string | null;
  status: TodayStatus;
  absenceKind: string | null;
  firstEntryAt: string | null;
  lastPunchAt: string | null;
  workedSeconds: number;
  expectedStart: string | null;
}

export interface TodayCounts {
  working: number;
  onLunch: number;
  finished: number;
  late: number;
  noShow: number;
  notStarted: number;
  absent: number;
  holiday: number;
  dayOff: number;
  total: number;
  expectedToday: number;
}

export interface TeamToday {
  date: string;
  serverTime: string;
  counts: TodayCounts;
  items: TodayEmployee[];
}

export interface OccurrenceCounts {
  unjustifiedAbsence: number;
  late: number;
  earlyLeave: number;
  incompleteDay: number;
}

export interface MonthToDate {
  expectedSeconds: number;
  workedSeconds: number;
  balanceSeconds: number;
  occurrences: OccurrenceCounts;
}

export interface TrendDay {
  date: string;
  weekday: string;
  present: number;
  absent: number;
  excused: number;
}

export interface TeamSummary {
  month: string;
  monthToDate: MonthToDate;
  pendingAdjustments: number;
  incompleteDaysLast7: number;
  trend: TrendDay[];
}

export interface TeamTodayLoaded {
  date: string;
  updatedAt: Date;
  total: number;
}
