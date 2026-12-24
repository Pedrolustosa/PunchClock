export type AuditDetails = Record<string, unknown>;

export interface AuditLog {
  id: string;
  occurredAt: string;
  actorId: string | null;
  actorName: string;
  actorEmail: string | null;
  action: string;
  entityType: string;
  entityId: string | null;
  subjectUserId: string | null;
  subjectName: string | null;
  details: AuditDetails;
}

export interface PagedAuditLogs {
  items: AuditLog[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface AuditActionInfo {
  action: string;
  entityType: string;
}

export interface AuditActionsResponse {
  items: AuditActionInfo[];
}

export interface AuditLogListParams {
  dateFrom: string | null;
  dateTo: string | null;
  entityType: string | null;
  action: string | null;
  search: string;
  page: number;
  pageSize: number;
}
