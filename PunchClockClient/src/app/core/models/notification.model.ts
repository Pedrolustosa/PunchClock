export type NotificationKind =
  | 'AdjustmentRequested'
  | 'AdjustmentApproved'
  | 'AdjustmentRejected'
  | 'AbsenceRegistered'
  | 'AbsenceRemoved'
  | 'HourBankEntryRegistered'
  | 'ScheduleChanged'
  | 'MonthClosed'
  | 'IncompleteDay';

export type NotificationParams = Record<string, string | number | null>;

export interface Notification {
  id: string;
  kind: NotificationKind;
  params: NotificationParams;
  link: string;
  createdAt: string;
  readAt: string | null;
  isRead: boolean;
}

export interface PagedNotifications {
  items: Notification[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  unreadCount: number;
}

export interface NotificationListParams {
  unreadOnly: boolean;
  page: number;
  pageSize: number;
}

export interface UnreadCount {
  count: number;
}

export interface ReadAllResult {
  updated: number;
}
