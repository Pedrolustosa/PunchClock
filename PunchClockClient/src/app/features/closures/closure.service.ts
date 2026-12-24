import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { ClosureDetail, ClosurePreview, ClosuresResponse } from '../../core/models/closure.model';

@Injectable({ providedIn: 'root' })
export class ClosureService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/closures`;

  list(): Observable<ClosuresResponse> {
    return this.http.get<ClosuresResponse>(this.url);
  }

  preview(month: string): Observable<ClosurePreview> {
    const params = new HttpParams().set('month', month);
    return this.http.get<ClosurePreview>(`${this.url}/preview`, { params });
  }

  detail(month: string): Observable<ClosureDetail> {
    return this.http.get<ClosureDetail>(`${this.url}/${month}`);
  }

  close(month: string): Observable<ClosureDetail> {
    return this.http.post<ClosureDetail>(this.url, { month });
  }

  reopen(month: string): Observable<void> {
    return this.http.delete<void>(`${this.url}/${month}`);
  }
}
