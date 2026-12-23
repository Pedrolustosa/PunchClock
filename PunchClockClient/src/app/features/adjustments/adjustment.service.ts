import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  Adjustment,
  AdjustmentListParams,
  CreateAdjustmentPayload,
  PagedAdjustments,
} from '../../core/models/adjustment.model';

@Injectable({ providedIn: 'root' })
export class AdjustmentService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/adjustments`;

  list(params: AdjustmentListParams): Observable<PagedAdjustments> {
    let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
    if (params.status) {
      query = query.set('status', params.status);
    }
    return this.http.get<PagedAdjustments>(`${this.url}/me`, { params: query });
  }

  get(id: string): Observable<Adjustment> {
    return this.http.get<Adjustment>(`${this.url}/me/${id}`);
  }

  create(payload: CreateAdjustmentPayload): Observable<Adjustment> {
    return this.http.post<Adjustment>(this.url, payload);
  }

  cancel(id: string): Observable<Adjustment> {
    return this.http.post<Adjustment>(`${this.url}/${id}/cancel`, null);
  }
}
