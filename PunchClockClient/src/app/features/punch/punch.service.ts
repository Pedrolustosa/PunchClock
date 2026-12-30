import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { DevicePosition } from '../../core/models/geolocation.model';
import { Punch, PunchType, RegisterPunchRequest, TodayPunches } from '../../core/models/punch.model';

@Injectable({ providedIn: 'root' })
export class PunchService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/punches`;

  loadToday(): Observable<TodayPunches> {
    return this.http.get<TodayPunches>(`${this.url}/today`);
  }

  register(type: PunchType, location: DevicePosition | null = null): Observable<Punch> {
    const payload: RegisterPunchRequest = location ? { type, location } : { type };
    return this.http.post<Punch>(this.url, payload);
  }
}
