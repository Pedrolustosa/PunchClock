import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  CreateEmployeePayload,
  Employee,
  EmployeeListParams,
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
    return this.http.get<PagedEmployees>(this.url, { params: query });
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

  listRoles(): Observable<Role[]> {
    return this.http.get<Role[]>(`${environment.apiUrl}/api/roles`);
  }
}
