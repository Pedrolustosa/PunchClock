import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  Explanation,
  FindingKey,
  FindingListParams,
  PagedFindings,
} from '../models/inconsistency.model';

function toQuery(params: FindingListParams): HttpParams {
  let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
  if (params.from) {
    query = query.set('from', params.from);
  }
  if (params.to) {
    query = query.set('to', params.to);
  }
  if (params.userId) {
    query = query.set('userId', params.userId);
  }
  if (params.department) {
    query = query.set('department', params.department);
  }
  if (params.severity) {
    query = query.set('severity', params.severity);
  }
  if (params.code) {
    query = query.set('code', params.code);
  }
  if (params.includeDismissed) {
    query = query.set('includeDismissed', true);
  }
  return query;
}

@Injectable({ providedIn: 'root' })
export class InconsistencyService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/inconsistencies`;

  list(params: FindingListParams): Observable<PagedFindings> {
    return this.http.get<PagedFindings>(this.url, { params: toQuery(params) });
  }

  dismiss(key: FindingKey, note: string | null): Observable<void> {
    return this.http.post<void>(`${this.url}/dismiss`, { ...key, note });
  }

  restore(key: FindingKey): Observable<void> {
    const params = new HttpParams()
      .set('userId', key.userId)
      .set('workDate', key.workDate)
      .set('code', key.code);
    return this.http.delete<void>(`${this.url}/dismiss`, { params });
  }

  explain(key: FindingKey): Observable<Explanation> {
    return this.http.post<Explanation>(`${this.url}/explain`, key);
  }
}
