import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  EmployeeSchedule,
  EmployeeSchedulesResponse,
  Schedule,
  UpsertScheduleRequest,
} from '../../core/models/schedule.model';

@Injectable({ providedIn: 'root' })
export class ScheduleService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/schedules`;

  loadMine(): Observable<Schedule> {
    return this.http.get<Schedule>(`${this.url}/me`);
  }

  loadAll(): Observable<EmployeeSchedule[]> {
    return this.http
      .get<EmployeeSchedulesResponse>(this.url)
      .pipe(map((response) => response.items));
  }

  loadOne(userId: string): Observable<EmployeeSchedule> {
    return this.http.get<EmployeeSchedule>(`${this.url}/${userId}`);
  }

  save(userId: string, payload: UpsertScheduleRequest): Observable<Schedule> {
    return this.http.put<Schedule>(`${this.url}/${userId}`, payload);
  }
}
