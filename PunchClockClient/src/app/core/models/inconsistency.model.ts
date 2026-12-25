export type Severity = 'High' | 'Medium' | 'Low';

export type InconsistencyCode =
  | 'IdenticalTimes'
  | 'EntryTimeOutlier'
  | 'LunchOutOfRange'
  | 'LongDay'
  | 'QuickSuccession'
  | 'PunchDuringAbsence'
  | 'UnusualHour';

export const SEVERITIES: readonly Severity[] = ['High', 'Medium', 'Low'];

export const INCONSISTENCY_CODES: readonly InconsistencyCode[] = [
  'IdenticalTimes',
  'EntryTimeOutlier',
  'LunchOutOfRange',
  'LongDay',
  'QuickSuccession',
  'PunchDuringAbsence',
  'UnusualHour',
];

export type FindingFacts = Record<string, string | number>;

export interface Finding {
  userId: string;
  employeeName: string;
  department: string | null;
  workDate: string;
  code: InconsistencyCode;
  severity: Severity;
  facts: FindingFacts;
  dismissed: boolean;
  dismissedAt: string | null;
  dismissedByName: string | null;
  note: string | null;
}

export interface FindingsSummary {
  total: number;
  bySeverity: Record<Severity, number>;
  byCode: Record<InconsistencyCode, number>;
}

export interface PagedFindings {
  dateFrom: string;
  dateTo: string;
  items: Finding[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  summary: FindingsSummary;
  explainerEnabled: boolean;
}

export interface FindingListParams {
  from: string | null;
  to: string | null;
  userId: string | null;
  department: string | null;
  severity: Severity | null;
  code: InconsistencyCode | null;
  includeDismissed: boolean;
  page: number;
  pageSize: number;
}

export interface FindingKey {
  userId: string;
  workDate: string;
  code: InconsistencyCode;
}

export interface Explanation {
  text: string;
}
