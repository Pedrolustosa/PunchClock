export type UserRole = 'Admin' | 'HR' | 'SeniorManager' | 'Manager' | 'Employee';

export const EMPLOYEE_ROLES: readonly UserRole[] = [
  'Employee',
  'Manager',
  'SeniorManager',
  'HR',
  'Admin',
];

export const COMPANY_ROLES: UserRole[] = ['Admin', 'HR'];

export const LEADER_ROLES: UserRole[] = ['SeniorManager', 'Manager'];

export const REVIEWER_ROLES: UserRole[] = ['Admin', 'HR', 'SeniorManager', 'Manager'];

export function hasAnyRole(user: { roles: UserRole[] } | null | undefined, roles: readonly UserRole[]): boolean {
  return user?.roles.some((role) => roles.includes(role)) ?? false;
}

export interface User {
  id: string;
  fullName: string;
  email: string;
  phoneNumber: string | null;
  roles: UserRole[];
}
