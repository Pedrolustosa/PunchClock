import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  CreateHourBankEntryPayload,
  HourBank,
  HourBankEntry,
} from '../../core/models/hour-bank.model';

@Injectable({ providedIn: 'root' })
export class HourBankService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/hour-bank`;

  loadMine(): Observable<HourBank> {
    return this.http.get<HourBank>(`${this.url}/me`);
  }

  loadEmployee(userId: string): Observable<HourBank> {
    return this.http.get<HourBank>(`${this.url}/${userId}`);
  }

  createEntry(userId: string, payload: CreateHourBankEntryPayload): Observable<HourBankEntry> {
    return this.http.post<HourBankEntry>(`${this.url}/${userId}/entries`, payload);
  }
}
