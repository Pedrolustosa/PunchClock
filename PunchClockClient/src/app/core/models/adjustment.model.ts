import { PunchType } from './punch.model';

export type AdjustmentKind = 'Add' | 'Change' | 'Remove';

export const ADJUSTMENT_KINDS: readonly AdjustmentKind[] = ['Add', 'Change', 'Remove'];

export type AdjustmentStatus = 'Pending' | 'Approved' | 'Rejected' | 'Cancelled';

export const ADJUSTMENT_STATUSES: readonly AdjustmentStatus[] = [
  'Pending',
  'Approved',
  'Rejected',
  'Cancelled',
];

export interface Adjustment {
  id: string;
  workDate: string;
  kind: AdjustmentKind;
  punchType: PunchType | null;
  punchId: string | null;
  currentPunchedAt: string | null;
  requestedAt: string | null;
  reason: string;
  status: AdjustmentStatus;
  createdAt: string;
  updatedAt: string;
  decidedAt: string | null;
  decidedByName: string | null;
  decisionNote: string | null;
}

export interface AdjustmentEmployee {
  id: string;
  fullName: string;
  email: string;
}

export interface AdminAdjustment extends Adjustment {
  employee: AdjustmentEmployee;
}

export interface DayPunch {
  type: PunchType;
  punchedAt: string;
}

export interface AdjustmentDetail extends AdminAdjustment {
  dayBefore: DayPunch[] | null;
  dayAfter: DayPunch[] | null;
  isApplicable: boolean;
  invalidReason: string | null;
}

export interface PagedAdminAdjustments {
  items: AdminAdjustment[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export type ReviewStatusFilter = AdjustmentStatus | 'all';

export interface AdminAdjustmentListParams {
  status: ReviewStatusFilter;
  search: string;
  page: number;
  pageSize: number;
}

export interface PendingCount {
  count: number;
}

export interface PagedAdjustments {
  items: Adjustment[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface AdjustmentListParams {
  status: AdjustmentStatus | null;
  page: number;
  pageSize: number;
}

export interface CreateAdjustmentPayload {
  kind: AdjustmentKind;
  workDate: string;
  punchType?: PunchType;
  punchId?: string;
  requestedTime?: string;
  reason: string;
}

export const PUNCH_TYPE_LABEL_KEYS: Record<PunchType, string> = {
  Entry: 'timesheet.columns.entry',
  LunchStart: 'timesheet.columns.lunchStart',
  LunchEnd: 'timesheet.columns.lunchEnd',
  Exit: 'timesheet.columns.exit',
};
