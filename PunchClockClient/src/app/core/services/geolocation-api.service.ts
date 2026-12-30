import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  GeolocationMode,
  GeolocationSettings,
  PagedPunchLocations,
  PunchLocationParams,
  PurgeResult,
  WorkSite,
  WorkSiteRequest,
} from '../models/geolocation.model';

function toQuery(params: PunchLocationParams): HttpParams {
  let query = new HttpParams().set('page', params.page).set('pageSize', params.pageSize);
  if (params.from) {
    query = query.set('from', params.from);
  }
  if (params.to) {
    query = query.set('to', params.to);
  }
  if (params.userId) {
    query = query.set('userId', params.userId);
  }
  if (params.status) {
    query = query.set('status', params.status);
  }
  return query;
}

@Injectable({ providedIn: 'root' })
export class GeolocationApiService {
  private readonly http = inject(HttpClient);
  private readonly settingsUrl = `${environment.apiUrl}/api/geolocation`;
  private readonly sitesUrl = `${environment.apiUrl}/api/work-sites`;
  private readonly locationsUrl = `${environment.apiUrl}/api/punch-locations`;

  getSettings(): Observable<GeolocationSettings> {
    return this.http.get<GeolocationSettings>(`${this.settingsUrl}/settings`);
  }

  setMode(mode: GeolocationMode): Observable<GeolocationSettings> {
    return this.http.put<GeolocationSettings>(`${this.settingsUrl}/settings`, { mode });
  }

  acknowledge(): Observable<void> {
    return this.http.post<void>(`${this.settingsUrl}/acknowledge`, {});
  }

  purge(olderThanDays: number): Observable<PurgeResult> {
    return this.http.post<PurgeResult>(`${this.settingsUrl}/purge`, { olderThanDays });
  }

  listSites(): Observable<WorkSite[]> {
    return this.http.get<WorkSite[]>(this.sitesUrl);
  }

  createSite(request: WorkSiteRequest): Observable<WorkSite> {
    return this.http.post<WorkSite>(this.sitesUrl, request);
  }

  updateSite(id: string, request: WorkSiteRequest): Observable<WorkSite> {
    return this.http.put<WorkSite>(`${this.sitesUrl}/${id}`, request);
  }

  deleteSite(id: string): Observable<void> {
    return this.http.delete<void>(`${this.sitesUrl}/${id}`);
  }

  searchPunchLocations(params: PunchLocationParams): Observable<PagedPunchLocations> {
    return this.http.get<PagedPunchLocations>(this.locationsUrl, { params: toQuery(params) });
  }
}
