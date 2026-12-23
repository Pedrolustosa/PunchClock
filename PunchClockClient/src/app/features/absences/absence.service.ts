import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  Absence,
  AbsenceListParams,
  CreateAbsencePayload,
  PagedAbsences,
} from '../../core/models/absence.model';

function toQuery(params: AbsenceListParams, withSearch: boolean): HttpParams {
  let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
  if (params.kind) {
    query = query.set('kind', params.kind);
  }
  if (params.dateFrom) {
    query = query.set('dateFrom', params.dateFrom);
  }
  if (params.dateTo) {
    query = query.set('dateTo', params.dateTo);
  }
  if (withSearch && params.search.trim()) {
    query = query.set('search', params.search.trim());
  }
  return query;
}

@Injectable({ providedIn: 'root' })
export class AbsenceService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/absences`;

  listMine(params: AbsenceListParams): Observable<PagedAbsences> {
    return this.http.get<PagedAbsences>(`${this.url}/me`, { params: toQuery(params, false) });
  }

  listAll(params: AbsenceListParams): Observable<PagedAbsences> {
    return this.http.get<PagedAbsences>(this.url, { params: toQuery(params, true) });
  }

  create(payload: CreateAbsencePayload): Observable<Absence> {
    return this.http.post<Absence>(this.url, payload);
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
