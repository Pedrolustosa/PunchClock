import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AuditActionInfo,
  AuditActionsResponse,
  AuditLogListParams,
  PagedAuditLogs,
} from '../../core/models/audit.model';

function toQuery(params: AuditLogListParams): HttpParams {
  let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
  if (params.dateFrom) {
    query = query.set('dateFrom', params.dateFrom);
  }
  if (params.dateTo) {
    query = query.set('dateTo', params.dateTo);
  }
  if (params.entityType) {
    query = query.set('entityType', params.entityType);
  }
  if (params.action) {
    query = query.set('action', params.action);
  }
  if (params.search.trim()) {
    query = query.set('search', params.search.trim());
  }
  return query;
}

@Injectable({ providedIn: 'root' })
export class AuditService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/audit-logs`;

  list(params: AuditLogListParams): Observable<PagedAuditLogs> {
    return this.http.get<PagedAuditLogs>(this.url, { params: toQuery(params) });
  }

  actions(): Observable<AuditActionInfo[]> {
    return this.http
      .get<AuditActionsResponse>(`${this.url}/actions`)
      .pipe(map((response) => response.items));
  }
}
