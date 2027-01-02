import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AnonymizationResult,
  AnonymizePayload,
  CreateEmployeePayload,
  Employee,
  EmployeeListParams,
  ManagerOption,
  ManagersResponse,
  PagedEmployees,
  Role,
  UpdateEmployeePayload,
} from '../../core/models/employee.model';

@Injectable({ providedIn: 'root' })
export class EmployeeService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/employees`;

  list(params: EmployeeListParams): Observable<PagedEmployees> {
    let query = new HttpParams()
      .set('status', params.status)
      .set('page', params.page)
      .set('pageSize', params.pageSize);
    if (params.search.trim()) {
      query = query.set('search', params.search.trim());
    }
    if (params.managerId) {
      query = query.set('managerId', params.managerId);
    }
    if (params.registrationStatus) {
      query = query.set('registrationStatus', params.registrationStatus);
    }
    if (params.includeAnonymized) {
      query = query.set('includeAnonymized', true);
    }
    return this.http.get<PagedEmployees>(this.url, { params: query });
  }

  managers(): Observable<ManagerOption[]> {
    return this.http
      .get<ManagersResponse>(`${this.url}/managers`)
      .pipe(map((response) => response.items));
  }

  get(id: string): Observable<Employee> {
    return this.http.get<Employee>(`${this.url}/${id}`);
  }

  create(payload: CreateEmployeePayload): Observable<Employee> {
    return this.http.post<Employee>(this.url, payload);
  }

  update(id: string, payload: UpdateEmployeePayload): Observable<Employee> {
    return this.http.put<Employee>(`${this.url}/${id}`, payload);
  }

  setActive(id: string, isActive: boolean): Observable<Employee> {
    return this.http.put<Employee>(`${this.url}/${id}/active`, { isActive });
  }

  approve(id: string): Observable<Employee> {
    return this.http.post<Employee>(`${this.url}/${id}/approve`, null);
  }

  reject(id: string, reason: string | null): Observable<Employee> {
    return this.http.post<Employee>(`${this.url}/${id}/reject`, { reason });
  }

  anonymize(id: string, payload: AnonymizePayload): Observable<AnonymizationResult> {
    return this.http.post<AnonymizationResult>(`${this.url}/${id}/anonymize`, payload);
  }

  listRoles(): Observable<Role[]> {
    return this.http.get<Role[]>(`${environment.apiUrl}/api/roles`);
  }
}
