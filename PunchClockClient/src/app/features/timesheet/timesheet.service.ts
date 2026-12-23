import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { Timesheet } from '../../core/models/timesheet.model';

@Injectable({ providedIn: 'root' })
export class TimesheetService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/timesheets`;

  loadMine(month: string | null): Observable<Timesheet> {
    return this.http.get<Timesheet>(`${this.url}/me`, { params: this.params(month) });
  }

  loadEmployee(userId: string, month: string | null): Observable<Timesheet> {
    return this.http.get<Timesheet>(`${this.url}/${userId}`, { params: this.params(month) });
  }

  private params(month: string | null): HttpParams {
    return month ? new HttpParams().set('month', month) : new HttpParams();
  }
}
