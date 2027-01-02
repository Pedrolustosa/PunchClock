import { User, UserRole } from './user.model';

export type EmployeeStatusFilter = 'all' | 'active' | 'inactive';

export const EMPLOYEE_STATUS_FILTERS: readonly EmployeeStatusFilter[] = ['all', 'active', 'inactive'];

export type RegistrationStatus = 'Approved' | 'Pending' | 'Rejected';

export interface Employee extends User {
  isActive: boolean;
  registrationNumber: string | null;
  jobTitle: string | null;
  department: string | null;
  createdAt: string;
  managerId: string | null;
  managerName: string | null;
  registrationStatus: RegistrationStatus;
  anonymizedAt?: string | null;
}

export type AnonymizationReason = 'RetentionElapsed' | 'DataSubjectRequest' | 'Other';

export const ANONYMIZATION_REASONS: readonly AnonymizationReason[] = [
  'RetentionElapsed',
  'DataSubjectRequest',
  'Other',
];

export interface AnonymizePayload {
  reasonCode: AnonymizationReason;
  overrideRetention: boolean;
}

export interface AnonymizationResult {
  anonymizedAt: string;
  tables: Record<string, number>;
  retentionOverridden: boolean;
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
  managerId?: string | null;
  registrationStatus?: RegistrationStatus | null;
  includeAnonymized?: boolean;
}

export interface UpdateEmployeePayload {
  fullName: string;
  email: string;
  roles: UserRole[];
  registrationNumber: string | null;
  jobTitle: string | null;
  department: string | null;
  managerId: string | null;
}

export interface CreateEmployeePayload extends UpdateEmployeePayload {
  password: string;
}

export interface ManagerOption {
  id: string;
  fullName: string;
  email: string;
}

export interface ManagersResponse {
  items: ManagerOption[];
}

export interface Role {
  id: string;
  name: UserRole;
}
