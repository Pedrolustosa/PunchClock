import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  CreateHolidayPayload,
  Holiday,
  HolidaysResponse,
  ImportResult,
} from '../../core/models/holiday.model';

@Injectable({ providedIn: 'root' })
export class HolidayService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/holidays`;

  list(year: number): Observable<HolidaysResponse> {
    const params = new HttpParams().set('year', year);
    return this.http.get<HolidaysResponse>(this.url, { params });
  }

  create(payload: CreateHolidayPayload): Observable<Holiday> {
    return this.http.post<Holiday>(this.url, payload);
  }

  remove(id: string): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }

  importNational(year: number): Observable<ImportResult> {
    return this.http.post<ImportResult>(`${this.url}/import-national`, { year });
  }
}
