import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { Punch, PunchType, RegisterPunchRequest, TodayPunches } from '../../core/models/punch.model';

@Injectable({ providedIn: 'root' })
export class PunchService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/punches`;

  loadToday(): Observable<TodayPunches> {
    return this.http.get<TodayPunches>(`${this.url}/today`);
  }

  register(type: PunchType): Observable<Punch> {
    const payload: RegisterPunchRequest = { type };
    return this.http.post<Punch>(this.url, payload);
  }
}
