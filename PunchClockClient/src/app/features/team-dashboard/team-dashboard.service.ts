import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { TeamSummary, TeamToday } from '../../core/models/team-dashboard.model';

function departmentQuery(department?: string | null): HttpParams {
  return department ? new HttpParams().set('department', department) : new HttpParams();
}

@Injectable({ providedIn: 'root' })
export class TeamDashboardService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/team-dashboard`;

  today(department?: string | null): Observable<TeamToday> {
    return this.http.get<TeamToday>(`${this.url}/today`, { params: departmentQuery(department) });
  }

  summary(department?: string | null): Observable<TeamSummary> {
    return this.http.get<TeamSummary>(`${this.url}/summary`, {
      params: departmentQuery(department),
    });
  }
}
