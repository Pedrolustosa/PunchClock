import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  BalancesParams,
  BalancesReport,
  MonthlySummaryParams,
  MonthlySummaryReport,
  OccurrencesParams,
  OccurrencesReport,
  ReportFilterValue,
  ReportFilters,
} from '../../core/models/report.model';

function filterQuery(filters: ReportFilterValue): HttpParams {
  let query = new HttpParams().set('status', filters.status);
  if (filters.department) {
    query = query.set('department', filters.department);
  }
  if (filters.search.trim()) {
    query = query.set('search', filters.search.trim());
  }
  return query;
}

@Injectable({ providedIn: 'root' })
export class ReportService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/reports`;

  filters(): Observable<ReportFilters> {
    return this.http.get<ReportFilters>(`${this.url}/filters`);
  }

  monthlySummary(params: MonthlySummaryParams): Observable<MonthlySummaryReport> {
    const query = filterQuery(params)
      .set('month', params.month)
      .set('sortBy', params.sortBy)
      .set('direction', params.direction);
    return this.http.get<MonthlySummaryReport>(`${this.url}/monthly-summary`, { params: query });
  }

  occurrences(params: OccurrencesParams): Observable<OccurrencesReport> {
    let query = filterQuery(params)
      .set('dateFrom', params.dateFrom)
      .set('dateTo', params.dateTo)
      .set('page', params.page)
      .set('pageSize', params.pageSize);
    for (const type of params.types) {
      query = query.append('types', type);
    }
    return this.http.get<OccurrencesReport>(`${this.url}/occurrences`, { params: query });
  }

  balances(params: BalancesParams): Observable<BalancesReport> {
    const query = filterQuery(params).set('sortBy', params.sortBy).set('direction', params.direction);
    return this.http.get<BalancesReport>(`${this.url}/hour-bank-balances`, { params: query });
  }
}
