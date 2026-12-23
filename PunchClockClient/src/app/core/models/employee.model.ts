import { User, UserRole } from './user.model';

export type EmployeeStatusFilter = 'all' | 'active' | 'inactive';

export const EMPLOYEE_STATUS_FILTERS: readonly EmployeeStatusFilter[] = ['all', 'active', 'inactive'];

export interface Employee extends User {
  isActive: boolean;
  registrationNumber: string | null;
  jobTitle: string | null;
  department: string | null;
  createdAt: string;
}

export interface PagedEmployees {
  items: Employee[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface EmployeeListParams {
  search: string;
  status: EmployeeStatusFilter;
  page: number;
  pageSize: number;
}

export interface UpdateEmployeePayload {
  fullName: string;
  email: string;
  roles: UserRole[];
  registrationNumber: string | null;
  jobTitle: string | null;
  department: string | null;
}

export interface CreateEmployeePayload extends UpdateEmployeePayload {
  password: string;
}

export interface Role {
  id: string;
  name: UserRole;
}
