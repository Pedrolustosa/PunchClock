import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AdminAdjustment,
  AdminAdjustmentListParams,
  Adjustment,
  AdjustmentDetail,
  AdjustmentListParams,
  CreateAdjustmentPayload,
  PagedAdjustments,
  PagedAdminAdjustments,
  PendingCount,
} from '../../core/models/adjustment.model';

@Injectable({ providedIn: 'root' })
export class AdjustmentService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/adjustments`;
  private readonly pendingTotal = signal(0);

  readonly pendingCount = this.pendingTotal.asReadonly();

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

  listAll(params: AdminAdjustmentListParams): Observable<PagedAdminAdjustments> {
    let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
    if (params.status !== 'all') {
      query = query.set('status', params.status);
    }
    if (params.search) {
      query = query.set('search', params.search);
    }
    return this.http.get<PagedAdminAdjustments>(this.url, { params: query });
  }

  getDetail(id: string): Observable<AdjustmentDetail> {
    return this.http.get<AdjustmentDetail>(`${this.url}/${id}`);
  }

  approve(id: string, note?: string): Observable<AdminAdjustment> {
    return this.http
      .post<AdminAdjustment>(`${this.url}/${id}/approve`, { note: note || null })
      .pipe(tap(() => this.refreshPendingCount()));
  }

  reject(id: string, note: string): Observable<AdminAdjustment> {
    return this.http
      .post<AdminAdjustment>(`${this.url}/${id}/reject`, { note })
      .pipe(tap(() => this.refreshPendingCount()));
  }

  refreshPendingCount(): void {
    this.http.get<PendingCount>(`${this.url}/pending-count`).subscribe({
      next: (result) => this.pendingTotal.set(result.count),
      error: () => undefined,
    });
  }
}
